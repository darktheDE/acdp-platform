"""TASK-QA-03: Persona, Competitor Field Benchmark & Advisor Schema Validation (ACDP v2).

Validates `docs/contracts/qa03-personas-and-business-questions.yaml` against live
introspected schemas (Silver Arrow schemas, Gold 15 DuckDB entities, PostgreSQL OLTP
SQLModel tables) with zero hardcoded column lists, computes competitor coverage metrics
(Devpost, Unstop, YBox.vn vs ACDP), and optionally audits live Cloudflare R2 fill rates.

Usage:
    uv run python -m acdp.v2.qa03_validation --verify
    uv run python -m acdp.v2.qa03_validation --verify --audit-r2 --out docs/experiments/data/qa03-validation-summary.json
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
from pydantic import BaseModel, Field
from sqlmodel import SQLModel

from acdp.api.db import models as _oltp_models  # noqa: F401
from acdp.config import settings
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

DEFAULT_CONTRACT_PATH = (
    Path(__file__).resolve().parents[3] / "docs" / "contracts" / "qa03-personas-and-business-questions.yaml"
)

EXPECTED_COMPETITOR_CATEGORIES: tuple[str, ...] = (
    "identity_and_source",
    "domain_and_skills",
    "timeline_and_stages",
    "team_and_collaboration",
    "eligibility_and_scope",
    "prizes_and_fees",
    "format_and_location",
    "advisor_and_academic_analytics",
)
EXPECTED_PERSONA_IDS: tuple[str, ...] = ("P1", "P2", "P3")
EXPECTED_DOWNSTREAM_TASKS: tuple[str, ...] = ("TASK-QA-02", "TASK-DQ-05", "TASK-QA-07")


class JourneyStep(BaseModel):
    step: int
    screen: str
    action: str
    expected_outcome: str


class PersonaSpec(BaseModel):
    persona_id: str
    name: str
    representative_profile: str
    role_tag: str
    primary_goals: list[str]
    pain_points: list[str]
    key_filters_needed: list[str]
    required_schema_attributes: list[str]
    user_journey: list[JourneyStep]
    scenarios: list[str]
    success_metrics: list[str]


class CompetitorFieldSpec(BaseModel):
    field_id: str
    category: str
    label: str
    devpost: str
    unstop: str
    ybox: str
    acdp_status: Literal["covered_live", "covered_silver_v2", "acdp_differentiator", "deferred_kltn"]
    acdp_targets: list[str] = Field(default_factory=list)
    persona_ids: list[str]


class AdvisorConsultationEntry(BaseModel):
    consult_id: str
    topic: str
    source_ref: str
    feedback_summary: str
    schema_and_architecture_impact: list[str]
    status: str


class AdvisorSignOffItem(BaseModel):
    item_id: str
    statement: str
    target_artifacts: list[str]
    status: str


class AdvisorConsultationLog(BaseModel):
    consult_entries: list[AdvisorConsultationEntry] = Field(alias="entries")
    sign_off_checklist: list[AdvisorSignOffItem]


class BusinessQuestionSpec(BaseModel):
    bq_id: str
    persona_id: str
    priority: Literal["P0", "P1"]
    question_vi: str
    target_layers: list[Literal["silver", "gold", "oltp", "rag"]]
    target_tables: list[str]
    downstream_tasks: list[str]
    acceptance_signal: str


class QA03ValidationReport(BaseModel):
    task_id: str = "TASK-QA-03"
    contract_path: str
    validated_at_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    passed: bool = True
    elapsed_ms: float = 0.0
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    persona_count: int = 0
    competitor_field_count: int = 0
    invalid_schema_targets: list[str] = Field(default_factory=list)
    invalid_target_tables: list[str] = Field(default_factory=list)
    business_question_count: int = 0
    competitor_metrics: dict[str, Any] = Field(default_factory=dict)
    question_metrics: dict[str, Any] = Field(default_factory=dict)
    r2_fill_rates: dict[str, Any] | None = None

    def to_console_summary(self) -> str:
        cm = self.competitor_metrics
        qm = self.question_metrics
        lines = [
            "=" * 88,
            f"TASK-QA-03 VALIDATION REPORT ({self.contract_path})",
            f"Status: {'PASSED' if self.passed else 'FAILED'} | Elapsed: {self.elapsed_ms:.2f} ms",
            "-" * 88,
            f"Personas Standardized      : {self.persona_count}/3 ({', '.join(EXPECTED_PERSONA_IDS)})",
            f"Competitor Benchmark Fields: {self.competitor_field_count} across {cm.get('categories_covered', 0)}/8 categories",
            f"  - ACDP Status Breakdown  : {cm.get('acdp_status_counts', {})}",
            f"  - Devpost Field Coverage : {cm.get('devpost_covered_by_acdp', 0)}/{cm.get('devpost_total_applicable', 0)} ({cm.get('devpost_coverage_pct', 0.0)}%)",
            f"  - Unstop Field Coverage  : {cm.get('unstop_covered_by_acdp', 0)}/{cm.get('unstop_total_applicable', 0)} ({cm.get('unstop_coverage_pct', 0.0)}%)",
            f"  - YBox Field Coverage    : {cm.get('ybox_covered_by_acdp', 0)}/{cm.get('ybox_total_applicable', 0)} ({cm.get('ybox_coverage_pct', 0.0)}%)",
            f"  - Schema Target Errors   : {len(self.invalid_schema_targets)} hallucinated columns",
            f"Business Questions         : {self.business_question_count} (>= 20 required)",
            f"  - By Persona             : {qm.get('by_persona', {})}",
            f"  - By Priority            : {qm.get('by_priority', {})}",
            f"  - By Target Layer        : {qm.get('by_layer', {})}",
            f"  - Downstream Handoff     : {qm.get('by_downstream_task', {})}",
        ]
        if self.r2_fill_rates:
            lines.append("-" * 88)
            lines.append(
                f"Live R2 Read-Only Fill Audit (n={self.r2_fill_rates.get('silver_competitions_count', 0)} Silver / "
                f"{self.r2_fill_rates.get('gold_competitions_count', 0)} Gold):"
            )
            for field_name, stats in self.r2_fill_rates.get("fields", {}).items():
                lines.append(
                    f"  - {field_name:<34}: {stats['non_empty']}/{stats['total']} ({stats['pct']}%)"
                )
        if self.errors:
            lines.append("-" * 88)
            lines.append("ERRORS:")
            for err in self.errors:
                lines.append(f"  [ERR] {err}")
        if self.warnings:
            lines.append("-" * 88)
            lines.append("WARNINGS:")
            for w in self.warnings:
                lines.append(f"  [WARN] {w}")
        lines.append("=" * 88)
        return "\n".join(lines)


def introspect_repo_schemas() -> dict[str, dict[str, set[str]]]:
    """Introspect exact column sets of Silver, Gold, and OLTP tables from live source code."""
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
            cols = {str(r[0]) for r in con.execute(f"DESCRIBE {entity}").fetchall()}
            gold[entity] = cols
    finally:
        con.close()

    oltp: dict[str, set[str]] = {
        tname: {c.name for c in tbl.columns}
        for tname, tbl in SQLModel.metadata.tables.items()
    }
    return {"silver": silver, "gold": gold, "oltp": oltp}


def _platform_has_field(value: str) -> bool:
    norm = value.strip().lower()
    return norm.startswith("supported") or norm.startswith("partial")


def _validate_target_column(ref: str, schemas: dict[str, dict[str, set[str]]]) -> bool:
    parts = ref.split(".")
    if len(parts) != 3:
        return False
    layer, table, col = parts
    return col in schemas.get(layer, {}).get(table, set())


def _validate_target_table(ref: str, schemas: dict[str, dict[str, set[str]]]) -> bool:
    parts = ref.split(".")
    if len(parts) != 2:
        return False
    layer, table = parts
    return table in schemas.get(layer, {})


def audit_r2_benchmarked_fill_rates() -> dict[str, Any]:
    """Measure non-empty fill rates for key benchmarked fields on read-only Cloudflare R2 Parquets."""
    if not settings.bucket_name:
        raise RuntimeError("BUCKET_NAME is required in .env to run --audit-r2.")
    bucket = settings.bucket_name.strip().strip("/")
    con = duckdb.connect(":memory:")
    try:
        settings.configure_duckdb_r2(con)
        con.execute(f"CREATE TABLE silver_comp AS SELECT * FROM read_parquet('s3://{bucket}/silver/competitions.parquet')")
        con.execute(f"CREATE TABLE gold_dim AS SELECT * FROM read_parquet('s3://{bucket}/gold/dim_competition.parquet')")
        con.execute(f"CREATE TABLE gold_fact AS SELECT * FROM read_parquet('s3://{bucket}/gold/fact_competitions.parquet')")
        con.execute(f"CREATE TABLE gold_exp AS SELECT * FROM read_parquet('s3://{bucket}/gold/mart_competition_explorer.parquet')")

        silver_n = int(con.execute("SELECT COUNT(*) FROM silver_comp").fetchone()[0])
        gold_n = int(con.execute("SELECT COUNT(*) FROM gold_dim").fetchone()[0])

        queries: dict[str, tuple[str, int]] = {
            "silver.url": ("SELECT COUNT(*) FROM silver_comp WHERE url IS NOT NULL AND TRIM(url) != ''", silver_n),
            "silver.registration_deadline_date": ("SELECT COUNT(*) FROM silver_comp WHERE registration_deadline_date IS NOT NULL", silver_n),
            "silver.team_size_max": ("SELECT COUNT(*) FROM silver_comp WHERE team_size_max IS NOT NULL", silver_n),
            "silver.required_skills": ("SELECT COUNT(*) FROM silver_comp WHERE len(required_skills) > 0", silver_n),
            "silver.official_rules_url": ("SELECT COUNT(*) FROM silver_comp WHERE official_rules_url IS NOT NULL AND TRIM(official_rules_url) != ''", silver_n),
            "silver.organizer_contact": ("SELECT COUNT(*) FROM silver_comp WHERE organizer_contact IS NOT NULL AND TRIM(organizer_contact) != ''", silver_n),
            "gold.total_prize_vnd_gt_0": ("SELECT COUNT(*) FROM gold_fact WHERE total_prize_vnd > 0", gold_n),
            "gold.prize_tier_count_gt_0": ("SELECT COUNT(*) FROM gold_fact WHERE prize_tier_count > 0", gold_n),
            "gold.stage_count_gt_0": ("SELECT COUNT(*) FROM gold_fact WHERE stage_count > 0", gold_n),
            "gold.mode_canonical_known": ("SELECT COUNT(*) FROM gold_dim WHERE mode_canonical != 'Unknown'", gold_n),
            "gold.domain_classified": ("SELECT COUNT(*) FROM gold_exp WHERE NOT list_contains(domain_slugs, 'unclassified')", gold_n),
        }
        fields_stats: dict[str, dict[str, Any]] = {}
        for label, (sql, total) in queries.items():
            non_empty = int(con.execute(sql).fetchone()[0])
            pct = round((non_empty / total) * 100.0, 1) if total > 0 else 0.0
            fields_stats[label] = {"non_empty": non_empty, "total": total, "pct": pct}

        return {
            "source_bucket": f"s3://{bucket}/",
            "silver_competitions_count": silver_n,
            "gold_competitions_count": gold_n,
            "fields": fields_stats,
        }
    finally:
        con.close()


def validate_qa03_contract(
    contract_path: Path = DEFAULT_CONTRACT_PATH,
    *,
    include_r2_audit: bool = False,
) -> QA03ValidationReport:
    """Validate the QA-03 YAML contract against introspected repo schemas and quantitative thresholds."""
    t0 = time.perf_counter()
    if not contract_path.exists():
        raise FileNotFoundError(f"QA-03 contract file not found: {contract_path}")

    raw = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid YAML root in {contract_path}")

    schemas = introspect_repo_schemas()
    errors: list[str] = []
    warnings: list[str] = []
    invalid_targets: list[str] = []
    invalid_tables: list[str] = []

    # 1. Validate Personas
    raw_personas = raw.get("personas") or []
    personas = [PersonaSpec.model_validate(item) for item in raw_personas]
    persona_ids = [p.persona_id for p in personas]
    if len(personas) != 3 or set(persona_ids) != set(EXPECTED_PERSONA_IDS):
        errors.append(
            f"Expected exactly 3 personas {EXPECTED_PERSONA_IDS}, got {persona_ids}"
        )
    for p in personas:
        if len(p.user_journey) < 4:
            errors.append(f"Persona {p.persona_id} user_journey has fewer than 4 steps ({len(p.user_journey)})")
        if not p.primary_goals or not p.pain_points or not p.scenarios:
            errors.append(f"Persona {p.persona_id} missing primary_goals, pain_points, or scenarios")
        for attr in p.required_schema_attributes:
            if not _validate_target_column(attr, schemas):
                invalid_targets.append(f"{p.persona_id}:{attr}")

    # 2. Validate Competitor Field Benchmark
    raw_fields = raw.get("competitor_field_benchmark") or []
    fields = [CompetitorFieldSpec.model_validate(item) for item in raw_fields]
    field_ids = [f.field_id for f in fields]
    if len(field_ids) != len(set(field_ids)):
        errors.append("Duplicate field_id detected in competitor_field_benchmark")

    seen_categories = {f.category for f in fields}
    missing_cats = [c for c in EXPECTED_COMPETITOR_CATEGORIES if c not in seen_categories]
    if missing_cats:
        errors.append(f"Competitor benchmark missing expected categories: {missing_cats}")

    status_counts: Counter[str] = Counter()
    devpost_total = devpost_cov = 0
    unstop_total = unstop_cov = 0
    ybox_total = ybox_cov = 0

    for f in fields:
        status_counts[f.acdp_status] += 1
        if f.acdp_status != "deferred_kltn" and not f.acdp_targets:
            errors.append(f"Field {f.field_id} ({f.acdp_status}) must specify at least one acdp_targets column")
        for target in f.acdp_targets:
            if not _validate_target_column(target, schemas):
                invalid_targets.append(f"{f.field_id}:{target}")
        for pid in f.persona_ids:
            if pid not in EXPECTED_PERSONA_IDS:
                errors.append(f"Field {f.field_id} references unknown persona_id {pid}")

        acdp_covers = f.acdp_status != "deferred_kltn"
        if _platform_has_field(f.devpost):
            devpost_total += 1
            if acdp_covers:
                devpost_cov += 1
        if _platform_has_field(f.unstop):
            unstop_total += 1
            if acdp_covers:
                unstop_cov += 1
        if _platform_has_field(f.ybox):
            ybox_total += 1
            if acdp_covers:
                ybox_cov += 1

    # 3. Validate Advisor Consultation Log
    raw_adv = raw.get("advisor_consultation_log") or []
    adv_entries = [AdvisorConsultationEntry.model_validate(item) for item in raw_adv]
    sign_off_items = [AdvisorSignOffItem.model_validate(item) for item in (raw.get("sign_off_checklist") or [])]
    if len(adv_entries) < 4:
        errors.append(f"Expected >= 4 advisor consultation records, found {len(adv_entries)}")
    if len(sign_off_items) < 4:
        errors.append(f"Expected >= 4 advisor sign_off_checklist items, found {len(sign_off_items)}")

    # 4. Validate Business Questions (>= 20)
    raw_questions = raw.get("business_questions") or []
    questions = [BusinessQuestionSpec.model_validate(item) for item in raw_questions]
    if len(questions) < 20:
        errors.append(f"Expected >= 20 priority business questions, found {len(questions)}")

    bq_ids = [q.bq_id for q in questions]
    if len(bq_ids) != len(set(bq_ids)):
        errors.append("Duplicate bq_id detected in business_questions")

    by_persona: Counter[str] = Counter()
    by_priority: Counter[str] = Counter()
    by_layer: Counter[str] = Counter()
    by_downstream: Counter[str] = Counter()

    for q in questions:
        if q.persona_id not in EXPECTED_PERSONA_IDS:
            errors.append(f"Question {q.bq_id} references unknown persona_id {q.persona_id}")
        by_persona[q.persona_id] += 1
        by_priority[q.priority] += 1
        for lyr in q.target_layers:
            by_layer[lyr] += 1
        for ds in q.downstream_tasks:
            by_downstream[ds] += 1
        for tbl in q.target_tables:
            if not _validate_target_table(tbl, schemas):
                invalid_tables.append(f"{q.bq_id}:{tbl}")

    for ds in EXPECTED_DOWNSTREAM_TASKS:
        if by_downstream[ds] == 0:
            errors.append(f"Downstream task {ds} has 0 assigned business questions")

    if invalid_targets:
        errors.append(f"Invalid or hallucinated schema columns: {invalid_targets}")
    if invalid_tables:
        errors.append(f"Invalid or hallucinated schema tables: {invalid_tables}")

    r2_stats: dict[str, Any] | None = None
    if include_r2_audit:
        r2_stats = audit_r2_benchmarked_fill_rates()

    competitor_metrics = {
        "categories_covered": len(seen_categories),
        "acdp_status_counts": dict(status_counts),
        "devpost_total_applicable": devpost_total,
        "devpost_covered_by_acdp": devpost_cov,
        "devpost_coverage_pct": round((devpost_cov / devpost_total) * 100.0, 1) if devpost_total else 0.0,
        "unstop_total_applicable": unstop_total,
        "unstop_covered_by_acdp": unstop_cov,
        "unstop_coverage_pct": round((unstop_cov / unstop_total) * 100.0, 1) if unstop_total else 0.0,
        "ybox_total_applicable": ybox_total,
        "ybox_covered_by_acdp": ybox_cov,
        "ybox_coverage_pct": round((ybox_cov / ybox_total) * 100.0, 1) if ybox_total else 0.0,
    }
    question_metrics = {
        "by_persona": dict(sorted(by_persona.items())),
        "by_priority": dict(sorted(by_priority.items())),
        "by_layer": dict(sorted(by_layer.items())),
        "by_downstream_task": dict(sorted(by_downstream.items())),
        "advisor_consultation_count": len(adv_entries),
        "advisor_sign_off_items": len(sign_off_items),
    }

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return QA03ValidationReport(
        contract_path=str(contract_path),
        passed=len(errors) == 0,
        elapsed_ms=elapsed_ms,
        errors=errors,
        warnings=warnings,
        persona_count=len(personas),
        competitor_field_count=len(fields),
        invalid_schema_targets=invalid_targets,
        invalid_target_tables=invalid_tables,
        business_question_count=len(questions),
        competitor_metrics=competitor_metrics,
        question_metrics=question_metrics,
        r2_fill_rates=r2_stats,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate TASK-QA-03 Persona, Competitor & Business Questions Contract")
    parser.add_argument("--verify", action="store_true", help="Run full contract & schema validation")
    parser.add_argument("--contract", type=Path, default=DEFAULT_CONTRACT_PATH, help="Path to QA-03 YAML contract")
    parser.add_argument("--audit-r2", action="store_true", help="Include read-only live Cloudflare R2 fill rate audit")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args(argv)

    if not args.verify and not args.audit_r2:
        args.verify = True

    report = validate_qa03_contract(args.contract, include_r2_audit=args.audit_r2)
    print(report.to_console_summary())
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        print(f">> [QA-03 REPORT SAVED] -> {args.out}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
