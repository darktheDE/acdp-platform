"""Tests for TASK-FIN-01: Silver URL preservation, dynamic registration status, organizer dedup, and lean Delta Lake."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb
import pytest

from acdp.api.services import gold_queries
from acdp.v2 import data_contracts as dc
from acdp.v2 import delta_storage, silver_transform
from acdp.v2 import gold_star_schema as gold
from acdp.v2.schemas import Competition, CompetitionExtractionResult


@pytest.mark.heavy_extras
def test_url_preservation_blocks_ad_and_footer_hijacking() -> None:
    """Ensure crawled article URLs are preserved as 'Nguồn tham khảo' unless an explicit official link exists."""
    pytest.importorskip("bs4")
    ybox_html = (
        "<html><body>"
        "<h1>Cuộc Thi Khoa Học Dữ Liệu DATATHON 2026</h1>"
        "<p>Cuộc thi Khoa học Dữ liệu và AI dành cho sinh viên đại học năm 2026.</p>"
        '<a href="https://www.ntu.edu.sg/business/admissions/graduate-studies/msc-programmes">Master of Science</a>'
        '<a href="https://forms.gle/vinuni-datathon">Đăng ký ngay</a>'
        "</body></html>"
    )
    ybox_url = "https://ybox.vn/cuoc-thi/datathon-vinuni-2026"
    sig_ybox = silver_transform.extract_deterministic_signals([(ybox_url, ybox_html)], "DATATHON 2026", "ybox.vn", is_html=True)
    assert sig_ybox.has_official_website is True
    assert sig_ybox.canonical_official_url == ybox_url
    assert "ntu.edu.sg" not in sig_ybox.canonical_official_url

    uit_html = (
        "<html><body>"
        "<h1>UIT Data Science Challenge 2026</h1>"
        '<a href="https://tracuu.citd.edu.vn/">Tra cứu kết quả học tập</a>'
        "<p>Cuộc thi Data Science sinh viên CNTT năm 2026.</p>"
        "</body></html>"
    )
    uit_url = "https://www.uit.edu.vn/tin-tuc/uit-data-science-challenge-2026"
    sig_uit = silver_transform.extract_deterministic_signals([(uit_url, uit_html)], "UIT Data Science 2026", "www.uit.edu.vn", is_html=True)
    assert sig_uit.canonical_official_url == uit_url

    gov_html = (
        "<html><body>"
        "<h1>Sáng tạo trẻ tỉnh Quảng Ngãi AI 2026</h1>"
        '<a href="https://mic.gov.vn/">Bộ Thông tin và Truyền thông</a>'
        "<p>Cuộc thi Trí tuệ nhân tạo cho sinh viên năm 2026.</p>"
        "</body></html>"
    )
    gov_url = "https://skh.quangngai.gov.vn/chi-tiet-tin/sang-tao-tre-ai-2026"
    sig_gov = silver_transform.extract_deterministic_signals([(gov_url, gov_html)], "Quảng Ngãi AI 2026", "skh.quangngai.gov.vn", is_html=True)
    assert sig_gov.canonical_official_url == gov_url

    assert dc._check_official_url_c02(ybox_url) is None
    assert dc._check_official_url_c02("https://ybox.vn/") is not None


def test_c02_official_url_contract_allows_deep_article_and_rejects_aggregator_root() -> None:
    """Keep ODCS C02 official URL contract coverage in lean Core CI without optional bs4."""
    assert dc._check_official_url_c02("https://ybox.vn/cuoc-thi/datathon-vinuni-2026") is None
    assert dc._check_official_url_c02("https://ybox.vn/") is not None


def test_non_tech_marketing_arena_rejected_in_post_llm_guards() -> None:
    """Verify Marketing Arena 2026 is dropped even if an LLM returns is_competition=True."""
    sig = silver_transform.DeterministicSignals(
        source_domain="marketingarena.vn",
        source_url="https://marketingarena.vn",
        is_html=True,
        canonical_official_url="https://marketingarena.vn",
        has_official_website=True,
        detected_years=[2026],
    )
    raw = CompetitionExtractionResult(
        is_competition=True,
        competitions=[
            Competition(
                name="MARKETING ARENA 2026",
                url="https://marketingarena.vn",
                summary="Cuộc thi Marketing và truyền thông thương hiệu toàn quốc.",
                category=["Marketing"],
                target_audience="Sinh viên toàn quốc",
            )
        ],
    )
    guarded = silver_transform.apply_post_llm_guards(raw, sig, reference_year=2026)
    assert guarded.is_competition is False
    assert guarded.competitions == []


def test_dynamic_registration_status_and_organizer_dedup_and_tiering(tmp_path: Path) -> None:
    """Verify open/upcoming auto-closing, organizer dedup (Qualcomm/VinUni), and Meta tiering."""
    ref = date(2026, 12, 19)
    assert gold.resolve_effective_registration_status("open", "17/07/2026 – 11:00", reference_date=ref) == "closed"
    assert gold.resolve_effective_registration_status("upcoming", "19/10/2025", reference_date=ref) == "closed"
    assert gold.resolve_effective_registration_status("upcoming", "15/06/2026", reference_date=ref) == "closed"
    assert gold.resolve_effective_registration_status("open", None, reference_date=ref, name="November 2026 DataDNA") == "closed"
    assert gold.resolve_effective_registration_status("upcoming", "12/2026", reference_date=ref) == "upcoming"

    assert gold.classify_organizer_tier("Tập đoàn Meta") == "Enterprise"
    assert gold.classify_organizer_tier("Qualcomm Technologies") == "Enterprise"
    assert gold.classify_organizer_tier("InnoEx") == "Enterprise"
    assert gold.classify_organizer_tier("Thành Đoàn TP.HCM") == "Government/Agency"

    comps = [
        Competition(
            name="Qualcomm Vietnam Innovation Challenge 2027",
            url="https://qvic.vn",
            summary="Cuộc thi AI và phần cứng cho sinh viên công nghệ năm 2027.",
            organizers=["Qualcomm", "Qualcomm Technologies"],
            partners_and_sponsors=["Tập đoàn Meta", "InnoEx"],
            category=["Artificial Intelligence"],
            target_audience="Sinh viên đại học",
            mode="hybrid",
            registration_status="upcoming",
            registration_deadline="12/2026",
            total_prize_pool="2.540.000.000 VND",
        ),
        Competition(
            name="Cuộc Thi Khoa Học Dữ Liệu DATATHON 2026",
            url="https://ybox.vn/cuoc-thi/datathon-vinuni-2026",
            summary="Cuộc thi Khoa học Dữ liệu dành cho sinh viên đại học năm 2026.",
            organizers=["Trường Đại học VinUni", "VinUniversity", "VinTelligence"],
            category=["Data Science"],
            target_audience="Sinh viên đại học",
            mode="hybrid",
            registration_status="open",
            registration_deadline="17/07/2026 – 11:00",
            total_prize_pool="50.000.000 VND",
        ),
    ]
    gold_dir = tmp_path / "gold"
    gold.build_gold_star_schema(
        db_path=None,
        competitions=comps,
        source_batch_file="fin01_test",
        gold_dir=gold_dir,
        sync_r2=False,
        enforce_contract=True,
    )

    con = duckdb.connect(":memory:")
    try:
        for pq_file in gold_dir.glob("*.parquet"):
            con.execute(f"CREATE VIEW {pq_file.stem} AS SELECT * FROM read_parquet('{pq_file.as_posix()}')")

        orgs = con.execute("SELECT organizer_slug, organizer_name, organizer_tier FROM dim_organizer").fetchall()
        slug_map = {slug: (name, tier) for slug, name, tier in orgs}
        assert "qualcomm" in slug_map
        assert sum(1 for slug in slug_map if "qualcomm" in slug) == 1
        assert "vinuni" in slug_map
        assert sum(1 for slug in slug_map if "vinuni" in slug) == 1
        assert slug_map["meta"][1] == "Enterprise"

        gold_queries.invalidate_gold_mart_cache()
        overview = gold_queries.fetch_analytics_overview(con)
        assert overview.kpi.open_competitions == 0
        open_items, open_total = gold_queries.fetch_competitions(con, status="open")
        assert open_total == 0 and open_items == []
        closed_items, closed_total = gold_queries.fetch_competitions(con, status="closed")
        assert closed_total == 1
        assert closed_items[0].name == "Cuộc Thi Khoa Học Dữ Liệu DATATHON 2026"
    finally:
        con.close()


@pytest.mark.heavy_extras
def test_lean_silver_delta_lake_acid_merge_schema_and_time_travel(tmp_path: Path) -> None:
    """Verify Silver Delta Lake create (v0), idempotent skip, MERGE (v1), schema enforcement, and Time Travel restore (v2)."""
    pytest.importorskip("deltalake")
    table_uri = str(tmp_path / "silver_delta")

    comp_v0 = Competition(
        name="Zalo AI Challenge 2026",
        url="https://challenge.zalo.ai",
        summary="Cuộc thi trí tuệ nhân tạo cho sinh viên và kỹ sư trẻ năm 2026.",
        organizers=["Zalo AI"],
        category=["Artificial Intelligence"],
        target_audience="Sinh viên đại học",
        mode="online",
        registration_status="open",
        registration_deadline="2026-12-25",
        total_prize_pool="304.800.000 VND",
        season_year=2026,
    )

    res0 = delta_storage.write_or_merge_competitions(table_uri, [comp_v0])
    assert res0["version"] == 0
    assert res0["inserted"] == 1
    assert res0["committed"] is True

    # Idempotent re-run must not create an unnecessary commit
    res_noop = delta_storage.write_or_merge_competitions(table_uri, [comp_v0])
    assert res_noop["version"] == 0
    assert res_noop["committed"] is False
    assert res_noop["unchanged"] == 1

    # Schema enforcement rejects null required fields or unapproved columns
    with pytest.raises(ValueError, match="unapproved Delta columns"):
        delta_storage.enforce_delta_schema(
            [
                {
                    "competition_key": "a" * 64,
                    "name": "Test",
                    "canonical_url": "https://example.org",
                    "source_url": None,
                    "registration_status": "open",
                    "registration_deadline": None,
                    "season_year": 2026,
                    "business_hash": "b" * 64,
                    "payload_json": "{}",
                    "updated_at": "2026-12-19T00:00:00Z",
                    "unexpected_col": "boom",
                }
            ]
        )

    # Update deadline -> MERGE produces v1
    comp_v1 = comp_v0.model_copy(update={"registration_deadline": "2027-01-15"})
    res1 = delta_storage.write_or_merge_competitions(table_uri, [comp_v1])
    assert res1["version"] == 1
    assert res1["updated"] == 1
    assert res1["committed"] is True

    diff = delta_storage.compare_delta_versions(table_uri, 0, 1)
    assert len(diff["changed"]) == 1
    assert diff["changed"][0]["before_deadline"] == "2026-12-25"
    assert diff["changed"][0]["after_deadline"] == "2027-01-15"

    # Time Travel read of v0
    v0_rows = delta_storage.read_competitions_from_delta(table_uri, version=0)
    assert v0_rows[0].registration_deadline == "2026-12-25"

    # Restore v0 -> creates v2 while preserving history
    rest = delta_storage.restore_delta_version(table_uri, 0)
    assert rest["new_version"] == 2
    assert delta_storage.read_competitions_from_delta(table_uri)[0].registration_deadline == "2026-12-25"
    assert len(delta_storage.get_delta_history(table_uri, limit=5)) >= 3

    # Build Gold Parquets from Delta snapshot v0
    gold_dir = tmp_path / "gold_from_delta"
    exported = gold.build_gold_from_delta_version(
        table_uri=table_uri,
        version=0,
        gold_dir=gold_dir,
        sync_r2=False,
        enforce_contract=True,
    )
    assert len(exported) == 15
