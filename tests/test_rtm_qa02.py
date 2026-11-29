"""Automated bidirectional RTM & orphan-field tests for TASK-QA-02."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import yaml

from acdp.v2 import rtm_audit as ra


def test_rtm_audit_passes_100_pct_forward_and_zero_orphans() -> None:
    """Verify 100% QA-03 BQ traceability, 40/40 API, 11/11 UI, and 0 unexplained orphan fields across 293 cols."""
    report = ra.run_rtm_audit()
    assert report.passed is True, f"Unexpected RTM audit errors: {report.errors}"
    assert report.total_user_stories == 27
    assert report.qa03_bq_total == 24
    assert report.qa03_bq_covered == 24
    assert report.qa03_bq_coverage_pct == 100.0
    assert report.missing_qa03_questions == []
    assert report.invalid_columns == []
    assert report.invalid_endpoints == []
    assert report.invalid_dtos == []
    assert report.invalid_ui_routes == []
    assert report.unexplained_orphan_columns == []
    assert report.extra_ledger_columns == []
    assert report.gold_sql_templates_verified == 19
    assert report.gold_sql_errors == []

    m = report.metrics
    assert m["silver_columns"] == 65
    assert m["gold_columns"] == 146
    assert m["oltp_columns"] == 82
    assert m["total_columns_audited"] == 293
    assert m["api_endpoints_traced"] == m["api_endpoints_total"] == 40
    assert m["ui_routes_traced"] == m["ui_routes_total"] == 11


def test_kimball_bus_matrix_completeness() -> None:
    """Verify all 4 conformed dimensions and 6 business processes are defined in rtm-registry.yaml."""
    raw = yaml.safe_load(ra.DEFAULT_RTM_PATH.read_text(encoding="utf-8"))
    bus = raw["kimball_bus_matrix"]
    assert set(bus["conformed_dimensions"]) == {"dim_competition", "dim_date", "dim_domain", "dim_organizer"}
    assert len(bus["business_processes"]) == 6


def test_negative_unexplained_orphan_column_fails(tmp_path: Path) -> None:
    """Removing 1 column from field_audit_ledger must fail backward traceability with exit code 1."""
    raw = yaml.safe_load(ra.DEFAULT_RTM_PATH.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    mutated["field_audit_ledger"]["silver"]["competitions"].pop("season_year")

    mutated_path = tmp_path / "orphan_rtm.yaml"
    mutated_path.write_text(yaml.safe_dump(mutated, allow_unicode=True), encoding="utf-8")

    report = ra.run_rtm_audit(rtm_path=mutated_path)
    assert report.passed is False
    assert report.unexplained_orphan_columns == ["silver.competitions.season_year"]
    assert ra.main(["--verify", "--contract", str(mutated_path)]) == 1


def test_negative_invalid_api_or_ui_route_fails(tmp_path: Path) -> None:
    """Injecting a nonexistent FastAPI endpoint or Next.js page must fail forward traceability."""
    raw = yaml.safe_load(ra.DEFAULT_RTM_PATH.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    mutated["user_stories"][0]["api_endpoints"].append("GET /api/v1/does-not-exist")
    mutated["user_stories"][0]["ui_routes"].append("/nonexistent-page")

    mutated_path = tmp_path / "bad_routes.yaml"
    mutated_path.write_text(yaml.safe_dump(mutated, allow_unicode=True), encoding="utf-8")

    report = ra.run_rtm_audit(rtm_path=mutated_path)
    assert report.passed is False
    assert any("/api/v1/does-not-exist" in ep for ep in report.invalid_endpoints)
    assert any("/nonexistent-page" in ui for ui in report.invalid_ui_routes)


def test_negative_missing_qa03_business_question_fails(tmp_path: Path) -> None:
    """Unmapping BQ-24 must be flagged in missing_qa03_questions."""
    raw = yaml.safe_load(ra.DEFAULT_RTM_PATH.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    for story in mutated["user_stories"]:
        if story.get("qa03_bq_id") == "BQ-24":
            story["qa03_bq_id"] = None

    mutated_path = tmp_path / "missing_bq.yaml"
    mutated_path.write_text(yaml.safe_dump(mutated, allow_unicode=True), encoding="utf-8")

    report = ra.run_rtm_audit(rtm_path=mutated_path)
    assert report.passed is False
    assert report.missing_qa03_questions == ["BQ-24"]
    assert report.qa03_bq_coverage_pct < 100.0


def test_negative_broken_gold_sql_template_fails(tmp_path: Path) -> None:
    """Breaking a column name inside gold_sql_template must fail DuckDB dry-run verification."""
    raw = yaml.safe_load(ra.DEFAULT_RTM_PATH.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    mutated["user_stories"][0]["gold_sql_template"] = "SELECT nonexistent_col FROM mart_kpi_overview"

    mutated_path = tmp_path / "broken_sql.yaml"
    mutated_path.write_text(yaml.safe_dump(mutated, allow_unicode=True), encoding="utf-8")

    report = ra.run_rtm_audit(rtm_path=mutated_path)
    assert report.passed is False
    assert len(report.gold_sql_errors) == 1


def test_cli_verify_writes_json_report(tmp_path: Path) -> None:
    """Verify CLI --verify --out emits structured JSON report and exits 0."""
    out_json = tmp_path / "qa02_report.json"
    exit_code = ra.main(["--verify", "--out", str(out_json)])
    assert exit_code == 0
    assert out_json.exists()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["task_id"] == "TASK-QA-02"
    assert payload["passed"] is True
    assert payload["qa03_bq_coverage_pct"] == 100.0
    assert payload["unexplained_orphan_columns"] == []
