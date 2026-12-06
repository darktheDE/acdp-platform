"""TASK-QA-02: Automated End-to-End Requirements Traceability Matrix (RTM) & Orphan Field Auditor.

Introspects live repository artifacts (Silver Arrow schemas, 15 Gold DuckDB tables/marts,
6 PostgreSQL OLTP SQLModel tables, 8 FastAPI routers, Next.js 16 App Router pages, and
upstream TASK-QA-03 business questions) to verify:
1. 100% Forward Traceability from Persona Business Questions -> Silver -> Gold/OLTP -> API -> UI.
2. 100% Backward Traceability (0 unexplained orphan columns across Silver, Gold, and OLTP).
3. SQL dry-run validity for all `gold_sql_template` queries handed off to TASK-DQ-05.

Usage:
    uv run python -m acdp.v2.rtm_audit --verify
    uv run python -m acdp.v2.rtm_audit --verify --out docs/experiments/data/qa02-rtm-audit-report.json
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import duckdb
import yaml
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from sqlmodel import SQLModel

from acdp.api.db import models as _oltp_models  # noqa: F401
from acdp.api.routers import admin, analytics, auth, bookmarks, competitions, health, profile, rag, teams
from acdp.api.schemas import (
    admin as admin_schemas,
)
from acdp.api.schemas import (
    analytics as analytics_schemas,
)
from acdp.api.schemas import (
    auth as auth_schemas,
)
from acdp.api.schemas import (
    bookmarks as bookmark_schemas,
)
from acdp.api.schemas import (
    competitions as comp_schemas,
)
from acdp.api.schemas import (
    profile as profile_schemas,
)
from acdp.api.schemas import (
    rag as rag_schemas,
)
from acdp.api.schemas import (
    teams as team_schemas,
)
from acdp.v2.gold_star_schema import (
    GOLD_ENTITIES,
    SILVER_COMPETITIONS_ARROW_SCHEMA,
    SILVER_PRIZES_ARROW_SCHEMA,
    SILVER_TIMELINE_STAGES_ARROW_SCHEMA,
    _create_data_marts,
    _create_star_schema_ddl,
)

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RTM_PATH = REPO_ROOT / "docs" / "contracts" / "rtm-registry.yaml"
DEFAULT_QA03_PATH = REPO_ROOT / "docs" / "contracts" / "qa03-personas-and-business-questions.yaml"
DEFAULT_WEB_APP_DIR = REPO_ROOT / "apps" / "web" / "app"

ALLOWED_DISPOSITIONS = ("ACTIVE_E2E", "GOVERNANCE_RETAIN", "PLANNED_CYCLE_08_09", "DEPRECATE_OR_FIX")


class BusMatrixProcess(BaseModel):
    process_id: str
    name: str
    grain: str
    fact_or_bridge_tables: list[str]
    dimensions: dict[str, bool]
    oltp_boundary: str


class UserStoryRTM(BaseModel):
    us_id: str
    qa03_bq_id: str | None = None
    persona_id: Literal["P1", "P2", "P3", "P4"]
    nt013_ref: str
    title: str
    status: Literal["implemented_e2e", "partial_pending_cycle08"]
    silver_columns: list[str] = Field(default_factory=list)
    gold_or_oltp_columns: list[str]
    api_endpoints: list[str] = Field(default_factory=list)
    planned_api_endpoints: list[str] = Field(default_factory=list)
    api_dtos: list[str] = Field(default_factory=list)
    ui_routes: list[str] = Field(default_factory=list)
    planned_ui_routes: list[str] = Field(default_factory=list)
    verification_gates: list[str] = Field(default_factory=list)
    gold_sql_template: str | None = None


class FieldAuditEntry(BaseModel):
    disposition: Literal["ACTIVE_E2E", "GOVERNANCE_RETAIN", "PLANNED_CYCLE_08_09", "DEPRECATE_OR_FIX"]
    consumers: list[str] = Field(default_factory=list)
    target_task: str | None = None
    rationale: str


class RTMAuditReport(BaseModel):
    task_id: str = "TASK-QA-02"
    rtm_path: str
    qa03_path: str
    audited_at_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    passed: bool = True
    elapsed_ms: float = 0.0
    errors: list[str] = Field(default_factory=list)
    total_user_stories: int = 0
    qa03_bq_total: int = 0
    qa03_bq_covered: int = 0
    qa03_bq_coverage_pct: float = 0.0
    missing_qa03_questions: list[str] = Field(default_factory=list)
    invalid_columns: list[str] = Field(default_factory=list)
    invalid_endpoints: list[str] = Field(default_factory=list)
    invalid_dtos: list[str] = Field(default_factory=list)
    invalid_ui_routes: list[str] = Field(default_factory=list)
    unexplained_orphan_columns: list[str] = Field(default_factory=list)
    extra_ledger_columns: list[str] = Field(default_factory=list)
    gold_sql_templates_verified: int = 0
    gold_sql_errors: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)

    def to_console_summary(self) -> str:
        m = self.metrics
        lines = [
            "=" * 88,
            f"TASK-QA-02 REQUIREMENTS TRACEABILITY & ORPHAN FIELD AUDIT ({Path(self.rtm_path).name})",
            f"Status: {'PASSED' if self.passed else 'FAILED'} | Elapsed: {self.elapsed_ms:.2f} ms",
            "-" * 88,
            f"User Stories Traced        : {self.total_user_stories} (E2E: {m.get('stories_by_status', {})})",
            f"TASK-QA-03 BQ Coverage     : {self.qa03_bq_covered}/{self.qa03_bq_total} ({self.qa03_bq_coverage_pct}%)",
            f"Kimball Bus Matrix         : {m.get('bus_processes', 0)} processes x {m.get('conformed_dimensions', 0)} conformed dims",
            f"Columns Audited (100% Cov) : {m.get('total_columns_audited', 0)} "
            f"(Silver={m.get('silver_columns', 0)}, Gold={m.get('gold_columns', 0)}, OLTP={m.get('oltp_columns', 0)})",
            f"Unexplained Orphan Columns : {len(self.unexplained_orphan_columns)}",
            f"Disposition Breakdown      : {m.get('disposition_totals', {})}",
            f"Disposition by Layer       : {m.get('dispositions_by_layer', {})}",
            f"API & UI Coverage          : {m.get('api_endpoints_traced', 0)}/{m.get('api_endpoints_total', 0)} FastAPI endpoints | "
            f"{m.get('ui_routes_traced', 0)}/{m.get('ui_routes_total', 0)} Next.js pages",
            f"Gold SQL Templates Dry-Run : {self.gold_sql_templates_verified} verified (0 errors={len(self.gold_sql_errors) == 0})",
        ]
        if self.errors:
            lines.append("-" * 88)
            lines.append("ERRORS:")
            for err in self.errors[:20]:
                lines.append(f"  [ERR] {err}")
        lines.append("=" * 88)
        return "\n".join(lines)


def introspect_live_codebase(web_app_dir: Path = DEFAULT_WEB_APP_DIR) -> dict[str, Any]:
    """Introspect live Silver, Gold, OLTP columns, FastAPI routes, Pydantic DTOs, and Next.js routes."""
    silver: dict[str, set[str]] = {
        "competitions": set(SILVER_COMPETITIONS_ARROW_SCHEMA.names),
        "prizes": set(SILVER_PRIZES_ARROW_SCHEMA.names),
        "timeline_stages": set(SILVER_TIMELINE_STAGES_ARROW_SCHEMA.names),
    }

    gold: dict[str, set[str]] = {}
    con = duckdb.connect(":memory:")
    try:
        _create_star_schema_ddl(con)
        _create_data_marts(con)
        for entity in GOLD_ENTITIES:
            gold[entity] = {str(r[0]) for r in con.execute(f"DESCRIBE {entity}").fetchall()}
    finally:
        con.close()

    oltp: dict[str, set[str]] = {
        tname: {c.name for c in tbl.columns}
        for tname, tbl in SQLModel.metadata.tables.items()
    }

    api_routes: set[str] = set()
    for mod in (health, analytics, competitions, auth, profile, bookmarks, rag, admin, teams):
        for r in mod.router.routes:
            if isinstance(r, APIRoute):
                for method in r.methods:
                    if method not in {"HEAD", "OPTIONS"}:
                        api_routes.add(f"{method} /api/v1{r.path}")

    dtos: set[str] = set()
    for smod in (
        admin_schemas,
        analytics_schemas,
        auth_schemas,
        bookmark_schemas,
        comp_schemas,
        profile_schemas,
        rag_schemas,
        team_schemas,
    ):
        for attr_name in dir(smod):
            obj = getattr(smod, attr_name)
            if isinstance(obj, type) and issubclass(obj, BaseModel) and obj is not BaseModel:
                dtos.add(attr_name)

    ui_routes: set[str] = set()
    if web_app_dir.exists():
        for page_file in web_app_dir.rglob("page.tsx"):
            rel = page_file.parent.relative_to(web_app_dir).as_posix()
            ui_routes.add("/" if rel == "." else "/" + rel)

    return {
        "schemas": {"silver": silver, "gold": gold, "oltp": oltp},
        "api_routes": api_routes,
        "dtos": dtos,
        "ui_routes": ui_routes,
    }


def _col_exists(col_ref: str, schemas: dict[str, dict[str, set[str]]]) -> bool:
    parts = col_ref.split(".")
    if len(parts) != 3:
        return False
    layer, table, col = parts
    return col in schemas.get(layer, {}).get(table, set())


def run_rtm_audit(
    rtm_path: Path = DEFAULT_RTM_PATH,
    qa03_path: Path = DEFAULT_QA03_PATH,
    web_app_dir: Path = DEFAULT_WEB_APP_DIR,
) -> RTMAuditReport:
    """Execute bidirectional Forward + Backward RTM audit and DuckDB Gold SQL dry-run."""
    t0 = time.perf_counter()
    if not rtm_path.exists():
        raise FileNotFoundError(f"RTM contract not found: {rtm_path}")
    if not qa03_path.exists():
        raise FileNotFoundError(f"Upstream QA-03 contract not found: {qa03_path}")

    raw_rtm = yaml.safe_load(rtm_path.read_text(encoding="utf-8"))
    raw_qa03 = yaml.safe_load(qa03_path.read_text(encoding="utf-8"))
    if not isinstance(raw_rtm, dict) or not isinstance(raw_qa03, dict):
        raise ValueError("Invalid YAML root in RTM or QA-03 contract")

    live = introspect_live_codebase(web_app_dir=web_app_dir)
    schemas: dict[str, dict[str, set[str]]] = live["schemas"]
    live_api_routes: set[str] = live["api_routes"]
    live_dtos: set[str] = live["dtos"]
    live_ui_routes: set[str] = live["ui_routes"]

    errors: list[str] = []
    invalid_columns: list[str] = []
    invalid_endpoints: list[str] = []
    invalid_dtos: list[str] = []
    invalid_ui_routes: list[str] = []

    # 1. Kimball Bus Matrix validation
    bus = raw_rtm.get("kimball_bus_matrix") or {}
    conformed_dims = bus.get("conformed_dimensions") or []
    bus_processes = [BusMatrixProcess.model_validate(item) for item in (bus.get("business_processes") or [])]
    if set(conformed_dims) != {"dim_competition", "dim_date", "dim_domain", "dim_organizer"}:
        errors.append(f"Kimball Bus Matrix conformed_dimensions mismatch: {conformed_dims}")
    if len(bus_processes) < 6:
        errors.append(f"Expected >= 6 business processes in Kimball Bus Matrix, got {len(bus_processes)}")

    # 2. Forward Traceability: User Stories & TASK-QA-03 Business Questions
    stories = [UserStoryRTM.model_validate(item) for item in (raw_rtm.get("user_stories") or [])]
    us_ids = {s.us_id for s in stories}
    if len(us_ids) != len(stories):
        errors.append("Duplicate us_id detected in user_stories")

    traced_api_routes: set[str] = set()
    traced_ui_routes: set[str] = set()
    stories_by_status: Counter[str] = Counter()
    stories_by_persona: Counter[str] = Counter()
    traced_bqs: set[str] = set()
    sql_templates: list[tuple[str, str]] = []

    for s in stories:
        stories_by_status[s.status] += 1
        stories_by_persona[s.persona_id] += 1
        if s.qa03_bq_id:
            traced_bqs.add(s.qa03_bq_id)
        if not s.gold_or_oltp_columns:
            errors.append(f"{s.us_id} has empty gold_or_oltp_columns")
        for cref in [*s.silver_columns, *s.gold_or_oltp_columns]:
            if not _col_exists(cref, schemas):
                invalid_columns.append(f"{s.us_id}:{cref}")
        if s.status == "implemented_e2e" and not s.api_endpoints:
            errors.append(f"{s.us_id} is implemented_e2e but has empty api_endpoints")
        for ep in s.api_endpoints:
            if ep not in live_api_routes:
                invalid_endpoints.append(f"{s.us_id}:{ep}")
            else:
                traced_api_routes.add(ep)
        for dto in s.api_dtos:
            if dto not in live_dtos:
                invalid_dtos.append(f"{s.us_id}:{dto}")
        for ui in s.ui_routes:
            if ui not in live_ui_routes:
                invalid_ui_routes.append(f"{s.us_id}:{ui}")
            else:
                traced_ui_routes.add(ui)
        if s.gold_sql_template:
            sql_templates.append((s.us_id, s.gold_sql_template))

    qa03_bqs = {q["bq_id"] for q in (raw_qa03.get("business_questions") or []) if isinstance(q, dict) and q.get("bq_id")}
    missing_bqs = sorted(qa03_bqs - traced_bqs)
    if missing_bqs:
        errors.append(f"Missing TASK-QA-03 business questions in RTM: {missing_bqs}")

    # 3. Backward Traceability: 100% Column Coverage across Silver, Gold, OLTP
    raw_ledger = raw_rtm.get("field_audit_ledger") or {}
    ledger_cols: set[str] = set()
    live_all_cols: set[str] = set()

    for layer, tables_dict in schemas.items():
        for tbl_name, col_set in tables_dict.items():
            for col in col_set:
                live_all_cols.add(f"{layer}.{tbl_name}.{col}")

    disposition_totals: Counter[str] = Counter()
    dispositions_by_layer: dict[str, dict[str, int]] = {
        lyr: {d: 0 for d in ALLOWED_DISPOSITIONS} for lyr in ("silver", "gold", "oltp")
    }

    for layer_name, tables_map in raw_ledger.items():
        if layer_name not in schemas or not isinstance(tables_map, dict):
            errors.append(f"Unexpected layer in field_audit_ledger: {layer_name}")
            continue
        for tbl_name, cols_map in tables_map.items():
            if not isinstance(cols_map, dict):
                continue
            for col_name, entry_raw in cols_map.items():
                full_col = f"{layer_name}.{tbl_name}.{col_name}"
                ledger_cols.add(full_col)
                entry = FieldAuditEntry.model_validate(entry_raw)
                if entry.disposition == "ACTIVE_E2E" and not entry.consumers:
                    errors.append(f"ACTIVE_E2E column {full_col} must list at least one consumer US-*")
                for cid in entry.consumers:
                    if cid not in us_ids:
                        errors.append(f"Ledger column {full_col} references unknown story {cid}")
                if not entry.rationale.strip():
                    errors.append(f"Ledger column {full_col} has empty rationale")
                disposition_totals[entry.disposition] += 1
                dispositions_by_layer[layer_name][entry.disposition] += 1

    unexplained_orphans = sorted(live_all_cols - ledger_cols)
    extra_ledger_cols = sorted(ledger_cols - live_all_cols)
    if unexplained_orphans:
        errors.append(f"Unexplained orphan columns missing from field_audit_ledger: {unexplained_orphans}")
    if extra_ledger_cols:
        errors.append(f"Ledger lists nonexistent columns: {extra_ledger_cols}")

    if invalid_columns:
        errors.append(f"Invalid column references in user_stories: {invalid_columns}")
    if invalid_endpoints:
        errors.append(f"Invalid FastAPI endpoint references: {invalid_endpoints}")
    if invalid_dtos:
        errors.append(f"Invalid DTO references: {invalid_dtos}")
    if invalid_ui_routes:
        errors.append(f"Invalid Next.js UI route references: {invalid_ui_routes}")

    # 4. DuckDB Gold SQL Dry-Run Verification for TASK-DQ-05 Handoff
    sql_errors: list[str] = []
    con = duckdb.connect(":memory:")
    try:
        _create_star_schema_ddl(con)
        _create_data_marts(con)
        for us_id, sql_stmt in sql_templates:
            try:
                con.execute(sql_stmt).fetchall()
            except duckdb.Error as exc:
                sql_errors.append(f"{us_id}: {exc}")
    finally:
        con.close()

    if sql_errors:
        errors.append(f"Gold SQL dry-run errors: {sql_errors}")

    silver_count = sum(len(cols) for cols in schemas["silver"].values())
    gold_count = sum(len(cols) for cols in schemas["gold"].values())
    oltp_count = sum(len(cols) for cols in schemas["oltp"].values())
    qa03_total = len(qa03_bqs)
    qa03_cov = len(qa03_bqs & traced_bqs)
    cov_pct = round((qa03_cov / qa03_total) * 100.0, 1) if qa03_total else 0.0

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return RTMAuditReport(
        rtm_path=str(rtm_path),
        qa03_path=str(qa03_path),
        passed=len(errors) == 0,
        elapsed_ms=elapsed_ms,
        errors=errors,
        total_user_stories=len(stories),
        qa03_bq_total=qa03_total,
        qa03_bq_covered=qa03_cov,
        qa03_bq_coverage_pct=cov_pct,
        missing_qa03_questions=missing_bqs,
        invalid_columns=invalid_columns,
        invalid_endpoints=invalid_endpoints,
        invalid_dtos=invalid_dtos,
        invalid_ui_routes=invalid_ui_routes,
        unexplained_orphan_columns=unexplained_orphans,
        extra_ledger_columns=extra_ledger_cols,
        gold_sql_templates_verified=len(sql_templates) - len(sql_errors),
        gold_sql_errors=sql_errors,
        metrics={
            "stories_by_status": dict(sorted(stories_by_status.items())),
            "stories_by_persona": dict(sorted(stories_by_persona.items())),
            "conformed_dimensions": len(conformed_dims),
            "bus_processes": len(bus_processes),
            "silver_columns": silver_count,
            "gold_columns": gold_count,
            "oltp_columns": oltp_count,
            "total_columns_audited": len(live_all_cols),
            "disposition_totals": dict(disposition_totals),
            "dispositions_by_layer": dispositions_by_layer,
            "api_endpoints_traced": len(traced_api_routes),
            "api_endpoints_total": len(live_api_routes),
            "ui_routes_traced": len(traced_ui_routes),
            "ui_routes_total": len(live_ui_routes),
        },
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TASK-QA-02 Automated RTM & Orphan Field Auditor")
    parser.add_argument("--verify", action="store_true", help="Run full bidirectional RTM audit")
    parser.add_argument("--contract", type=Path, default=DEFAULT_RTM_PATH, help="Path to rtm-registry.yaml")
    parser.add_argument("--qa03", type=Path, default=DEFAULT_QA03_PATH, help="Path to QA-03 YAML")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args(argv)

    report = run_rtm_audit(rtm_path=args.contract, qa03_path=args.qa03)
    print(report.to_console_summary())
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        print(f">> [QA-02 RTM REPORT SAVED] -> {args.out}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
