"""Regression & audit tests for TASK-FIN-04 (layer-by-layer pipeline fixes, mock seed, Delta Lake, orphan pruning)."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import duckdb
import pytest

from acdp.api.routers import admin as admin_router
from acdp.api.schemas.admin import AdminCacheRefreshRequest
from acdp.api.services import gold_queries, rag_service
from acdp.v2 import data_contracts as dc
from acdp.v2 import delta_storage, mock_seed, silver_transform
from acdp.v2 import gold_star_schema as gold
from acdp.v2.schemas import Competition, CompetitionExtractionResult, TimelineStage


def test_hard_non_tech_and_school_only_tin_hoc_tre_rejected_pre_and_post_llm() -> None:
    """Block Marketing Arena and K-12 Tin học trẻ even if body mentions AI or university keywords."""
    mkt_sig = silver_transform.DeterministicSignals(
        source_domain="marketingarena.vn",
        source_url="https://marketingarena.vn/",
        is_html=True,
        canonical_official_url="https://marketingarena.vn/",
        has_official_website=True,
        title="MARKETING ARENA 2026",
        detected_years=[2026],
    )
    mkt_md = "Cuộc thi Marketing Arena 2026 dành cho sinh viên đại học. " * 10 + " Ứng dụng trí tuệ nhân tạo và lập trình."
    dec_mkt = silver_transform.evaluate_pre_llm_scope(mkt_sig, mkt_md, reference_year=2026)
    assert dec_mkt.accepted is False
    assert dec_mkt.reason == "out_of_scope_non_tech"

    tht_sig = silver_transform.DeterministicSignals(
        source_domain="huongtra.hue.gov.vn",
        source_url="https://huongtra.hue.gov.vn/Hoi-thi-tin-hoc-tre-thanh-pho-Hue-nam-2026-710934",
        is_html=True,
        canonical_official_url="https://huongtra.hue.gov.vn/Hoi-thi-tin-hoc-tre-thanh-pho-Hue-nam-2026-710934",
        has_official_website=True,
        title="Hội thi Tin học trẻ thành phố Huế năm 2026",
        detected_years=[2026],
    )
    tht_md = "Hội thi Tin học trẻ thành phố Huế năm 2026. " * 10 + " Có sự tham gia của sinh viên hỗ trợ ban giám khảo."
    dec_tht = silver_transform.evaluate_pre_llm_scope(tht_sig, tht_md, reference_year=2026)
    assert dec_tht.accepted is False
    assert dec_tht.reason == "out_of_scope_non_university"

    # Also verify post-LLM guard blocks both
    raw_tht = CompetitionExtractionResult(
        is_competition=True,
        competitions=[
            Competition(
                name="Hội thi Tin học trẻ thành phố Huế năm 2026",
                url=tht_sig.source_url,
                summary="Hội thi Tin học trẻ dành cho học sinh và thanh thiếu niên, có sinh viên hỗ trợ.",
                category=["Artificial Intelligence"],
                target_audience="Học sinh và sinh viên",
            )
        ],
    )
    assert silver_transform.apply_post_llm_guards(raw_tht, tht_sig).is_competition is False


def test_select_bronze_snapshots_skips_v1_legacy_and_keeps_multidate_latest() -> None:
    """Ensure v2_html_only=True ignores legacy objects and merges latest snapshots across dates."""
    s3 = MagicMock()
    objects = {
        "bronze/a.org/year=2026/month=11/day=01/100": b"# legacy markdown",
        "bronze/a.org/year=2026/month=11/day=01/110.html": b'<!-- ACDP_PAGE_BOUNDARY url="https://a.org/" --><html>old</html>',
        "bronze/a.org/year=2026/month=11/day=23/200.html": b'<!-- ACDP_PAGE_BOUNDARY url="https://a.org/" --><html>new</html>',
        "bronze/b.org/year=2026/month=11/day=20/150.html": b'<!-- ACDP_PAGE_BOUNDARY url="https://b.org/" --><html>b</html>',
    }
    paginator = MagicMock()
    paginator.paginate.return_value = [
        {"Contents": [{"Key": k, "Size": len(v)} for k, v in objects.items()]}
    ]
    s3.get_paginator.return_value = paginator
    s3.get_object.side_effect = lambda Bucket, Key: {
        "Body": SimpleNamespace(read=lambda: objects[Key]),
        "Metadata": {},
    }

    _, snaps = silver_transform._select_bronze_snapshots(
        s3_client=s3,
        bucket_name="test-bucket",
        target_date=None,
        process_all_dates=False,
        v2_html_only=True,
    )
    assert len(snaps) == 2
    by_dom = {s["domain"]: s for s in snaps}
    assert by_dom["a.org"]["key"].endswith("200.html")
    assert by_dom["b.org"]["key"].endswith("150.html")


def test_dynamic_status_uses_timeline_stages_and_event_end(tmp_path: Path) -> None:
    """Auto-close open contests whose registration_deadline is null but timeline_stages or event_end expired."""
    ref = date(2026, 12, 25)
    assert (
        gold.resolve_effective_registration_status(
            "open",
            None,
            reference_date=ref,
            timeline_end_dates=["2026-08-10", "2026-10-01"],
        )
        == "closed"
    )
    assert (
        gold.resolve_effective_registration_status(
            "open",
            None,
            reference_date=ref,
            event_end="2026-11-15",
        )
        == "closed"
    )

    comp = Competition(
        name="LotusHacks Demo Check 2026",
        url="https://lotushack.org",
        summary="Cuộc thi AI và phần mềm cho sinh viên năm 2026.",
        category=["Artificial Intelligence"],
        registration_status="open",
        registration_deadline=None,
        event_end="2026-11-20",
        timeline_stages=[
            TimelineStage(stage_name="Chung kết", start_date="2026-11-18", end_date="2026-11-20")
        ],
    )
    gold_dir = tmp_path / "gold"
    gold.build_gold_star_schema(db_path=None, competitions=[comp], gold_dir=gold_dir, sync_r2=False)
    con = duckdb.connect(":memory:")
    try:
        for pq_file in gold_dir.glob("*.parquet"):
            con.execute(f"CREATE VIEW {pq_file.stem} AS SELECT * FROM read_parquet('{pq_file.as_posix()}')")
        gold_queries.invalidate_gold_mart_cache()
        items, total = gold_queries.fetch_competitions(con, status="closed")
        assert total == 1
        assert items[0].registration_status == "closed"
        assert gold_queries.fetch_analytics_overview(con).kpi.open_competitions == 0
    finally:
        con.close()


def _build_mock_seed_bases() -> list[Competition]:
    real_bases = [
        Competition(
            name=f"Vietnam AI Contest {i} 2026",
            url=f"https://contest{i}.example.edu.vn",
            summary=f"Cuộc thi trí tuệ nhân tạo và khoa học dữ liệu số {i} dành cho sinh viên đại học năm 2026.",
            organizers=["ĐH Công nghệ Thông tin (UIT)"],
            category=["Artificial Intelligence"],
            target_audience="Sinh viên đại học",
            mode="hybrid",
            registration_status="closed",
            registration_deadline="2026-08-15",
            season_year=2026,
            bronze_key=f"bronze/contest{i}.example.edu.vn/year=2026/month=11/day=23/1000.html",
        )
        for i in range(1, 6)
    ]
    # Include one 2027 real contest to verify collision-free key generation
    real_bases.append(
        Competition(
            name="Qualcomm Vietnam Innovation Challenge 2027",
            url="https://qvic.vn",
            summary="Cuộc thi AI và phần cứng cho sinh viên công nghệ năm 2027.",
            organizers=["Qualcomm Technologies"],
            category=["Artificial Intelligence"],
            target_audience="Sinh viên đại học",
            mode="hybrid",
            registration_status="upcoming",
            registration_deadline="2027-01-31",
            season_year=2027,
            bronze_key="bronze/qvic.vn/year=2026/month=11/day=23/1001.html",
        )
    )
    return real_bases


def test_mock_seed_generates_20_odcs_valid_records() -> None:
    """Verify mock_seed creates 20 unique ODCS-compliant records (12 open, 8 upcoming) in lean Core CI."""
    real_bases = _build_mock_seed_bases()

    mocks = mock_seed.generate_derived_mock_competitions(
        real_bases, count=20, open_count=12, reference_date=date(2026, 12, 25)
    )
    assert len(mocks) == 20
    assert sum(1 for c in mocks if c.registration_status == "open") == 12
    assert sum(1 for c in mocks if c.registration_status == "upcoming") == 8
    assert all(mock_seed.is_derived_mock(c) for c in mocks)
    assert all(c.bronze_key for c in mocks)

    all_keys = [c.competition_key for c in real_bases + mocks]
    assert len(all_keys) == len(set(all_keys))

    rules = dc.validate_silver_records_pydantic(real_bases + mocks, reference_year=2026)
    failed = [r for r in rules if r.status == "FAIL"]
    assert failed == [], f"ODCS contract failures: {[r.model_dump() for r in failed]}"


@pytest.mark.heavy_extras
def test_mock_seed_delta_lake_v0_v1_v2_restore_roundtrip(tmp_path: Path) -> None:
    """Verify Delta Lake v0 (real) -> v1 (+20 mock) -> v2 (+14d) -> restore v0 roundtrip."""
    pytest.importorskip("deltalake")
    real_bases = _build_mock_seed_bases()
    mocks = mock_seed.generate_derived_mock_competitions(
        real_bases, count=20, open_count=12, reference_date=date(2026, 12, 25)
    )
    table_uri = str(tmp_path / "silver_delta")
    r0 = delta_storage.write_or_merge_competitions(table_uri, real_bases, replace_all=True)
    assert r0["version"] == 0 and r0["total_rows"] == len(real_bases)

    r1 = delta_storage.write_or_merge_competitions(table_uri, mocks)
    assert r1["version"] == 1 and r1["inserted"] == 20 and r1["total_rows"] == len(real_bases) + 20

    upd = mock_seed.build_time_travel_update(mocks, extend_days=14)
    r2 = delta_storage.write_or_merge_competitions(table_uri, [upd])
    assert r2["version"] == 2 and r2["updated"] == 1

    diff_1_2 = delta_storage.compare_delta_versions(table_uri, 1, 2)
    assert len(diff_1_2["changed"]) == 1
    assert diff_1_2["changed"][0]["before_deadline"] != diff_1_2["changed"][0]["after_deadline"]

    rest = delta_storage.restore_delta_version(table_uri, 0)
    assert rest["new_version"] == 3
    assert len(delta_storage.read_competitions_from_delta(table_uri)) == len(real_bases)


def test_organizer_tier_classification_fixes() -> None:
    """Ensure ministries containing 'khoa học', VNU abbreviations, and press sponsors classify accurately."""
    assert gold.classify_organizer_tier("Bộ Khoa học và Công nghệ") == "Government/Agency"
    assert gold.classify_organizer_tier("ĐHQG TP.HCM") == "University"
    assert gold.classify_organizer_tier("Báo VnExpress") == "Enterprise"
    assert gold.classify_organizer_tier("Khoa Công nghệ Thông tin - Trường Đại học Nguyễn Tất Thành") == "University"


@pytest.mark.heavy_extras
def test_prune_orphan_qdrant_points() -> None:
    """Verify Qdrant orphan pruning removes dropped/stale keys (requires optional rag-ui extra)."""
    pytest.importorskip("langchain_core")
    from acdp.v2 import rag_ingest

    qc = MagicMock()
    pts = [
        SimpleNamespace(id="id-valid", payload={"metadata": {"competition_key": "k_valid"}}),
        SimpleNamespace(id="id-orphan", payload={"metadata": {"competition_key": "k_old_marketing"}}),
        SimpleNamespace(id="id-missing", payload={"metadata": {}}),
    ]
    qc.scroll.return_value = (pts, None)

    res = rag_ingest.prune_orphan_qdrant_points(qc, "test_col", valid_competition_keys={"k_valid"}, dry_run=False)
    assert res["scanned_points"] == 3
    assert res["deleted_orphan_points"] == 2
    assert res["remaining_points"] == 1
    qc.delete.assert_called_once()


def test_admin_refresh_invalidates_gold_catalog_cache() -> None:
    """Verify admin cache refresh clears RAG in-memory Gold catalog cache."""
    rag_service._gold_catalog_cache = (9999999999.0, [{"name": "stale"}])
    fake_admin = SimpleNamespace(email="admin@acdp.vn")
    asyncio.run(admin_router.refresh_admin_caches(AdminCacheRefreshRequest(target="rag"), current_admin=fake_admin))
    assert rag_service._gold_catalog_cache is None
