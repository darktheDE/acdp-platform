"""Automated Gold Layer Integrity, Surrogate Keys, 13-Edge RI, Silver Reconciliation & Mutation Tests (TASK-DQ-05)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import duckdb
import pytest

from acdp.v2 import gold_validate as gv
from acdp.v2.gold_star_schema import (
    build_gold_star_schema,
    export_silver_parquet,
    load_silver_competitions_with_source,
)

DQ04_FIXTURE = Path("tests/fixtures/dq04/multi_source_and_season_batch.json")
DQ03_VALID_FIXTURE = Path("tests/fixtures/dq03/valid_silver_batch.json")


def _build_clean_parquet_pair(tmp_path: Path, fixture_path: Path = DQ04_FIXTURE) -> tuple[Path, Path]:
    ext_dir = tmp_path / "extractions"
    ext_dir.mkdir(parents=True, exist_ok=True)
    (ext_dir / fixture_path.name).write_text(fixture_path.read_text(encoding="utf-8"), encoding="utf-8")

    comps, src_label = load_silver_competitions_with_source(ext_dir)
    silver_dir = tmp_path / "silver"
    gold_dir = tmp_path / "gold"
    export_silver_parquet(comps, output_dir=silver_dir, enforce_contract=True)
    build_gold_star_schema(
        db_path=None,
        competitions=comps,
        source_batch_file=src_label,
        gold_dir=gold_dir,
        sync_r2=False,
        enforce_contract=True,
    )
    return silver_dir, gold_dir


@pytest.fixture(scope="module")
def clean_dq04_parquet_pair(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Build clean DQ-04 Silver & Gold Parquets once per module and clone per mutation test."""
    base_dir = tmp_path_factory.mktemp("dq05_base")
    return _build_clean_parquet_pair(base_dir)


def _clone_pair(clean_pair: tuple[Path, Path], dst_dir: Path) -> tuple[Path, Path]:
    src_silver, src_gold = clean_pair
    dst_silver = dst_dir / "silver"
    dst_gold = dst_dir / "gold"
    shutil.copytree(src_silver, dst_silver)
    shutil.copytree(src_gold, dst_gold)
    return dst_silver, dst_gold


def _mutate_parquet(parquet_path: Path, sql_transform: str) -> None:
    """Rewrite a single Parquet file using DuckDB SQL transformation for mutation testing."""
    src_escaped = str(parquet_path.resolve()).replace("'", "''")
    tmp_out = parquet_path.with_suffix(".mut.parquet")
    dst_escaped = str(tmp_out.resolve()).replace("'", "''")
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"CREATE TABLE target_tbl AS SELECT * FROM read_parquet('{src_escaped}')")
        con.execute(sql_transform)
        con.execute(f"COPY target_tbl TO '{dst_escaped}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    finally:
        con.close()
    tmp_out.replace(parquet_path)


def test_e2e_post_er_fixture_passes_all_5_suites() -> None:
    """Verify post-ER Silver->Gold build (16 -> 12 contests, 2025 & 2026) passes 50/50 checks + 19/19 QA-02 SQL."""
    report = gv.audit_e2e_fixture(DQ04_FIXTURE)
    assert report.passed is True, report.to_console_table()
    assert report.checks_total == 50
    assert report.checks_passed == 50
    assert report.checks_failed == 0
    assert report.business_questions_total == 19
    assert report.business_questions_passed == 19
    assert report.legacy_views_verified == 4
    assert report.record_counts["silver_competitions"] == 12
    assert report.record_counts["dim_competition"] == 12
    assert report.record_counts["fact_competitions"] == 12
    assert report.reconciliation_summary["domain_bridge_drift_vnd"] <= 1.0
    assert report.reconciliation_summary["org_bridge_drift_vnd"] <= 1.0


def test_valid_silver_batch_edge_cases_pass_all_5_suites() -> None:
    """Verify DQ-03 valid batch (including empty prizes/stages and TBD -> -1) passes all 5 suites."""
    report = gv.audit_e2e_fixture(DQ03_VALID_FIXTURE)
    assert report.passed is True, report.to_console_table()
    assert report.checks_passed == 50
    assert report.business_questions_passed == 19
    assert report.record_counts["silver_competitions"] == 5


def test_mutation_duplicate_grain_detected(
    clean_dq04_parquet_pair: tuple[Path, Path], tmp_path: Path
) -> None:
    """Inject duplicate rows in dim_competition, fact_prize_tiers, and bridge_competition_domain -> G01, G06, G08 FAIL."""
    silver_dir, gold_dir = _clone_pair(clean_dq04_parquet_pair, tmp_path)
    _mutate_parquet(gold_dir / "dim_competition.parquet", "INSERT INTO target_tbl SELECT * FROM target_tbl LIMIT 1")
    _mutate_parquet(gold_dir / "fact_prize_tiers.parquet", "INSERT INTO target_tbl SELECT * FROM target_tbl LIMIT 1")
    _mutate_parquet(gold_dir / "bridge_competition_domain.parquet", "INSERT INTO target_tbl SELECT * FROM target_tbl LIMIT 1")

    report = gv.audit_local_parquet_dirs(silver_dir, gold_dir)
    assert report.passed is False
    failed_ids = {c.check_id for c in report.checks if c.status == "FAIL"}
    assert {"G01", "G06", "G08"}.issubset(failed_ids)


def test_mutation_null_sk_and_bad_enum_and_missing_unknown_member(
    clean_dq04_parquet_pair: tuple[Path, Path], tmp_path: Path
) -> None:
    """Inject NULL FK, invalid enum value, and delete Unknown Member -1 -> K01, K03, K04 FAIL."""
    silver_dir, gold_dir = _clone_pair(clean_dq04_parquet_pair, tmp_path)
    _mutate_parquet(
        gold_dir / "fact_competitions.parquet",
        "UPDATE target_tbl SET reg_deadline_date_sk = NULL WHERE competition_sk = 1",
    )
    _mutate_parquet(
        gold_dir / "dim_competition.parquet",
        "UPDATE target_tbl SET mode_canonical = 'Remote' WHERE competition_sk = 1",
    )
    _mutate_parquet(
        gold_dir / "dim_date.parquet",
        "DELETE FROM target_tbl WHERE date_sk = -1",
    )

    report = gv.audit_local_parquet_dirs(silver_dir, gold_dir)
    assert report.passed is False
    failed_ids = {c.check_id for c in report.checks if c.status == "FAIL"}
    assert {"K01", "K03", "K04"}.issubset(failed_ids)


def test_mutation_kimball_a1_a2_a4_regressions(
    clean_dq04_parquet_pair: tuple[Path, Path], tmp_path: Path
) -> None:
    """Inject Kimball A1 (team_size_max in fact), A2 (organizers in dim), A4 (stale gold_*.parquet) -> K06, K07, K08 FAIL."""
    silver_dir, gold_dir = _clone_pair(clean_dq04_parquet_pair, tmp_path)
    _mutate_parquet(
        gold_dir / "fact_competitions.parquet",
        "ALTER TABLE target_tbl ADD COLUMN team_size_max SMALLINT DEFAULT 4",
    )
    _mutate_parquet(
        gold_dir / "dim_competition.parquet",
        "ALTER TABLE target_tbl ADD COLUMN organizers VARCHAR[] DEFAULT ['Test']",
    )
    (gold_dir / "gold_top_prizes.parquet").write_bytes(b"stale")

    report = gv.audit_local_parquet_dirs(silver_dir, gold_dir)
    assert report.passed is False
    failed_ids = {c.check_id for c in report.checks if c.status == "FAIL"}
    assert {"K06", "K07", "K08"}.issubset(failed_ids)


def test_mutation_orphan_foreign_keys_all_tables(
    clean_dq04_parquet_pair: tuple[Path, Path], tmp_path: Path
) -> None:
    """Inject orphan FKs into every Fact and Bridge table -> R01, R03, R06, R07, R08, R10, R11, R12, R13 FAIL."""
    silver_dir, gold_dir = _clone_pair(clean_dq04_parquet_pair, tmp_path)
    _mutate_parquet(
        gold_dir / "fact_competitions.parquet",
        "UPDATE target_tbl SET reg_deadline_date_sk = 20991231 WHERE competition_sk = 1;"
        "INSERT INTO target_tbl SELECT 9999, -1, -1, -1, -1, 0, 0, 0, 0, 0, 1, NULL, FALSE",
    )
    _mutate_parquet(
        gold_dir / "fact_prize_tiers.parquet",
        "INSERT INTO target_tbl SELECT 9999, 9999, 1, 'Orphan', '0', 0, FALSE",
    )
    _mutate_parquet(
        gold_dir / "fact_timeline_stages.parquet",
        "INSERT INTO target_tbl SELECT 9999, 9999, 1, 'Orphan Stage', 20991231, -1, NULL, NULL, NULL",
    )
    _mutate_parquet(
        gold_dir / "bridge_competition_domain.parquet",
        "INSERT INTO target_tbl VALUES (9999, 99, 1.0)",
    )
    _mutate_parquet(
        gold_dir / "bridge_competition_organizer.parquet",
        "INSERT INTO target_tbl VALUES (9999, 9999, 'organizer', 1.0)",
    )

    report = gv.audit_local_parquet_dirs(silver_dir, gold_dir)
    assert report.passed is False
    failed_ids = {c.check_id for c in report.checks if c.status == "FAIL"}
    assert {"R01", "R03", "R06", "R07", "R08", "R10", "R11", "R12", "R13"}.issubset(failed_ids)


def test_mutation_silver_gold_reconciliation_and_bridge_drift(
    clean_dq04_parquet_pair: tuple[Path, Path], tmp_path: Path
) -> None:
    """Inject count drop, prize drift, bridge weight drift, and prize tier sum drift -> K09, X01, X04, X05, X06, X07, X10 FAIL."""
    silver_dir, gold_dir = _clone_pair(clean_dq04_parquet_pair, tmp_path)
    _mutate_parquet(
        gold_dir / "dim_competition.parquet",
        "DELETE FROM target_tbl WHERE competition_sk = 1",
    )
    _mutate_parquet(
        gold_dir / "fact_competitions.parquet",
        "DELETE FROM target_tbl WHERE competition_sk = 1;"
        "UPDATE target_tbl SET total_prize_vnd = total_prize_vnd + 50000 WHERE competition_sk = 2",
    )
    _mutate_parquet(
        gold_dir / "bridge_competition_domain.parquet",
        "UPDATE target_tbl SET allocation_weight = 0.8 WHERE competition_sk = 2",
    )
    _mutate_parquet(
        gold_dir / "mart_domain_analytics.parquet",
        "UPDATE target_tbl SET allocated_prize_vnd = allocated_prize_vnd + 100000",
    )
    _mutate_parquet(
        gold_dir / "fact_prize_tiers.parquet",
        "UPDATE target_tbl SET estimated_value_vnd = estimated_value_vnd + 10000 WHERE prize_tier_sk = 1",
    )

    report = gv.audit_local_parquet_dirs(silver_dir, gold_dir)
    assert report.passed is False
    failed_ids = {c.check_id for c in report.checks if c.status == "FAIL"}
    assert {"K09", "X01", "X04", "X05", "X06", "X07", "X10"}.issubset(failed_ids)


def test_cli_e2e_fixture_and_corrupted_local_exit_codes(
    clean_dq04_parquet_pair: tuple[Path, Path], tmp_path: Path
) -> None:
    """Verify CLI returns 0 on valid E2E fixture and 1 when auditing corrupted local Parquet."""
    out_json = tmp_path / "dq05_report.json"
    exit_ok = gv.main(["--audit-e2e-fixture", str(DQ04_FIXTURE), "--out", str(out_json)])
    assert exit_ok == 0
    assert out_json.exists()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["passed"] is True
    assert payload["checks_passed"] == 50
    assert payload["business_questions_passed"] == 19

    silver_dir, gold_dir = _clone_pair(clean_dq04_parquet_pair, tmp_path / "mut")
    _mutate_parquet(gold_dir / "fact_competitions.parquet", "DELETE FROM target_tbl WHERE competition_sk = 1")
    exit_fail = gv.main(["--audit-local", str(silver_dir), str(gold_dir)])
    assert exit_fail == 1
