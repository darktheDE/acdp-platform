"""Regression checks for the seven TASK-DOC-03 report corrections."""

import json
import re
import unittest
from pathlib import Path

import pytest

pytestmark = [pytest.mark.docs, pytest.mark.local_experiment]

ROOT = Path(__file__).resolve().parents[1]


def _load_report() -> str:
    return (ROOT / "FINAL-REPORT.MD").read_text(encoding="utf-8")


class Doc03ReportConsistencyTests(unittest.TestCase):
    def test_gold_and_rtm_figures_match_evidence(self):
        report = _load_report()
        audit = json.loads((ROOT / "docs/experiments/data/qa02-rtm-audit-report.json").read_text(encoding="utf-8"))
        self.assertIn("4 bảng chiều, 3 bảng sự kiện, 2 bảng cầu nối", report)
        self.assertNotIn("6 bảng chiều, 2 bảng sự kiện, 1 bảng cầu", report)
        self.assertIn(f"{audit['total_user_stories']} kịch bản người dùng", report)
        self.assertIn(f"{audit['metrics']['api_endpoints_total']} tuyến FastAPI", report)
        self.assertIn(f"{audit['metrics']['total_columns_audited']} cột", report)
        openapi = json.loads((ROOT / "openapi.json").read_text(encoding="utf-8"))
        operations = sum(method.lower() in {"get", "post", "put", "patch", "delete", "head", "options", "trace"}
                         for path in openapi["paths"].values() for method in path)
        self.assertIn(f"{operations} thao tác", report)

    def test_paths_and_oltp_names_match_sources(self):
        report = _load_report()
        models = (ROOT / "src/acdp/api/db/models.py").read_text(encoding="utf-8")
        for table in ("saved_competitions", "competition_teams"):
            self.assertIn(f'__tablename__ = "{table}"', models)
            self.assertIn(f"`{table}`", report)
        for path in ("apps/web/app", "docs/contracts/acdp-silver-competition.odcs.yaml", "tests/api"):
            self.assertTrue((ROOT / path).exists(), path)
        for stale in ("app/(portal)/", "odcs_silver_competitions_v3.yaml", "`fixtures/`, `v2/`", "`bookmarks`, `team_workspaces`"):
            self.assertNotIn(stale, report)

    def test_backup_duckdb_and_prefect_match_sources(self):
        report = _load_report()
        workflow = (ROOT / ".github/workflows/keep-alive.yml").read_text(encoding="utf-8")
        client = (ROOT / "src/acdp/api/db/duckdb_client.py").read_text(encoding="utf-8")
        flow = (ROOT / "src/acdp/v2/flow/medallion_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("backups/oltp", workflow)
        self.assertIn("backups/oltp/", report)
        self.assertNotIn("backups/postgres/", report)
        self.assertIn('duckdb.connect(":memory:")', client)
        self.assertIn("CREATE OR REPLACE {ddl_kind}", client)
        self.assertNotIn("read_only=True", report)
        self.assertIn("src/acdp/v2/flow/medallion_pipeline.py", report)
        self.assertEqual(5, len(re.findall(r"^@task\(", flow, flags=re.MULTILINE)))


if __name__ == "__main__":
    unittest.main()
