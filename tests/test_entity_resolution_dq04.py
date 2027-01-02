"""Automated unit & integration tests for TASK-DQ-04 (Entity Resolution & Multi-Season Dedup)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import duckdb
import pytest

from acdp.v2 import data_contracts as dc
from acdp.v2 import entity_resolution as er
from acdp.v2 import gold_star_schema as gold
from acdp.v2 import silver_transform
from acdp.v2.schemas import (
    Competition,
    build_natural_key,
    canonicalize_organizers,
    compute_competition_key,
    extract_edition_number,
    extract_season_month,
    extract_season_year,
    normalize_canonical_url,
    normalize_competition_name,
)

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "dq04" / "multi_source_and_season_batch.json"


def test_rfc3986_url_normalization_and_authority_classification() -> None:
    """Verify URL canonicalization removes www, default ports, tracking params, and root boilerplate."""
    u1 = normalize_canonical_url("HTTP://www.CodeTour.org:80/trang-chu/?utm_source=fb&fbclid=abc#top")
    u2 = normalize_canonical_url("https://codetour.org/vi")
    u3 = normalize_canonical_url("https://codetour.org/")
    assert u1 == u2 == u3 == "https://codetour.org"

    assert er.classify_url_authority("https://codetour.org") == er.SourceAuthority.OFFICIAL
    assert er.classify_url_authority("https://ybox.vn/cuoc-thi/code-tour-2026") == er.SourceAuthority.AGGREGATOR_OR_MEDIA
    assert er.classify_url_authority("https://tracuu.citd.edu.vn/") == er.SourceAuthority.NOISY_OR_INVALID
    assert (
        er.classify_url_authority("https://www.ntu.edu.sg/business/admissions/graduate-studies/msc-programmes")
        == er.SourceAuthority.NOISY_OR_INVALID
    )
    assert er.classify_url_authority("https://forms.gle/abc123") == er.SourceAuthority.NOISY_OR_INVALID


def test_vietnamese_name_and_organizer_canonicalization() -> None:
    """Verify Vietnamese folding, framing prefix stripping, subtitle splitting, and organizer aliases."""
    _, core1 = normalize_competition_name("Datathon 2026: The Gridbreaker")
    _, core2 = normalize_competition_name("Cuộc Thi Khoa Học Dữ Liệu DATATHON 2026")
    assert core1 == core2 == "datathon"

    _, rmit1 = normalize_competition_name("RMIT Hackathon 2026")
    _, rmit2 = normalize_competition_name("RMIT Hack-A-Venture 2026")
    assert rmit1 == "rmit-hackathon"
    assert rmit2 == "rmit-hack-a-venture"

    orgs1 = canonicalize_organizers(["VinTelligence - VinUni Data Science & AI Club", "Trường Đại học VinUni"])
    orgs2 = canonicalize_organizers(["VinUniversity"])
    assert orgs1 == ["vinuni"]
    assert orgs2 == ["vinuni"]


def test_season_year_month_edition_and_natural_key_extraction() -> None:
    """Verify priority cascade for season_year (including cross-year contests), month, and edition."""
    # Cross-year contest: DataStorm 2025 held in Jan 2026 -> season_year must be 2025 from title
    assert (
        extract_season_year(
            "Vietnam Datathon - DataStorm 2025",
            "https://vietnamdatathon.com/",
            event_start_date=date(2026, 1, 17),
        )
        == 2025
    )
    # Cross-year contest: QVIC 2027 reg in Dec 2026 -> season_year must be 2027 from title
    assert (
        extract_season_year(
            "Qualcomm Vietnam Innovation Challenge 2027",
            "https://qvic.vn/",
            registration_deadline_date=date(2026, 12, 1),
        )
        == 2027
    )
    # Monthly recurring DataDNA
    assert extract_season_month("October 2026 DataDNA – Retail Challenge") == 10
    assert extract_season_month("November 2026 DataDNA – Health Challenge") == 11
    # Edition extraction
    assert extract_edition_number("Data for Life mùa 3 - 2025") == 3
    assert extract_edition_number("Data for Life mùa 4 - 2026") == 4

    nk_2025, _ = build_natural_key("Code Tour 2025", ["VNG"], "https://codetour.org", 2025)
    nk_2026, _ = build_natural_key("Code Tour 2026", ["VNG Corporation"], "https://www.codetour.org", 2026)
    assert nk_2025 == "code-tour|vng|2025|codetour.org"
    assert nk_2026 == "code-tour|vng|2026|codetour.org"
    assert compute_competition_key("https://codetour.org", 2025) != compute_competition_key("https://codetour.org", 2026)


def test_multi_source_and_multi_season_fixture_100_percent_accuracy() -> None:
    """Verify 16 raw records resolve to exactly 12 canonical entities with 0 false merges and 100% season split."""
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    comps = er._extract_competitions_from_json_payload(payload)
    assert len(comps) == 16

    resolved, report = er.resolve_competition_entities(comps, source_label="dq04_fixture")
    assert report.input_count == 16
    assert report.output_count == 12
    assert report.merged_duplicates_count == 4
    assert len(resolved) == 12

    by_name = {c.name: c for c in resolved}
    # 1. Code Tour 2026 (3 sources -> 1) fused official URL, contact, PDF rules, and skills
    ct26 = by_name["Code Tour 2026"]
    assert normalize_canonical_url(ct26.url) == "https://codetour.org"
    assert ct26.organizer_contact == "codetour@vng.com.vn"
    assert ct26.official_rules_url == "https://codetour.org/the-le-2026.pdf"
    assert {"Algorithms", "C++", "Python"}.issubset(set(ct26.required_skills))
    assert len(ct26.merged_source_urls) >= 3
    assert "https://codetour.org/" in ct26.merged_source_urls
    assert any("daihoc.fpt.edu.vn" in u for u in ct26.merged_source_urls)

    # 2. VinUni Datathon 2026 (official + polluted ybox/ntu.edu.sg -> 1) survived with datathon.site
    vinuni = by_name["Datathon 2026: The Gridbreaker"]
    assert normalize_canonical_url(vinuni.url) == "https://datathon.site"
    assert vinuni.organizer_contact == "vintelligence@vinuni.edu.vn"
    assert any("ybox.vn" in u for u in vinuni.merged_source_urls)
    assert "Cuộc Thi Khoa Học Dữ Liệu DATATHON 2026" not in by_name

    # 3. AI Challenge TP.HCM 2026 (2 sources -> 1) coalesced submission_platform
    aichal = [c for c in resolved if "aichallenge.hochiminhcity.gov.vn" in (c.url or "")]
    assert len(aichal) == 1
    assert aichal[0].submission_platform == "AI Challenge Submission Portal"

    # 4. Multi-season separation on SAME domain (2025 vs 2026)
    ct25 = by_name["Code Tour 2025"]
    assert ct25.season_year == 2025 and ct26.season_year == 2026
    assert ct25.competition_key != ct26.competition_key
    assert "Zalo AI Challenge 2025" in by_name and "Zalo AI Challenge 2026" in by_name
    assert by_name["Zalo AI Challenge 2025"].competition_key != by_name["Zalo AI Challenge 2026"].competition_key
    assert "Data for Life mùa 3 - 2025" in by_name and "Data for Life mùa 4 - 2026" in by_name
    assert by_name["Data for Life mùa 3 - 2025"].competition_key != by_name["Data for Life mùa 4 - 2026"].competition_key

    # 5. Same university, same year distinct contests preserved
    assert "RMIT Hackathon 2026" in by_name
    assert "RMIT Hack-A-Venture 2026" in by_name

    # 6. Monthly recurring DataDNA preserved
    assert "October 2026 DataDNA – Retail Analytics Challenge" in by_name
    assert "November 2026 DataDNA – Health System Performance Analytics Challenge" in by_name

    # 7. All 12 competition_keys are unique 64-char SHA-256 hex
    keys = [c.competition_key for c in resolved]
    assert len(keys) == len(set(keys)) == 12
    assert all(k and len(k) == 64 for k in keys)


def test_transitive_chaining_across_seasons_is_blocked() -> None:
    """Verify A(2025) - B(unknown year) - C(2026) never transitively collapses 2025 with 2026."""
    c_2025 = Competition(
        name="Code Tour 2025",
        url="https://codetour.org",
        summary="Cuộc thi lập trình Code Tour 2025.",
        organizers=["VNG"],
    )
    c_unknown = Competition(
        name="Code Tour",
        url="https://codetour.org",
        source_url="https://ybox.vn/cuoc-thi/code-tour",
        summary="Cuộc thi lập trình Code Tour.",
        organizers=["VNG"],
    )
    c_2026 = Competition(
        name="Code Tour 2026",
        url="https://codetour.org",
        summary="Cuộc thi lập trình Code Tour 2026.",
        organizers=["VNG"],
    )
    resolved, report = er.resolve_competition_entities([c_2025, c_unknown, c_2026], source_label="transitive_test")
    years = sorted(c.season_year for c in resolved if c.season_year is not None)
    assert years == [2025, 2026]
    assert report.output_count == 2


def test_drop_without_official_website_guard() -> None:
    """Verify clusters lacking any official/institutional URL are quarantined when drop_without_official_site=True."""
    only_aggregator = Competition(
        name="Unverified Student AI Contest 2026",
        url="https://ybox.vn/cuoc-thi/unverified-2026",
        source_url="https://ybox.vn/cuoc-thi/unverified-2026",
        summary="Cuộc thi AI nhưng không có website chính thức.",
        organizers=["CLB Sinh viên"],
    )
    resolved, report = er.resolve_competition_entities(
        [only_aggregator],
        source_label="no_official_test",
        drop_without_official_site=True,
    )
    assert len(resolved) == 0
    assert report.dropped_no_official_count == 1


def test_silver_transform_season_aware_media_partner_dedup() -> None:
    """Verify silver_transform merges same-season media posts but preserves 2025 media post when 2026 official exists."""
    known_seasons = {("codetour.org", 2026)}

    sig_2026 = silver_transform.DeterministicSignals(
        source_domain="ybox.vn",
        source_url="https://ybox.vn/cuoc-thi/code-tour-2026",
        is_html=True,
        is_media_or_aggregator=True,
        has_official_website=True,
        canonical_official_url="https://codetour.org/",
        og_title="Code Tour 2026",
        detected_years=[2026],
    )
    dec_2026 = silver_transform.evaluate_pre_llm_scope(
        sig_2026,
        "Code Tour 2026 cuộc thi lập trình thuật toán dành cho sinh viên CNTT. " * 6,
        known_official_season_keys=known_seasons,
    )
    assert dec_2026.accepted is False
    assert dec_2026.reason == "media_partner_merged_to_official"

    sig_2025 = silver_transform.DeterministicSignals(
        source_domain="ybox.vn",
        source_url="https://ybox.vn/cuoc-thi/code-tour-2025",
        is_html=True,
        is_media_or_aggregator=True,
        has_official_website=True,
        canonical_official_url="https://codetour.org/",
        og_title="Code Tour 2025",
        detected_years=[2025],
    )
    dec_2025 = silver_transform.evaluate_pre_llm_scope(
        sig_2025,
        "Code Tour 2025 cuộc thi lập trình thuật toán dành cho sinh viên CNTT. " * 6,
        known_official_season_keys=known_seasons,
    )
    assert dec_2025.accepted is True


def test_duckdb_native_similarity_audit_and_end_to_end_silver_gold(tmp_path: Path) -> None:
    """Verify DuckDB jaro_winkler_similarity audit and full ER -> Silver Parquet -> ODCS Gate -> Gold Star Schema."""
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    raw_comps = er._extract_competitions_from_json_payload(payload)

    duck_hits = er.audit_near_duplicates_duckdb(raw_comps, threshold=0.80)
    assert len(duck_hits) >= 3
    assert any(
        {hit["left_name"], hit["right_name"]}
        == {"Datathon 2026: The Gridbreaker", "Cuộc Thi Khoa Học Dữ Liệu DATATHON 2026"}
        for hit in duck_hits
    )

    # Run _deduplicate_competition_payloads directly like Silver/Gold loader
    deduped = gold._deduplicate_competition_payloads([("fixture.json", payload)])
    assert len(deduped) == 12

    silver_dir = tmp_path / "silver"
    exported_silver = gold.export_silver_parquet(deduped, output_dir=silver_dir, enforce_contract=True)
    assert len(exported_silver) == 3

    gate_report = dc.audit_local_source(silver_dir, fail_fast=True)
    assert gate_report.critical_failed == 0
    assert gate_report.record_counts["competitions"] == 12

    db_path = tmp_path / "gold.duckdb"
    gold_dir = tmp_path / "gold"
    exported_gold = gold.build_gold_star_schema(
        db_path=db_path,
        competitions=deduped,
        source_batch_file="dq04_fixture",
        gold_dir=gold_dir,
        enforce_contract=True,
    )
    assert len(exported_gold) == 15

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        dim_cnt = con.execute("SELECT COUNT(*) FROM dim_competition").fetchone()[0]
        assert dim_cnt == 12
        ct_seasons = con.execute(
            "SELECT COUNT(*) FROM dim_competition WHERE name LIKE 'Code Tour%'"
        ).fetchone()[0]
        assert ct_seasons == 2
    finally:
        con.close()


def test_cli_audit_local_and_benchmark(tmp_path: Path) -> None:
    """Verify CLI --audit-local and --benchmark return exit code 0 and valid JSON outputs."""
    out_local = tmp_path / "local_er.json"
    rc1 = er.main(["--audit-local", str(FIXTURE_PATH), "--out", str(out_local)])
    assert rc1 == 0
    local_json = json.loads(out_local.read_text(encoding="utf-8"))
    assert local_json["report"]["input_count"] == 16
    assert local_json["report"]["output_count"] == 12

    out_bench = tmp_path / "bench_er.json"
    rc2 = er.main(["--benchmark", "--benchmark-sizes", "10,24,40,60", "--out", str(out_bench)])
    assert rc2 == 0
    bench_json = json.loads(out_bench.read_text(encoding="utf-8"))
    assert len(bench_json["measurements"]) == 4


def test_duckdb_blocking_matches_python_blocking_exactly() -> None:
    """Ensure DuckDB SQL temporal blocking produces identical clusters and keys as Python blocking."""
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    comps = er._extract_competitions_from_json_payload(payload)

    res_py, rep_py = er.resolve_competition_entities(comps, source_label="py_blk", blocking_engine="python")
    res_duck, rep_duck = er.resolve_competition_entities(comps, source_label="duck_blk", blocking_engine="duckdb")

    assert rep_py.blocking_engine_used == "python"
    assert rep_duck.blocking_engine_used == "duckdb"
    assert rep_duck.output_count == rep_py.output_count == 12
    assert rep_duck.blocking_comparisons == rep_py.blocking_comparisons
    assert [c.competition_key for c in res_duck] == [c.competition_key for c in res_py]


def test_rules_url_cross_match_deduplicates_cyber_solutions_without_false_merges() -> None:
    """Verify R2B_RULES_URL_CROSS_MATCH merges Cyber Solutions Challenge across Source 1/2 and ignores generic links."""
    from acdp.v2.schemas import Competition

    src1 = Competition(
        name="Cyber Solutions Challenge 2026",
        url="https://cntt.ntt.edu.vn/tin-tuc/khoi-dong-cuoc-thi-mang-may-tinh-va-truyen-thong-du-lieu",
        source_url="https://cntt.ntt.edu.vn/tin-tuc/khoi-dong-cuoc-thi-mang-may-tinh-va-truyen-thong-du-lieu",
        official_rules_url="https://cyber2026.kcntt.edu.vn",
        summary="Cuộc thi An toàn thông tin và Mạng máy tính dành cho sinh viên ĐH Nguyễn Tất Thành năm 2026.",
        organizers=["Khoa CNTT - ĐH Nguyễn Tất Thành"],
        category=["Cybersecurity"],
        season_year=2026,
    )
    src2 = Competition(
        name="Cyber Solutions Challenge 2026",
        url="https://cyber2026.kcntt.edu.vn/",
        source_url="https://cyber2026.kcntt.edu.vn/",
        summary="Cyber Solutions Challenge 2026 về AI và An toàn thông tin.",
        organizers=["Trường Đại học Nguyễn Tất Thành"],
        category=["Cybersecurity", "Artificial Intelligence"],
        season_year=2026,
    )
    decision = er.score_competition_pair(src1, src2)
    assert decision.decision == "AUTO_MERGE"
    assert decision.rule_id == "R2B_RULES_URL_CROSS_MATCH"

    resolved, report = er.resolve_competition_entities([src1, src2], source_label="rules_cross_test")
    assert report.output_count == 1
    assert report.merged_duplicates_count == 1
    assert len(resolved[0].merged_source_urls) >= 2

    # Different season must NOT merge even if official_rules_url points to same domain
    src2_2027 = src2.model_copy(update={"name": "Cyber Solutions Challenge 2027", "season_year": 2027})
    assert er.score_competition_pair(src1, src2_2027).decision == "NON_MATCH"

    # Generic / ignored rules hosts (canva.link, facebook.com, /terms-conditions/) must NOT cross-match
    assert er._extract_rules_match_target("https://canva.link/abc123") == ("", "")
    assert er._extract_rules_match_target("https://www.facebook.com/share/p/14jWu2n4CVd/") == ("", "")
    assert er._extract_rules_match_target("https://onyxdata.co.uk/terms-conditions/") == ("", "")
    assert er._extract_rules_match_target("https://skh.quangngai.gov.vn/upload/rules.pdf") == ("", "")


def test_nttu_dash_and_recap_vs_launch_deduplicates_keeping_launch_survivor() -> None:
    """Exact regression: /tin-tuc/ recap with en-dash merges into /hoat-dong/thong-bao/khoi-dong/ launch post."""
    from acdp.v2.schemas import normalize_competition_name

    name_dash = "Cuộc thi Trí tuệ nhân tạo – Khoa Công nghệ thông tin năm 2026"
    name_plain = "Cuộc thi Trí tuệ nhân tạo Khoa Công nghệ thông tin năm 2026"
    assert normalize_competition_name(name_dash) == normalize_competition_name(name_plain)

    # Thematic subtitle must STILL be stripped cleanly
    _, thematic_slug = normalize_competition_name("Datathon 2026: The Gridbreaker")
    assert "gridbreaker" not in thematic_slug

    recap = Competition(
        name=name_dash,
        url="https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026-but-pha-sang-tao-kien-tao-tuong-lai",
        source_url="https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026-but-pha-sang-tao-kien-tao-tuong-lai",
        summary="Tổng kết và trao giải cuộc thi Trí tuệ nhân tạo năm 2026.",
        organizers=["Khoa Công nghệ thông tin - Đại học Nguyễn Tất Thành"],
        category=["Artificial Intelligence"],
        mode="offline",
        season_year=2026,
    )
    launch = Competition(
        name=name_plain,
        url="https://cntt.ntt.edu.vn/hoat-dong/thong-bao/khoi-dong-cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026/",
        source_url="https://cntt.ntt.edu.vn/hoat-dong/thong-bao/khoi-dong-cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026/",
        summary="Khởi động cuộc thi Trí tuệ nhân tạo năm 2026 dành cho sinh viên.",
        organizers=["Trường Đại học Nguyễn Tất Thành"],
        category=["Artificial Intelligence"],
        mode="offline",
        season_year=2026,
    )

    assert er.classify_post_role(recap.url, recap.name, recap.summary) == er.PostRole.NEWS_RECAP_RESULT
    assert er.classify_post_role(launch.url, launch.name, launch.summary) == er.PostRole.LAUNCH_ANNOUNCEMENT

    resolved, report = er.resolve_competition_entities([recap, launch], source_label="nttu_regression")
    assert len(resolved) == 1
    assert report.merged_duplicates_count == 1
    assert "hoat-dong/thong-bao/khoi-dong" in str(resolved[0].url)
    assert resolved[0].name == name_plain
    assert len(resolved[0].merged_source_urls) == 2
    assert any(
        cat in report.category_counts
        for cat in ("CAT_02_PUNCTUATION_DASH_VARIANT", "CAT_03_RECAP_VS_LAUNCH_POST")
    )


def test_recap_vs_launch_category_matches_when_titles_have_slogan_or_prefix() -> None:
    """CAT_03 merges /tin-tuc/ result post with slogan against /hoat-dong/thong-bao/ launch post on same domain."""
    recap = Competition(
        name="Bế mạc Cuộc thi Trí tuệ nhân tạo Khoa CNTT năm 2026 – Bứt phá sáng tạo kiến tạo tương lai",
        url="https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026-but-pha-sang-tao-kien-tao-tuong-lai",
        source_url="https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026-but-pha-sang-tao-kien-tao-tuong-lai",
        summary="Đã trao giải cuộc thi Trí tuệ nhân tạo năm 2026.",
        organizers=["Khoa CNTT NTT"],
        category=["Artificial Intelligence"],
        mode="offline",
        season_year=2026,
    )
    launch = Competition(
        name="Khởi động Cuộc thi Trí tuệ nhân tạo Khoa CNTT năm 2026",
        url="https://cntt.ntt.edu.vn/hoat-dong/thong-bao/khoi-dong-cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026/",
        source_url="https://cntt.ntt.edu.vn/hoat-dong/thong-bao/khoi-dong-cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026/",
        summary="Thông báo thể lệ và mở đơn đăng ký.",
        organizers=["Khoa CNTT NTT"],
        category=["Artificial Intelligence"],
        mode="offline",
        season_year=2026,
    )
    dec = er.score_competition_pair(recap, launch)
    assert dec.decision == "AUTO_MERGE"
    assert dec.dedup_category in {"CAT_02_PUNCTUATION_DASH_VARIANT", "CAT_03_RECAP_VS_LAUNCH_POST"}

    resolved, _ = er.resolve_competition_entities([recap, launch])
    assert len(resolved) == 1
    assert "hoat-dong/thong-bao/khoi-dong" in str(resolved[0].url)


def test_dedup_categories_taxonomy_and_local_delta_task(tmp_path: Path) -> None:
    """Verify 7-category taxonomy keys and deduplicate_silver_delta dry-run + live commit on local Delta."""
    pytest.importorskip("deltalake")
    from acdp.v2 import delta_storage

    assert len(er.DEDUP_CATEGORIES) == 7
    recap = Competition(
        name="Cuộc thi Trí tuệ nhân tạo – Khoa Công nghệ thông tin năm 2026",
        url="https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026-but-pha-sang-tao-kien-tao-tuong-lai",
        source_url="https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026-but-pha-sang-tao-kien-tao-tuong-lai",
        summary="Tổng kết cuộc thi.",
        organizers=["NTTU"],
        category=["Artificial Intelligence"],
        mode="offline",
        season_year=2026,
    )
    launch = Competition(
        name="Cuộc thi Trí tuệ nhân tạo Khoa Công nghệ thông tin năm 2026",
        url="https://cntt.ntt.edu.vn/hoat-dong/thong-bao/khoi-dong-cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026/",
        source_url="https://cntt.ntt.edu.vn/hoat-dong/thong-bao/khoi-dong-cuoc-thi-tri-tue-nhan-tao-khoa-cong-nghe-thong-tin-nam-2026/",
        summary="Khởi động cuộc thi.",
        organizers=["NTTU"],
        category=["Artificial Intelligence"],
        mode="offline",
        season_year=2026,
    )
    # Assign distinct keys so Delta stores both duplicate rows initially
    r_dup = recap.model_copy(update={"competition_key": "k_recap_ntt_2026"})
    l_dup = launch.model_copy(update={"competition_key": "k_launch_ntt_2026"})

    delta_dir = str(tmp_path / "silver_delta_dedup")
    delta_storage.write_or_merge_competitions(delta_dir, [r_dup, l_dup])
    assert len(delta_storage.read_competitions_from_delta(delta_dir)) == 2

    dry = er.deduplicate_silver_delta(table_uri=delta_dir, dry_run=True)
    assert dry["input_count"] == 2
    assert dry["output_count"] == 1
    assert dry["merged_duplicates_count"] == 1
    assert len(delta_storage.read_competitions_from_delta(delta_dir)) == 2  # untouched

    # Patch export_silver_parquet only for local test to avoid touching R2
    import acdp.v2.gold_star_schema as gss

    orig_export = gss.export_silver_parquet
    try:
        gss.export_silver_parquet = lambda comps, output_dir=None, enforce_contract=True: []  # type: ignore[assignment]
        committed = er.deduplicate_silver_delta(table_uri=delta_dir, dry_run=False)
    finally:
        gss.export_silver_parquet = orig_export  # type: ignore[assignment]

    assert committed["changed"] is True
    assert committed["delta_result"]["version"] == 1
    after = delta_storage.read_competitions_from_delta(delta_dir)
    assert len(after) == 1
    assert "hoat-dong/thong-bao/khoi-dong" in str(after[0].url)
