"""Automated verification tests for TASK-QA-08: CI/CD Pipeline & Offline Data Validation Gate."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from acdp.api.db.duckdb_client import (
    get_duckdb_conn,
    refresh_duckdb_r2_connection,
    reset_duckdb_connection,
)
from acdp.api.services.gold_queries import (
    fetch_analytics_overview,
    fetch_competition_detail,
    fetch_competitions,
)
from acdp.v2 import ci_data_gate

REPO_ROOT = Path(__file__).resolve().parents[1]
CI_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci-validation.yml"
KEEP_ALIVE_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "keep-alive.yml"
DEPLOY_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "deploy-production.yml"
VERCEL_CONFIG_PATH = REPO_ROOT / "apps" / "web" / "vercel.json"
RENDER_BLUEPRINT_PATH = REPO_ROOT / "render.yaml"


def test_ci_workflow_yaml_contract_and_zero_secrets() -> None:
    """Verify ci-validation.yml defines path-filtered main-only jobs with zero secrets and lean dependencies."""
    assert CI_WORKFLOW_PATH.is_file(), "Missing .github/workflows/ci-validation.yml"
    assert KEEP_ALIVE_WORKFLOW_PATH.is_file(), "Missing .github/workflows/keep-alive.yml"

    raw_text = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    found_secrets = set(re.findall(r"secrets\.([A-Z0-9_]+)", raw_text))
    assert found_secrets == set(), (
        f"ci-validation.yml must require zero cloud secrets; found={found_secrets}"
    )

    workflow = yaml.safe_load(raw_text)
    triggers = workflow.get("on", workflow.get(True, {}))
    assert "push" in triggers
    assert triggers["push"].get("branches") == ["main"]
    assert "pull_request" not in triggers, "CI must only run on merged main pushes, not PRs"
    assert "workflow_dispatch" in triggers
    assert "schedule" not in triggers, "Scheduled cron jobs belong exclusively in keep-alive.yml"

    assert workflow.get("permissions") == {"contents": "read"}
    assert workflow.get("concurrency", {}).get("group") == "ci-validation-main"

    jobs = workflow["jobs"]
    expected_jobs = {
        "changes",
        "python-lint-api-security",
        "data-validation-gate",
        "frontend-typecheck-build",
    }
    assert set(jobs.keys()) == expected_jobs

    assert "needs" not in jobs["changes"]
    for job_name, job_cfg in jobs.items():
        assert "timeout-minutes" in job_cfg, f"Job '{job_name}' must declare timeout-minutes"
        assert "refs/heads/main" in str(job_cfg.get("if", "")), (
            f"Job '{job_name}' must enforce refs/heads/main guard"
        )
        if job_name != "changes":
            assert job_cfg.get("needs") == "changes", f"Job '{job_name}' must depend on changes path-filter"

    job1 = jobs["python-lint-api-security"]
    assert job1["services"]["postgres"]["image"] == "postgres:18.7-alpine3.23"
    job1_blob = json.dumps(job1)
    assert "--all-extras" not in job1_blob
    assert "experiment_store pull" not in job1_blob
    assert "audit_doc_drift.py" not in job1_blob
    assert "ruff check src tests" in job1_blob
    assert "acdp.v2.ci_data_gate --seed-ci-gold-dir" in job1_blob
    assert "not docs and not local_experiment and not heavy_extras and not production" in job1_blob
    assert "$GITHUB_STEP_SUMMARY" in job1_blob

    job2_blob = json.dumps(jobs["data-validation-gate"])
    assert "secrets." not in job2_blob
    assert "--extra" not in job2_blob
    assert "acdp.v2.ci_data_gate" in job2_blob
    assert "--run-all" in job2_blob
    assert "$GITHUB_STEP_SUMMARY" in job2_blob

    job3 = jobs["frontend-typecheck-build"]
    assert job3["defaults"]["run"]["working-directory"] == "apps/web"
    job3_blob = json.dumps(job3)
    assert "secrets." not in job3_blob
    assert "apps/web/.next/cache" in job3_blob
    assert "npm ci" in job3_blob
    assert "npm run typecheck" in job3_blob
    assert "SKIP_NEXT_TYPECHECK" in job3_blob
    assert "npm run build" in job3_blob
    assert "$GITHUB_STEP_SUMMARY" in job3_blob

    keep_alive = yaml.safe_load(KEEP_ALIVE_WORKFLOW_PATH.read_text(encoding="utf-8"))
    ka_triggers = keep_alive.get("on", keep_alive.get(True, {}))
    assert "schedule" in ka_triggers
    for ka_job_name, ka_job_cfg in keep_alive["jobs"].items():
        assert "refs/heads/main" in str(ka_job_cfg.get("if", "")), (
            f"Keep-alive job '{ka_job_name}' must enforce refs/heads/main guard"
        )


def test_main_only_ci_cd_and_deploy_rules() -> None:
    """Enforce DIR-025: every GitHub workflow and FE/BE deploy config must execute on main only."""
    workflows_dir = REPO_ROOT / ".github" / "workflows"
    workflow_files = sorted(list(workflows_dir.glob("*.yml")) + list(workflows_dir.glob("*.yaml")))
    assert workflow_files, "Expected GitHub Actions workflows in .github/workflows/"

    for wf_path in workflow_files:
        wf = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
        triggers = wf.get("on", wf.get(True, {}))
        assert "pull_request" not in triggers, f"{wf_path.name} must not trigger on pull_request"
        assert "pull_request_target" not in triggers, f"{wf_path.name} must not trigger on pull_request_target"
        if "push" in triggers:
            assert triggers["push"].get("branches") == ["main"], (
                f"{wf_path.name} push trigger must target ['main'] only"
            )
        if "workflow_run" in triggers:
            assert triggers["workflow_run"].get("branches") == ["main"], (
                f"{wf_path.name} workflow_run trigger must target ['main'] only"
            )
        for job_name, job_cfg in wf.get("jobs", {}).items():
            cond = str(job_cfg.get("if", ""))
            assert "refs/heads/main" in cond or "head_branch == 'main'" in cond, (
                f"{wf_path.name}:{job_name} must declare a main-branch if guard"
            )

    assert DEPLOY_WORKFLOW_PATH.is_file(), "Missing .github/workflows/deploy-production.yml"
    deploy_wf = yaml.safe_load(DEPLOY_WORKFLOW_PATH.read_text(encoding="utf-8"))
    deploy_triggers = deploy_wf.get("on", deploy_wf.get(True, {}))
    assert "CI Validation & Automated Data Quality Gate" in deploy_triggers["workflow_run"]["workflows"]
    for deploy_job_name in ("deploy-backend", "deploy-frontend"):
        assert deploy_job_name in deploy_wf["jobs"]
        deploy_cond = str(deploy_wf["jobs"][deploy_job_name].get("if", ""))
        assert "conclusion == 'success'" in deploy_cond
        assert "head_branch == 'main'" in deploy_cond
        assert "refs/heads/main" in deploy_cond

    assert VERCEL_CONFIG_PATH.is_file(), "Missing apps/web/vercel.json"
    vercel_cfg = json.loads(VERCEL_CONFIG_PATH.read_text(encoding="utf-8"))
    assert vercel_cfg["git"]["deploymentEnabled"] == {"**": False, "main": True}
    assert "VERCEL_GIT_COMMIT_REF" in vercel_cfg["ignoreCommand"]
    assert "main" in vercel_cfg["ignoreCommand"]

    assert RENDER_BLUEPRINT_PATH.is_file(), "Missing render.yaml"
    render_cfg = yaml.safe_load(RENDER_BLUEPRINT_PATH.read_text(encoding="utf-8"))
    svc = render_cfg["services"][0]
    assert svc["branch"] == "main"
    assert svc["autoDeployTrigger"] == "checksPass"
    assert svc["dockerfilePath"] == "./Dockerfile.api"


@pytest.fixture(scope="module")
def cached_gate_report() -> ci_data_gate.CiDataGateReport:
    """Run all 4 offline Medallion CI gates once per module so CLI tests avoid duplicate execution."""
    return ci_data_gate.run_all_ci_data_gates()


def test_ci_data_gate_all_four_medallion_stages_pass_offline(
    cached_gate_report: ci_data_gate.CiDataGateReport,
) -> None:
    """Execute all 4 offline Medallion CI gates (Bronze, Silver ODCS, Gold 5-Suite, 2-Pass Determinism)."""
    report = cached_gate_report
    assert report.passed is True, report.to_console_table()
    assert report.stages_passed == 4
    assert report.stages_total == 4
    assert [s.stage_id for s in report.stages] == [
        "bronze_dq01",
        "silver_odcs_dq03",
        "gold_integrity_dq05",
        "gold_determinism_dq06",
    ]
    assert all(s.passed for s in report.stages)

    bronze, silver, gold, det = report.stages
    assert bronze.metrics["provenance_pass_rate"] == 100.0
    assert bronze.metrics["hash_integrity_pass_rate"] == 100.0
    assert bronze.metrics["immutability_412_ok"] is True
    assert bronze.metrics["tamper_detected"] is True

    assert silver.metrics["odcs_rules_count"] >= 19
    assert silver.metrics["valid_critical_failed"] == 0
    assert silver.metrics["invalid_tripped"] is True

    assert gold.metrics["checks_passed"] == 50
    assert gold.metrics["checks_total"] == 50
    assert gold.metrics["business_questions_passed"] == 19
    assert gold.metrics["legacy_views_verified"] == 4

    assert det.metrics["tables_matched"] == 15
    assert det.metrics["tables_total"] == 15
    assert det.metrics["overall_match"] is True

    summary_md = report.to_github_step_summary()
    assert "| Stage ID | Layer | Status |" in summary_md
    assert "bronze_dq01" in summary_md
    assert "gold_determinism_dq06" in summary_md


def test_ci_data_gate_negative_guards_fail_fast() -> None:
    """Ensure Silver gate trips when fed an invalid fixture as valid_fixture."""
    bad_stage = ci_data_gate.run_silver_ci_gate(
        valid_fixture=ci_data_gate.DEFAULT_INVALID_SILVER_FIXTURE,
        invalid_fixture=ci_data_gate.DEFAULT_INVALID_SILVER_FIXTURE,
    )
    assert bad_stage.passed is False
    assert bad_stage.errors


def test_seed_ci_gold_fixture_and_duckdb_local_override(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify 20-competition CI Gold fixture hydrates DuckDB offline and serves all API queries."""
    gold_dir = tmp_path / "ci-gold"
    seed_info = ci_data_gate.seed_ci_gold_fixture(gold_dir, count=20)
    assert seed_info["competitions_seeded"] == 20
    assert seed_info["parquet_files_count"] == 15

    reset_duckdb_connection()
    monkeypatch.setenv("ACDP_GOLD_LOCAL_DIR", str(gold_dir))
    try:
        refresh_info = refresh_duckdb_r2_connection()
        assert refresh_info["mode"] == "local_ci_fixture_table"
        assert refresh_info["entities_loaded"] == 15
        assert refresh_info["competitions_count"] == 20

        with get_duckdb_conn() as con:
            overview = fetch_analytics_overview(con)
            assert overview.kpi.total_competitions == 20
            assert overview.kpi.unique_domains == 5
            assert len(overview.domains) == 5

            items, total = fetch_competitions(con, page=1, page_size=50)
            assert total == 20
            assert any(item.team_size_max == 1 for item in items)
            assert any(item.team_size_max is not None and item.team_size_max >= 3 for item in items)
            assert any(item.team_size_max is None for item in items)

            _, ai_total = fetch_competitions(con, domain="ai-data-science", page=1, page_size=50)
            assert ai_total == 4

            detail = fetch_competition_detail(con, items[0].competition_key)
            assert detail is not None
            assert len(detail.prizes) == 2
            assert len(detail.timeline_stages) == 2
    finally:
        monkeypatch.delenv("ACDP_GOLD_LOCAL_DIR", raising=False)
        reset_duckdb_connection()


def test_ci_data_gate_cli_exit_codes_and_summary_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cached_gate_report: ci_data_gate.CiDataGateReport,
) -> None:
    """Verify CLI writes JSON report and Markdown step summary with exit code 0."""
    json_out = tmp_path / "qa08-report.json"
    summary_out = tmp_path / "step-summary.md"
    monkeypatch.setattr(ci_data_gate, "run_all_ci_data_gates", lambda: cached_gate_report)

    rc = ci_data_gate.main(
        [
            "--run-all",
            "--json-out",
            str(json_out),
            "--summary-file",
            str(summary_out),
        ]
    )
    assert rc == 0
    assert json_out.is_file()
    assert summary_out.is_file()

    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["passed"] is True
    assert payload["stages_passed"] == 4
    assert "Automated Data Validation Gate" in summary_out.read_text(encoding="utf-8")
