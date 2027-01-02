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


def test_source1_source2_sql_parity_and_facebook_post_contract(tmp_path: Path) -> None:
    """Verify deep aggregator & specific Facebook post URLs pass C02/C02_SQL while root FB & forms fail."""
    ybox_url = "https://ybox.vn/cuoc-thi/ai-challenge-sinh-vien-2027"
    fb_post_url = "https://www.facebook.com/fit.hcmute/posts/pfbid02xyz12345"

    assert dc._check_official_url_c02(ybox_url) is None
    assert dc._check_official_url_c02(fb_post_url) is None
    assert dc._check_official_url_c02("https://www.facebook.com/") is not None
    assert dc._check_official_url_c02("https://forms.gle/abc123") is not None
    assert dc._check_official_url_c02("https://ybox.vn/") is not None

    valid_comps = [
        Competition(
            name="AI Challenge YBox Source 1 2027",
            url=ybox_url,
            summary="Cuộc thi trí tuệ nhân tạo cho sinh viên đại học năm 2027 (nguồn bài viết ybox).",
            category=["Artificial Intelligence"],
            target_audience="Sinh viên đại học",
            source_url=ybox_url,
        ),
        Competition(
            name="FIT Hackathon Facebook Source 1 2027",
            url=fb_post_url,
            summary="Cuộc thi lập trình AI cho sinh viên đại học năm 2027 (nguồn bài truyền thông Facebook).",
            category=["Artificial Intelligence"],
            target_audience="Sinh viên đại học",
            source_url=fb_post_url,
        ),
    ]
    ok_dir = tmp_path / "source1_ok"
    gold.export_silver_parquet(valid_comps, output_dir=ok_dir, enforce_contract=True)
    ok_report = dc.audit_local_source(ok_dir, fail_fast=True)
    assert ok_report.critical_failed == 0

    bad_dir = tmp_path / "source1_bad"
    bad_comps = [
        Competition(
            name="Root Facebook Invalid 2027",
            url="https://www.facebook.com/",
            summary="Cuộc thi AI sinh viên trỏ sai về trang chủ Facebook.",
            category=["Artificial Intelligence"],
            target_audience="Sinh viên đại học",
        ),
        Competition(
            name="Google Form Invalid 2027",
            url="https://forms.gle/xyz999",
            summary="Cuộc thi AI sinh viên chỉ có biểu mẫu Google Form.",
            category=["Artificial Intelligence"],
            target_audience="Sinh viên đại học",
        ),
    ]
    gold.export_silver_parquet(bad_comps, output_dir=bad_dir, enforce_contract=False)
    bad_report = dc.audit_local_source(bad_dir, fail_fast=False)
    assert bad_report.circuit_breaker_tripped is True
    c02_rule = next(r for r in bad_report.rules if r.rule_id in {"C02", "C02_SQL"})
    assert c02_rule.status == "FAIL"
    assert c02_rule.failed_count == 2


@pytest.mark.heavy_extras
def test_source2_must_be_grounded_inside_source1_and_extractable() -> None:
    """Verify Source 2 URL extraction, Facebook Source 1 preservation, and rejection of ungrounded LLM URLs."""
    pytest.importorskip("bs4")
    source1_url = "https://www.facebook.com/fit.hcmute/posts/pfbid02hackathon2027"
    source2_url = "https://ai-hack-2027.example.edu.vn/"
    html_with_s2 = (
        f'<!-- ACDP_PAGE_BOUNDARY url="{source1_url}" -->\n'
        "<html><body><h1>AI Hackathon 2027</h1>"
        "<p>Cuộc thi trí tuệ nhân tạo cho sinh viên đại học năm 2027.</p>"
        f'<a href="{source2_url}">Website chính thức cuộc thi</a>'
        '<a href="https://forms.gle/signup">Đăng ký</a>'
        "</body></html>"
    )
    assert silver_transform.extract_verified_source2_url(html_with_s2, source1_url) == source2_url

    pages = [(source1_url, html_with_s2)]
    sig_with_s2 = silver_transform.extract_deterministic_signals(
        pages, "Cuộc thi trí tuệ nhân tạo cho sinh viên đại học năm 2027.", "www.facebook.com", is_html=True
    )
    assert sig_with_s2.canonical_official_url == source2_url

    # Ungrounded hallucinated URL must be rejected and replaced with verified Source 2
    hallucinated = CompetitionExtractionResult(
        is_competition=True,
        competitions=[
            Competition(
                name="AI Hackathon 2027",
                url="https://totally-hallucinated-site.example.com/",
                summary="Cuộc thi trí tuệ nhân tạo cho sinh viên đại học năm 2027.",
                category=["Artificial Intelligence"],
                target_audience="Sinh viên đại học",
            )
        ],
    )
    guarded = silver_transform.apply_post_llm_guards(hallucinated, sig_with_s2, reference_year=2026)
    assert guarded.is_competition is True
    assert guarded.competitions[0].url == source2_url

    # Facebook post without Source 2 preserves the specific Facebook post as Source 1
    html_fb_only = (
        f'<!-- ACDP_PAGE_BOUNDARY url="{source1_url}" -->\n'
        "<html><head>"
        '<meta property="og:url" content="https://www.facebook.com/">'
        "</head><body><h1>AI Hackathon 2027</h1>"
        "<p>Cuộc thi trí tuệ nhân tạo cho sinh viên đại học năm 2027.</p>"
        '<a href="https://forms.gle/signup">Đăng ký</a>'
        "</body></html>"
    )
    assert silver_transform.extract_verified_source2_url(html_fb_only, source1_url) is None
    sig_fb_only = silver_transform.extract_deterministic_signals(
        [(source1_url, html_fb_only)],
        "Cuộc thi trí tuệ nhân tạo cho sinh viên đại học năm 2027.",
        "www.facebook.com",
        is_html=True,
    )
    assert sig_fb_only.canonical_official_url == source1_url
    fb_res = CompetitionExtractionResult(
        is_competition=True,
        competitions=[
            Competition(
                name="AI Hackathon 2027",
                url=source1_url,
                summary="Cuộc thi trí tuệ nhân tạo cho sinh viên đại học năm 2027.",
                category=["Artificial Intelligence"],
                target_audience="Sinh viên đại học",
            )
        ],
    )
    guarded_fb = silver_transform.apply_post_llm_guards(fb_res, sig_fb_only, reference_year=2026)
    assert guarded_fb.is_competition is True
    assert guarded_fb.competitions[0].url == source1_url


def test_display_url_preserves_www_without_overwriting_source2(tmp_path: Path) -> None:
    """Verify display_url preserves www. for apex-dead domains like olp.vn while never overwriting Source 2."""
    assert gold_queries.resolve_display_url("https://olp.vn", "https://www.olp.vn/") == "https://www.olp.vn/"
    assert (
        gold_queries.resolve_display_url(
            "https://humanlog.innoex.vn/vi",
            "https://ybox.vn/cuoc-thi/gefe-humanlog-hackathon-2027",
        )
        == "https://humanlog.innoex.vn/vi"
    )
    assert gold_queries.resolve_display_url("https://codetour.org", None) == "https://codetour.org"

    olp = Competition(
        name="Olympic Tin học Sinh viên Việt Nam 2026",
        url="https://www.olp.vn/",
        source_url="https://www.olp.vn/",
        summary="Kỳ thi Olympic Tin học Sinh viên Việt Nam & ICPC 2026.",
        category=["Competitive Programming"],
        target_audience="Sinh viên đại học",
    )
    gold_dir = tmp_path / "gold_disp"
    silver_dir = tmp_path / "silver_disp"
    gold.export_silver_parquet([olp], output_dir=silver_dir, enforce_contract=True)
    gold.build_gold_star_schema(db_path=None, competitions=[olp], gold_dir=gold_dir, sync_r2=False)

    con = duckdb.connect(":memory:")
    try:
        for pq_file in gold_dir.glob("*.parquet"):
            con.execute(f"CREATE VIEW {pq_file.stem} AS SELECT * FROM read_parquet('{pq_file.as_posix()}')")
        gold_queries.invalidate_gold_mart_cache()

        # Without silver_competitions_meta -> falls back cleanly to canonical_url
        items_no_meta, total_no_meta = gold_queries.fetch_competitions(con)
        assert total_no_meta == 1
        assert items_no_meta[0].canonical_url == "https://olp.vn"
        assert items_no_meta[0].display_url == "https://olp.vn"

        # With silver_competitions_meta -> serves https://www.olp.vn/
        con.execute(
            f"CREATE VIEW silver_competitions_meta AS SELECT * FROM read_parquet('{(silver_dir / 'competitions.parquet').as_posix()}')"
        )
        gold_queries.invalidate_gold_mart_cache()
        items_with_meta, _ = gold_queries.fetch_competitions(con)
        assert items_with_meta[0].canonical_url == "https://olp.vn"
        assert items_with_meta[0].display_url == "https://www.olp.vn/"

        detail = gold_queries.fetch_competition_detail(con, items_with_meta[0].competition_key)
        assert detail is not None
        assert detail.display_url == "https://www.olp.vn/"
    finally:
        con.close()


def test_expiry_date_month_year_and_past_season_auto_close() -> None:
    """English/Vietnamese month+year deadlines and undated past-year contests auto-close dynamically."""
    ref = date(2027, 1, 2)
    assert gold._parse_expiry_date("December 2026") == date(2026, 12, 31)
    assert gold._parse_expiry_date("tháng 12 năm 2026") == date(2026, 12, 31)
    assert gold._parse_expiry_date("Nov 2026") == date(2026, 11, 30)

    assert (
        gold.resolve_effective_registration_status(
            "upcoming",
            "December 2026",
            reference_date=ref,
            name="Qualcomm Vietnam Innovation Challenge 2027",
        )
        == "closed"
    )
    assert (
        gold.resolve_effective_registration_status(
            "open",
            None,
            reference_date=ref,
            name="DS2S Hackathon 2026",
        )
        == "closed"
    )
    assert (
        gold.resolve_effective_registration_status(
            "open",
            "25/01/2027",
            reference_date=ref,
            name="GEFE 2027 Humanlog Hackathon",
        )
        == "open"
    )
    assert (
        gold.resolve_effective_registration_status(
            "upcoming",
            None,
            reference_date=ref,
            name="Cuộc thi Olympic Trí tuệ nhân tạo Quốc tế (IAIO) 2027",
        )
        == "upcoming"
    )


def test_mock_seed_chronology_editions_and_month_alignment() -> None:
    """Verify mock_seed keeps open deadlines strictly before upcoming, bumps editions, and aligns months."""
    bases = [
        Competition(
            name="Data for Life mùa 4 - 2026",
            url="https://dataforlife.vn",
            summary="Cuộc thi dữ liệu năm 2026 dành cho sinh viên.",
            category=["Data Science"],
            target_audience="Sinh viên đại học",
            season_year=2026,
            bronze_key="bronze/dataforlife.vn/year=2026/month=11/day=23/1.html",
        ),
        Competition(
            name="November 2026 DataDNA Challenge",
            url="https://datadna.example.org",
            summary="Analytics challenge 2026 for students.",
            category=["Data Analytics"],
            target_audience="Sinh viên đại học",
            season_year=2026,
            bronze_key="bronze/datadna.example.org/year=2026/month=11/day=23/2.html",
        ),
        Competition(
            name="Olympic Tin học lần thứ 35 năm 2026",
            url="https://www.olp.vn/",
            summary="Kỳ thi Olympic Tin học lần thứ 35 năm 2026.",
            category=["Competitive Programming"],
            target_audience="Sinh viên đại học",
            season_year=2026,
            bronze_key="bronze/olp.vn/year=2026/month=11/day=23/3.html",
        ),
    ]
    mocks = mock_seed.generate_derived_mock_competitions(
        bases, count=6, open_count=3, reference_date=date(2027, 1, 2)
    )
    open_dls = [m.registration_deadline_date for m in mocks if m.registration_status == "open"]
    up_dls = [m.registration_deadline_date for m in mocks if m.registration_status == "upcoming"]
    assert open_dls and up_dls
    assert max(d for d in open_dls if d) < min(d for d in up_dls if d)

    dfl = next(m for m in mocks if "data for life" in m.name.lower())
    assert "mùa 5" in dfl.name.lower()
    assert "năm 2027" in dfl.summary

    olp = next(m for m in mocks if "olympic" in m.name.lower())
    assert "lần thứ 36" in olp.name.lower()

    aligned = mock_seed._format_mock_name("November 2026 DataDNA Challenge", target_month=5)
    assert aligned.startswith("May 2027 DataDNA Challenge")


def test_gold_queries_include_simulated_filter_and_bridge_parity(tmp_path: Path) -> None:
    """Verify include_simulated=False excludes derived mock records and maintains exact bridge parity."""
    real_bases = _build_mock_seed_bases()
    for i, c in enumerate(real_bases):
        real_bases[i] = c.model_copy(update={"total_prize_pool": "100.000.000 VNĐ"})
    mocks = mock_seed.generate_derived_mock_competitions(
        real_bases, count=4, open_count=2, reference_date=date(2027, 1, 2)
    )
    gold_dir = tmp_path / "gold_sim"
    gold.build_gold_star_schema(db_path=None, competitions=real_bases + mocks, gold_dir=gold_dir, sync_r2=False)

    con = duckdb.connect(":memory:")
    try:
        for pq_file in gold_dir.glob("*.parquet"):
            con.execute(f"CREATE VIEW {pq_file.stem} AS SELECT * FROM read_parquet('{pq_file.as_posix()}')")
        gold_queries.invalidate_gold_mart_cache()

        ov_all = gold_queries.fetch_analytics_overview(con, include_simulated=True)
        ov_real = gold_queries.fetch_analytics_overview(con, include_simulated=False)
        assert ov_all.kpi.total_competitions == len(real_bases) + len(mocks)
        assert ov_real.kpi.total_competitions == len(real_bases)
        assert ov_real.kpi.total_prize_pool_vnd == sum(d.allocated_prize_vnd for d in ov_real.domains)

        _, total_all = gold_queries.fetch_competitions(con, include_simulated=True)
        items_real, total_real = gold_queries.fetch_competitions(con, include_simulated=False)
        assert total_all == len(real_bases) + len(mocks)
        assert total_real == len(real_bases)
        assert all("(Mô phỏng" not in it.name for it in items_real)
    finally:
        con.close()
