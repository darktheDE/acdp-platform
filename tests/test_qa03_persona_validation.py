"""Automated tests for TASK-QA-03: Persona, Competitor Benchmark & Advisor Validation."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import yaml

from acdp.v2 import qa03_validation as qv


def test_qa03_contract_passes_full_schema_and_persona_validation() -> None:
    """Verify the canonical QA-03 YAML contract passes all schema and persona checks."""
    report = qv.validate_qa03_contract(qv.DEFAULT_CONTRACT_PATH, include_r2_audit=False)
    assert report.passed is True, f"Unexpected errors: {report.errors}"
    assert report.persona_count == 3
    assert report.competitor_field_count >= 24
    assert report.invalid_schema_targets == []
    assert report.invalid_target_tables == []
    assert report.business_question_count >= 20

    handoff = report.question_metrics["by_downstream_task"]
    assert handoff["TASK-QA-02"] >= 20
    assert handoff["TASK-DQ-05"] >= 15
    assert handoff["TASK-QA-07"] >= 5


def test_competitor_coverage_thresholds() -> None:
    """Verify ACDP covers >= 85% of Devpost/Unstop/YBox fields and includes differentiators."""
    report = qv.validate_qa03_contract(qv.DEFAULT_CONTRACT_PATH, include_r2_audit=False)
    cm = report.competitor_metrics
    assert cm["categories_covered"] == 8
    assert cm["devpost_coverage_pct"] >= 85.0
    assert cm["unstop_coverage_pct"] >= 85.0
    assert cm["ybox_coverage_pct"] >= 85.0
    assert cm["acdp_status_counts"]["acdp_differentiator"] >= 3
    assert cm["acdp_status_counts"]["deferred_kltn"] >= 1


def test_negative_hallucinated_column_fails_validation(tmp_path: Path) -> None:
    """Inject a nonexistent column target and verify validation fails with exit code 1."""
    raw = yaml.safe_load(qv.DEFAULT_CONTRACT_PATH.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    mutated["competitor_field_benchmark"][0]["acdp_targets"].append("silver.competitions.nonexistent_col")

    mutated_path = tmp_path / "bad_col.yaml"
    mutated_path.write_text(yaml.safe_dump(mutated, allow_unicode=True), encoding="utf-8")

    report = qv.validate_qa03_contract(mutated_path)
    assert report.passed is False
    assert any("nonexistent_col" in t for t in report.invalid_schema_targets)
    assert qv.main(["--verify", "--contract", str(mutated_path)]) == 1


def test_negative_insufficient_business_questions_fails(tmp_path: Path) -> None:
    """Verify fewer than 20 business questions triggers a validation error."""
    raw = yaml.safe_load(qv.DEFAULT_CONTRACT_PATH.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    mutated["business_questions"] = mutated["business_questions"][:10]

    mutated_path = tmp_path / "few_questions.yaml"
    mutated_path.write_text(yaml.safe_dump(mutated, allow_unicode=True), encoding="utf-8")

    report = qv.validate_qa03_contract(mutated_path)
    assert report.passed is False
    assert any("Expected >= 20" in e for e in report.errors)


def test_negative_missing_persona_or_invalid_persona_ref_fails(tmp_path: Path) -> None:
    """Verify dropping a persona or referencing P9 fails validation."""
    raw = yaml.safe_load(qv.DEFAULT_CONTRACT_PATH.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    mutated["personas"] = [p for p in mutated["personas"] if p["persona_id"] != "P3"]
    mutated["business_questions"][0]["persona_id"] = "P9"

    mutated_path = tmp_path / "bad_persona.yaml"
    mutated_path.write_text(yaml.safe_dump(mutated, allow_unicode=True), encoding="utf-8")

    report = qv.validate_qa03_contract(mutated_path)
    assert report.passed is False
    assert any("Expected exactly 3 personas" in e for e in report.errors)
    assert any("P9" in e for e in report.errors)


def test_cli_verify_writes_json_report(tmp_path: Path) -> None:
    """Verify CLI --verify --out produces a valid JSON report with exit code 0."""
    out_json = tmp_path / "qa03_report.json"
    exit_code = qv.main(["--verify", "--out", str(out_json)])
    assert exit_code == 0
    assert out_json.exists()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["task_id"] == "TASK-QA-03"
    assert payload["passed"] is True
    assert payload["persona_count"] == 3
    assert payload["business_question_count"] == 24
