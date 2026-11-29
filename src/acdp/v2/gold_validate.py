"""TASK-DQ-05: Automated Gold Layer Integrity, Referential Integrity & Silver Reconciliation Engine.

Verifies the Two-Tier Gold Star Schema (9 Core tables + 6 OBT Data Marts = 15 Parquet files)
across 5 deterministic DuckDB SQL + Serving API suites (0 new pip dependencies):
1. Suite 1 (G01-G15): Declared Kimball grain & uniqueness across all 15 Gold entities (dbt unique).
2. Suite 2 (K01-K10): Surrogate keys, Not-Null, Unknown Member (-1), accepted_values,
   Kimball A1/A2/A4 compliance, and bridge allocation_weight invariants.
3. Suite 3 (R01-R13): Referential Integrity across all 13 FK edges (dbt relationships, 0 orphans).
4. Suite 4 (X01-X12): Silver-to-Gold reconciliation (row parity, symmetric key diff, prize
   conservation <= 1.0 VND, child counts, and FastAPI gold_queries serving parity).
5. Suite 5 (BQ-01..BQ-24 Gold subset): Executes 100% of the 19 Gold SQL business question
   templates defined in `docs/contracts/rtm-registry.yaml` (TASK-QA-02) plus 4 legacy views.

Usage:
    uv run python -m acdp.v2.gold_validate --audit-e2e-fixture tests/fixtures/dq04/multi_source_and_season_batch.json
    uv run python -m acdp.v2.gold_validate --audit-r2 --out docs/experiments/data/dq05-r2-live-audit-report.json
    uv run python -m acdp.v2.gold_validate --audit-local <silver_dir> <gold_dir>
    uv run python -m acdp.v2.gold_validate --benchmark --out docs/experiments/data/dq05-benchmark-results.json
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import duckdb
import yaml
from pydantic import BaseModel, Field

from acdp.api.services.gold_queries import (
    check_competition_name,
    fetch_analytics_overview,
    fetch_competition_detail,
    fetch_competitions,
    fetch_gold_metadata_map,
    fetch_seasonality,
    invalidate_gold_mart_cache,
)
from acdp.config import settings
from acdp.v2.gold_star_schema import (
    GOLD_ENTITIES,
    build_gold_star_schema,
    export_silver_parquet,
    load_silver_competitions_with_source,
)
from acdp.v2.schemas import Competition, PrizeTier, TimelineStage

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RTM_PATH = REPO_ROOT / "docs" / "contracts" / "rtm-registry.yaml"
SILVER_ENTITIES: tuple[str, ...] = ("competitions", "prizes", "timeline_stages")

ACCEPTED_MODES = ("Online", "Offline", "Hybrid", "Unknown")
ACCEPTED_TEAM_PROFILES = ("Individual (1)", "Small Team (2-4)", "Large Team (5+)", "Unspecified")
ACCEPTED_REG_STATUSES = ("open", "upcoming", "closed", "unknown")
ACCEPTED_ROLE_TYPES = ("organizer", "partner_sponsor")
ACCEPTED_ORG_TIERS = ("University", "Enterprise", "Government/Agency", "Community", "Unknown")
ACCEPTED_ACADEMIC_TERMS = ("HK1", "HK2", "Hè", "Không xác định")


class GoldCheckViolation(BaseModel):
    """Sample failure detail for a Gold integrity or reconciliation check."""

    check_id: str
    table_name: str
    key_sample: str | None = None
    message: str


class GoldCheckResult(BaseModel):
    """Outcome of a single Grain, SK/Kimball, RI, or Reconciliation assertion."""

    check_id: str
    name: str
    suite: Literal["grain", "sk_kimball", "referential_integrity", "reconciliation"]
    dbt_equivalent: str
    status: Literal["PASS", "FAIL"]
    checked_count: int = 0
    failed_count: int = 0
    duration_ms: float = 0.0
    sample_violations: list[GoldCheckViolation] = Field(default_factory=list)


class BusinessQuestionExecResult(BaseModel):
    """Execution outcome for one TASK-QA-02 Gold SQL business question."""

    us_id: str
    qa03_bq_id: str
    persona_id: str
    title: str
    status: Literal["PASS", "FAIL"]
    row_count: int = 0
    duration_ms: float = 0.0
    error: str | None = None


class GoldValidationReport(BaseModel):
    """Complete TASK-DQ-05 5-Suite validation report."""

    task_id: str = "TASK-DQ-05"
    source_label: str
    mode: str
    validated_at_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    passed: bool = True
    elapsed_ms: float = 0.0
    checks_total: int = 0
    checks_passed: int = 0
    checks_failed: int = 0
    business_questions_total: int = 0
    business_questions_passed: int = 0
    legacy_views_verified: int = 0
    record_counts: dict[str, int] = Field(default_factory=dict)
    reconciliation_summary: dict[str, Any] = Field(default_factory=dict)
    suite_breakdown: dict[str, dict[str, int]] = Field(default_factory=dict)
    checks: list[GoldCheckResult] = Field(default_factory=list)
    business_questions: list[BusinessQuestionExecResult] = Field(default_factory=list)

    def to_console_table(self) -> str:
        lines = [
            "=" * 94,
            f"TASK-DQ-05 GOLD INTEGRITY, REFERENTIAL & SILVER RECONCILIATION ({self.source_label})",
            f"Mode: {self.mode} | Status: {'PASSED' if self.passed else 'FAILED'} | Elapsed: {self.elapsed_ms:.2f} ms",
            f"Counts: {self.record_counts}",
            f"Reconciliation: {self.reconciliation_summary}",
            "-" * 94,
            f"{'ID':<6} {'Suite':<22} {'Dbt Equivalent':<26} {'Chk/Fail':<12} {'Status':<6} {'Name'}",
            "-" * 94,
        ]
        for chk in self.checks:
            ratio = f"{chk.checked_count}/{chk.failed_count}"
            lines.append(
                f"{chk.check_id:<6} {chk.suite:<22} {chk.dbt_equivalent:<26} {ratio:<12} {chk.status:<6} {chk.name}"
            )
            for v in chk.sample_violations[:2]:
                lines.append(f"       -> [{v.table_name}] {v.key_sample or ''}: {v.message}")
        lines.extend(
            [
                "-" * 94,
                f"Core Checks : {self.checks_passed}/{self.checks_total} PASSED | Failed={self.checks_failed}",
                f"QA-02 Gold BQ: {self.business_questions_passed}/{self.business_questions_total} PASSED | Legacy BI Views={self.legacy_views_verified}/4",
                "=" * 94,
            ]
        )
        return "\n".join(lines)


def _table_columns(con: duckdb.DuckDBPyConnection, table_name: str) -> set[str]:
    return {str(r[0]) for r in con.execute(f"DESCRIBE {table_name}").fetchall()}


def _run_check(
    con: duckdb.DuckDBPyConnection,
    check_id: str,
    name: str,
    suite: Literal["grain", "sk_kimball", "referential_integrity", "reconciliation"],
    dbt_equivalent: str,
    table_name: str,
    checked_count: int,
    fail_sql: str,
    sample_sql: str | None = None,
) -> GoldCheckResult:
    t0 = time.perf_counter()
    violations: list[GoldCheckViolation] = []
    try:
        row = con.execute(fail_sql).fetchone()
        failed_count = int(row[0] or 0) if row else 0
        if failed_count > 0 and sample_sql:
            for srow in con.execute(sample_sql).fetchall()[:5]:
                violations.append(
                    GoldCheckViolation(
                        check_id=check_id,
                        table_name=table_name,
                        key_sample=str(srow[0]) if len(srow) > 0 and srow[0] is not None else None,
                        message=str(srow[1]) if len(srow) > 1 and srow[1] is not None else f"{check_id} failed",
                    )
                )
        elif failed_count > 0:
            violations.append(
                GoldCheckViolation(
                    check_id=check_id,
                    table_name=table_name,
                    message=f"{name}: failed_count={failed_count}",
                )
            )
    except duckdb.Error as exc:
        failed_count = 1
        violations.append(
            GoldCheckViolation(
                check_id=check_id,
                table_name=table_name,
                message=f"SQL execution error: {exc}",
            )
        )

    return GoldCheckResult(
        check_id=check_id,
        name=name,
        suite=suite,
        dbt_equivalent=dbt_equivalent,
        status="PASS" if failed_count == 0 else "FAIL",
        checked_count=checked_count,
        failed_count=failed_count,
        duration_ms=round((time.perf_counter() - t0) * 1000, 3),
        sample_violations=violations,
    )


def _evaluate_suite1_grain(con: duckdb.DuckDBPyConnection, counts: dict[str, int]) -> list[GoldCheckResult]:
    specs: list[tuple[str, str, str, str, str]] = [
        (
            "G01",
            "dim_competition unique (competition_sk, competition_key)",
            "dim_competition",
            "unique(sk) + unique(key)",
            "SELECT (SELECT COUNT(*) FROM (SELECT competition_sk FROM dim_competition GROUP BY 1 HAVING COUNT(*) > 1))"
            " + (SELECT COUNT(*) FROM (SELECT competition_key FROM dim_competition GROUP BY 1 HAVING COUNT(*) > 1))",
        ),
        (
            "G02",
            "dim_date unique date_sk",
            "dim_date",
            "unique(date_sk)",
            "SELECT COUNT(*) FROM (SELECT date_sk FROM dim_date GROUP BY 1 HAVING COUNT(*) > 1)",
        ),
        (
            "G03",
            "dim_domain unique (domain_sk, domain_slug)",
            "dim_domain",
            "unique(sk) + unique(slug)",
            "SELECT (SELECT COUNT(*) FROM (SELECT domain_sk FROM dim_domain GROUP BY 1 HAVING COUNT(*) > 1))"
            " + (SELECT COUNT(*) FROM (SELECT domain_slug FROM dim_domain GROUP BY 1 HAVING COUNT(*) > 1))",
        ),
        (
            "G04",
            "dim_organizer unique (organizer_sk, organizer_slug)",
            "dim_organizer",
            "unique(sk) + unique(slug)",
            "SELECT (SELECT COUNT(*) FROM (SELECT organizer_sk FROM dim_organizer GROUP BY 1 HAVING COUNT(*) > 1))"
            " + (SELECT COUNT(*) FROM (SELECT organizer_slug FROM dim_organizer GROUP BY 1 HAVING COUNT(*) > 1))",
        ),
        (
            "G05",
            "fact_competitions unique competition_sk (1:1 grain)",
            "fact_competitions",
            "unique(competition_sk)",
            "SELECT COUNT(*) FROM (SELECT competition_sk FROM fact_competitions GROUP BY 1 HAVING COUNT(*) > 1)",
        ),
        (
            "G06",
            "fact_prize_tiers unique prize_tier_sk & (competition_sk, tier_rank)",
            "fact_prize_tiers",
            "unique_combination_of_columns",
            "SELECT (SELECT COUNT(*) FROM (SELECT prize_tier_sk FROM fact_prize_tiers GROUP BY 1 HAVING COUNT(*) > 1))"
            " + (SELECT COUNT(*) FROM (SELECT competition_sk, tier_rank FROM fact_prize_tiers GROUP BY 1, 2 HAVING COUNT(*) > 1))",
        ),
        (
            "G07",
            "fact_timeline_stages unique stage_sk & (competition_sk, stage_order)",
            "fact_timeline_stages",
            "unique_combination_of_columns",
            "SELECT (SELECT COUNT(*) FROM (SELECT stage_sk FROM fact_timeline_stages GROUP BY 1 HAVING COUNT(*) > 1))"
            " + (SELECT COUNT(*) FROM (SELECT competition_sk, stage_order FROM fact_timeline_stages GROUP BY 1, 2 HAVING COUNT(*) > 1))",
        ),
        (
            "G08",
            "bridge_competition_domain unique (competition_sk, domain_sk)",
            "bridge_competition_domain",
            "unique_combination_of_columns",
            "SELECT COUNT(*) FROM (SELECT competition_sk, domain_sk FROM bridge_competition_domain GROUP BY 1, 2 HAVING COUNT(*) > 1)",
        ),
        (
            "G09",
            "bridge_competition_organizer unique (competition_sk, organizer_sk, role_type)",
            "bridge_competition_organizer",
            "unique_combination_of_columns",
            "SELECT COUNT(*) FROM (SELECT competition_sk, organizer_sk, role_type FROM bridge_competition_organizer GROUP BY 1, 2, 3 HAVING COUNT(*) > 1)",
        ),
        (
            "G10",
            "mart_kpi_overview singleton grain (COUNT(*) == 1)",
            "mart_kpi_overview",
            "singleton_rowcount == 1",
            "SELECT CASE WHEN COUNT(*) = 1 THEN 0 ELSE 1 END FROM mart_kpi_overview",
        ),
        (
            "G11",
            "mart_domain_analytics unique (domain_sk, domain_slug)",
            "mart_domain_analytics",
            "unique(domain_sk, domain_slug)",
            "SELECT (SELECT COUNT(*) FROM (SELECT domain_sk FROM mart_domain_analytics GROUP BY 1 HAVING COUNT(*) > 1))"
            " + (SELECT COUNT(*) FROM (SELECT domain_slug FROM mart_domain_analytics GROUP BY 1 HAVING COUNT(*) > 1))",
        ),
        (
            "G12",
            "mart_seasonality_academic unique (year, month, academic_year, academic_term, date_known)",
            "mart_seasonality_academic",
            "unique_combination_of_columns",
            "SELECT COUNT(*) FROM (SELECT COALESCE(year, -1), COALESCE(month, -1), academic_year, academic_term, date_known FROM mart_seasonality_academic GROUP BY 1, 2, 3, 4, 5 HAVING COUNT(*) > 1)",
        ),
        (
            "G13",
            "mart_organizer_ecosystem unique (organizer_sk, role_type)",
            "mart_organizer_ecosystem",
            "unique_combination_of_columns",
            "SELECT COUNT(*) FROM (SELECT organizer_sk, role_type FROM mart_organizer_ecosystem GROUP BY 1, 2 HAVING COUNT(*) > 1)",
        ),
        (
            "G14",
            "mart_team_and_mode_matrix unique (mode_canonical, team_profile)",
            "mart_team_and_mode_matrix",
            "unique_combination_of_columns",
            "SELECT COUNT(*) FROM (SELECT mode_canonical, team_profile FROM mart_team_and_mode_matrix GROUP BY 1, 2 HAVING COUNT(*) > 1)",
        ),
        (
            "G15",
            "mart_competition_explorer unique (competition_sk, competition_key)",
            "mart_competition_explorer",
            "unique(sk) + unique(key)",
            "SELECT (SELECT COUNT(*) FROM (SELECT competition_sk FROM mart_competition_explorer GROUP BY 1 HAVING COUNT(*) > 1))"
            " + (SELECT COUNT(*) FROM (SELECT competition_key FROM mart_competition_explorer GROUP BY 1 HAVING COUNT(*) > 1))",
        ),
    ]
    return [
        _run_check(con, cid, cname, "grain", dbt_eq, tbl, counts.get(tbl, 0), sql)
        for cid, cname, tbl, dbt_eq, sql in specs
    ]


def _evaluate_suite2_sk_kimball(
    con: duckdb.DuckDBPyConnection,
    counts: dict[str, int],
    *,
    gold_filenames: list[str] | None = None,
) -> list[GoldCheckResult]:
    core_count = sum(counts.get(t, 0) for t in GOLD_ENTITIES[:9])
    results: list[GoldCheckResult] = []

    # K01: Zero NULL on all Surrogate Keys & Foreign Keys across 9 Core tables
    results.append(
        _run_check(
            con,
            "K01",
            "Not-Null Surrogate Keys & Foreign Keys (9 Core tables)",
            "sk_kimball",
            "not_null (all PK/FK)",
            "gold_core",
            core_count,
            """
            SELECT (
                (SELECT COUNT(*) FROM dim_competition WHERE competition_sk IS NULL OR competition_key IS NULL OR TRIM(competition_key) = '' OR name IS NULL OR canonical_url IS NULL)
                + (SELECT COUNT(*) FROM dim_date WHERE date_sk IS NULL OR academic_year IS NULL OR academic_term IS NULL)
                + (SELECT COUNT(*) FROM dim_domain WHERE domain_sk IS NULL OR domain_slug IS NULL OR domain_group IS NULL)
                + (SELECT COUNT(*) FROM dim_organizer WHERE organizer_sk IS NULL OR organizer_slug IS NULL OR organizer_name IS NULL)
                + (SELECT COUNT(*) FROM fact_competitions WHERE competition_sk IS NULL OR reg_start_date_sk IS NULL OR reg_deadline_date_sk IS NULL OR event_start_date_sk IS NULL OR event_end_date_sk IS NULL)
                + (SELECT COUNT(*) FROM fact_prize_tiers WHERE prize_tier_sk IS NULL OR competition_sk IS NULL OR tier_rank IS NULL)
                + (SELECT COUNT(*) FROM fact_timeline_stages WHERE stage_sk IS NULL OR competition_sk IS NULL OR stage_order IS NULL OR stage_start_date_sk IS NULL OR stage_end_date_sk IS NULL)
                + (SELECT COUNT(*) FROM bridge_competition_domain WHERE competition_sk IS NULL OR domain_sk IS NULL OR allocation_weight IS NULL)
                + (SELECT COUNT(*) FROM bridge_competition_organizer WHERE competition_sk IS NULL OR organizer_sk IS NULL OR role_type IS NULL OR allocation_weight IS NULL)
            )
            """,
        )
    )

    # K02: Surrogate Key domain validity
    results.append(
        _run_check(
            con,
            "K02",
            "Surrogate Key Domain Bounds (positive seq SKs & YYYYMMDD/-1)",
            "sk_kimball",
            "expression_is_true",
            "gold_core",
            core_count,
            """
            SELECT (
                (SELECT COUNT(*) FROM dim_competition WHERE competition_sk < 1)
                + (SELECT COUNT(*) FROM dim_organizer WHERE organizer_sk < 1)
                + (SELECT COUNT(*) FROM fact_prize_tiers WHERE prize_tier_sk < 1)
                + (SELECT COUNT(*) FROM fact_timeline_stages WHERE stage_sk < 1)
                + (SELECT COUNT(*) FROM dim_domain WHERE domain_sk NOT IN (-1, 1, 2, 3, 4, 5))
                + (SELECT COUNT(*) FROM dim_date WHERE date_sk != -1 AND (date_sk < 19000101 OR date_sk > 21001231))
            )
            """,
        )
    )

    # K03: Kimball Unknown Member (-1) existence in dim_date & dim_domain
    results.append(
        _run_check(
            con,
            "K03",
            "Kimball Unknown Member (-1) Present in dim_date & dim_domain",
            "sk_kimball",
            "accepted_values(-1)",
            "dim_date/dim_domain",
            2,
            """
            SELECT (
                (SELECT CASE WHEN COUNT(*) = 1 THEN 0 ELSE 1 END FROM dim_date WHERE date_sk = -1 AND date_known = FALSE)
                + (SELECT CASE WHEN COUNT(*) = 1 THEN 0 ELSE 1 END FROM dim_domain WHERE domain_sk = -1 AND domain_slug = 'unclassified')
            )
            """,
        )
    )

    # K04: accepted_values across enum columns
    modes_sql = ", ".join(f"'{v}'" for v in ACCEPTED_MODES)
    teams_sql = ", ".join(f"'{v}'" for v in ACCEPTED_TEAM_PROFILES)
    status_sql = ", ".join(f"'{v}'" for v in ACCEPTED_REG_STATUSES)
    roles_sql = ", ".join(f"'{v}'" for v in ACCEPTED_ROLE_TYPES)
    tiers_sql = ", ".join(f"'{v}'" for v in ACCEPTED_ORG_TIERS)
    terms_sql = ", ".join(f"'{v}'" for v in ACCEPTED_ACADEMIC_TERMS)
    results.append(
        _run_check(
            con,
            "K04",
            "Accepted Enum Values (mode, team_profile, status, role, tier, term)",
            "sk_kimball",
            "accepted_values",
            "gold_core",
            counts.get("dim_competition", 0) + counts.get("dim_organizer", 0) + counts.get("dim_date", 0),
            f"""
            SELECT (
                (SELECT COUNT(*) FROM dim_competition WHERE mode_canonical NOT IN ({modes_sql}) OR team_profile NOT IN ({teams_sql}) OR COALESCE(registration_status, 'unknown') NOT IN ({status_sql}))
                + (SELECT COUNT(*) FROM bridge_competition_organizer WHERE role_type NOT IN ({roles_sql}))
                + (SELECT COUNT(*) FROM dim_organizer WHERE organizer_tier NOT IN ({tiers_sql}))
                + (SELECT COUNT(*) FROM dim_date WHERE academic_term NOT IN ({terms_sql}))
            )
            """,
        )
    )

    # K05: Non-negative additive/semi-additive measures
    results.append(
        _run_check(
            con,
            "K05",
            "Non-Negative Quantitative Measures & Valid Duration Days",
            "sk_kimball",
            "expression_is_true (>= 0)",
            "fact_*",
            counts.get("fact_competitions", 0) + counts.get("fact_prize_tiers", 0),
            """
            SELECT (
                (SELECT COUNT(*) FROM fact_competitions WHERE total_prize_vnd < 0 OR prize_tier_count < 0 OR stage_count < 0 OR organizer_count < 0 OR sponsor_count < 0 OR domain_count < 0 OR (duration_days IS NOT NULL AND duration_days < 1))
                + (SELECT COUNT(*) FROM fact_prize_tiers WHERE estimated_value_vnd < 0 OR tier_rank < 1)
                + (SELECT COUNT(*) FROM fact_timeline_stages WHERE stage_order < 1)
            )
            """,
        )
    )

    # K06: Kimball A1 compliance (team_size_* absent from fact_competitions, present in dim_competition & explorer)
    t0 = time.perf_counter()
    fact_cols = _table_columns(con, "fact_competitions")
    dim_cols = _table_columns(con, "dim_competition")
    exp_cols = _table_columns(con, "mart_competition_explorer")
    a1_violations: list[GoldCheckViolation] = []
    for bad_col in ("team_size_min", "team_size_max"):
        if bad_col in fact_cols:
            a1_violations.append(GoldCheckViolation(check_id="K06", table_name="fact_competitions", message=f"A1 violation: {bad_col} present in fact_competitions"))
        if bad_col not in dim_cols:
            a1_violations.append(GoldCheckViolation(check_id="K06", table_name="dim_competition", message=f"A1 violation: {bad_col} missing from dim_competition"))
        if bad_col not in exp_cols:
            a1_violations.append(GoldCheckViolation(check_id="K06", table_name="mart_competition_explorer", message=f"A1 violation: {bad_col} missing from mart_competition_explorer"))
    results.append(
        GoldCheckResult(
            check_id="K06",
            name="Kimball A1 Compliance (No team_size_* duplication on fact_competitions)",
            suite="sk_kimball",
            dbt_equivalent="schema_contract (A1)",
            status="PASS" if not a1_violations else "FAIL",
            checked_count=3,
            failed_count=len(a1_violations),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            sample_violations=a1_violations,
        )
    )

    # K07: Kimball A2 1NF compliance on dim_competition
    t0 = time.perf_counter()
    a2_forbidden = ("raw_categories", "organizers", "partners_and_sponsors", "challenge_overview")
    a2_violations = [
        GoldCheckViolation(check_id="K07", table_name="dim_competition", message=f"A2 1NF violation: {col} present in dim_competition")
        for col in a2_forbidden
        if col in dim_cols
    ]
    results.append(
        GoldCheckResult(
            check_id="K07",
            name="Kimball A2 1NF Compliance (Slim dim_competition without arrays/overview)",
            suite="sk_kimball",
            dbt_equivalent="schema_contract (A2)",
            status="PASS" if not a2_violations else "FAIL",
            checked_count=len(a2_forbidden),
            failed_count=len(a2_violations),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            sample_violations=a2_violations,
        )
    )

    # K08: Two-Tier Gold A4 entity parity (strictly 15 Gold files, 0 legacy gold_*.parquet)
    t0 = time.perf_counter()
    expected_files = {f"{e}.parquet" for e in GOLD_ENTITIES}
    a4_violations: list[GoldCheckViolation] = []
    if gold_filenames is not None:
        actual_set = set(gold_filenames)
        missing_f = sorted(expected_files - actual_set)
        stale_f = sorted(f for f in actual_set if f.startswith("gold_") or f not in expected_files)
        for mf in missing_f:
            a4_violations.append(GoldCheckViolation(check_id="K08", table_name="gold_parquet", key_sample=mf, message=f"Missing required Gold entity: {mf}"))
        for sf in stale_f:
            a4_violations.append(GoldCheckViolation(check_id="K08", table_name="gold_parquet", key_sample=sf, message=f"A4 violation: stale/unexpected Gold file {sf}"))
    results.append(
        GoldCheckResult(
            check_id="K08",
            name="Two-Tier Gold A4 File Parity (15 Gold Parquets, 0 stale gold_*.parquet)",
            suite="sk_kimball",
            dbt_equivalent="artifact_parity (A4)",
            status="PASS" if not a4_violations else "FAIL",
            checked_count=len(expected_files),
            failed_count=len(a4_violations),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            sample_violations=a4_violations,
        )
    )

    # K09: bridge_competition_domain allocation_weight bounds & completeness
    results.append(
        _run_check(
            con,
            "K09",
            "Domain Bridge Weighting Factor Bounds (0 < w <= 1.0 & SUM=1.0)",
            "sk_kimball",
            "expression_is_true (SUM=1)",
            "bridge_competition_domain",
            counts.get("fact_competitions", 0),
            """
            SELECT (
                (SELECT COUNT(*) FROM bridge_competition_domain WHERE allocation_weight <= 0.0 OR allocation_weight > 1.0)
                + (SELECT COUNT(*) FROM (
                    SELECT competition_sk FROM bridge_competition_domain
                    GROUP BY competition_sk HAVING ABS(SUM(allocation_weight) - 1.0) > 1e-6
                ))
                + (SELECT COUNT(*) FROM fact_competitions f
                    WHERE NOT EXISTS (SELECT 1 FROM bridge_competition_domain b WHERE b.competition_sk = f.competition_sk))
            )
            """,
        )
    )

    # K10: bridge_competition_organizer allocation_weight bounds
    results.append(
        _run_check(
            con,
            "K10",
            "Organizer Bridge Weighting Factor Bounds (0 < w <= 1.0 & SUM=1.0)",
            "sk_kimball",
            "expression_is_true (SUM=1)",
            "bridge_competition_organizer",
            counts.get("bridge_competition_organizer", 0),
            """
            SELECT (
                (SELECT COUNT(*) FROM bridge_competition_organizer WHERE allocation_weight <= 0.0 OR allocation_weight > 1.0)
                + (SELECT COUNT(*) FROM (
                    SELECT competition_sk FROM bridge_competition_organizer
                    GROUP BY competition_sk HAVING ABS(SUM(allocation_weight) - 1.0) > 1e-6
                ))
            )
            """,
        )
    )

    return results


def _evaluate_suite3_referential_integrity(con: duckdb.DuckDBPyConnection, counts: dict[str, int]) -> list[GoldCheckResult]:
    """Verify 0 orphan rows across all 13 Foreign Key edges in the Gold Star Schema."""
    edges: list[tuple[str, str, str, int, str, str]] = [
        (
            "R01",
            "RI: fact_competitions.competition_sk <-> dim_competition.competition_sk (1:1)",
            "fact_competitions",
            counts.get("fact_competitions", 0),
            "SELECT ((SELECT COUNT(*) FROM fact_competitions f LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL)"
            " + (SELECT COUNT(*) FROM dim_competition d LEFT JOIN fact_competitions f USING (competition_sk) WHERE f.competition_sk IS NULL))",
            "SELECT CAST(f.competition_sk AS VARCHAR), 'Orphan competition_sk in fact_competitions' FROM fact_competitions f LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
        ),
        (
            "R02",
            "RI: fact_competitions.reg_start_date_sk -> dim_date.date_sk",
            "fact_competitions",
            counts.get("fact_competitions", 0),
            "SELECT COUNT(*) FROM fact_competitions f LEFT JOIN dim_date d ON f.reg_start_date_sk = d.date_sk WHERE d.date_sk IS NULL",
            "SELECT CAST(f.competition_sk AS VARCHAR), 'Orphan reg_start_date_sk=' || CAST(f.reg_start_date_sk AS VARCHAR) FROM fact_competitions f LEFT JOIN dim_date d ON f.reg_start_date_sk = d.date_sk WHERE d.date_sk IS NULL",
        ),
        (
            "R03",
            "RI: fact_competitions.reg_deadline_date_sk -> dim_date.date_sk",
            "fact_competitions",
            counts.get("fact_competitions", 0),
            "SELECT COUNT(*) FROM fact_competitions f LEFT JOIN dim_date d ON f.reg_deadline_date_sk = d.date_sk WHERE d.date_sk IS NULL",
            "SELECT CAST(f.competition_sk AS VARCHAR), 'Orphan reg_deadline_date_sk=' || CAST(f.reg_deadline_date_sk AS VARCHAR) FROM fact_competitions f LEFT JOIN dim_date d ON f.reg_deadline_date_sk = d.date_sk WHERE d.date_sk IS NULL",
        ),
        (
            "R04",
            "RI: fact_competitions.event_start_date_sk -> dim_date.date_sk",
            "fact_competitions",
            counts.get("fact_competitions", 0),
            "SELECT COUNT(*) FROM fact_competitions f LEFT JOIN dim_date d ON f.event_start_date_sk = d.date_sk WHERE d.date_sk IS NULL",
            "SELECT CAST(f.competition_sk AS VARCHAR), 'Orphan event_start_date_sk=' || CAST(f.event_start_date_sk AS VARCHAR) FROM fact_competitions f LEFT JOIN dim_date d ON f.event_start_date_sk = d.date_sk WHERE d.date_sk IS NULL",
        ),
        (
            "R05",
            "RI: fact_competitions.event_end_date_sk -> dim_date.date_sk",
            "fact_competitions",
            counts.get("fact_competitions", 0),
            "SELECT COUNT(*) FROM fact_competitions f LEFT JOIN dim_date d ON f.event_end_date_sk = d.date_sk WHERE d.date_sk IS NULL",
            "SELECT CAST(f.competition_sk AS VARCHAR), 'Orphan event_end_date_sk=' || CAST(f.event_end_date_sk AS VARCHAR) FROM fact_competitions f LEFT JOIN dim_date d ON f.event_end_date_sk = d.date_sk WHERE d.date_sk IS NULL",
        ),
        (
            "R06",
            "RI: fact_prize_tiers.competition_sk -> dim_competition.competition_sk",
            "fact_prize_tiers",
            counts.get("fact_prize_tiers", 0),
            "SELECT COUNT(*) FROM fact_prize_tiers p LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
            "SELECT CAST(p.prize_tier_sk AS VARCHAR), 'Orphan competition_sk=' || CAST(p.competition_sk AS VARCHAR) FROM fact_prize_tiers p LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
        ),
        (
            "R07",
            "RI: fact_timeline_stages.competition_sk -> dim_competition.competition_sk",
            "fact_timeline_stages",
            counts.get("fact_timeline_stages", 0),
            "SELECT COUNT(*) FROM fact_timeline_stages s LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
            "SELECT CAST(s.stage_sk AS VARCHAR), 'Orphan competition_sk=' || CAST(s.competition_sk AS VARCHAR) FROM fact_timeline_stages s LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
        ),
        (
            "R08",
            "RI: fact_timeline_stages.stage_start_date_sk -> dim_date.date_sk",
            "fact_timeline_stages",
            counts.get("fact_timeline_stages", 0),
            "SELECT COUNT(*) FROM fact_timeline_stages s LEFT JOIN dim_date d ON s.stage_start_date_sk = d.date_sk WHERE d.date_sk IS NULL",
            "SELECT CAST(s.stage_sk AS VARCHAR), 'Orphan stage_start_date_sk=' || CAST(s.stage_start_date_sk AS VARCHAR) FROM fact_timeline_stages s LEFT JOIN dim_date d ON s.stage_start_date_sk = d.date_sk WHERE d.date_sk IS NULL",
        ),
        (
            "R09",
            "RI: fact_timeline_stages.stage_end_date_sk -> dim_date.date_sk",
            "fact_timeline_stages",
            counts.get("fact_timeline_stages", 0),
            "SELECT COUNT(*) FROM fact_timeline_stages s LEFT JOIN dim_date d ON s.stage_end_date_sk = d.date_sk WHERE d.date_sk IS NULL",
            "SELECT CAST(s.stage_sk AS VARCHAR), 'Orphan stage_end_date_sk=' || CAST(s.stage_end_date_sk AS VARCHAR) FROM fact_timeline_stages s LEFT JOIN dim_date d ON s.stage_end_date_sk = d.date_sk WHERE d.date_sk IS NULL",
        ),
        (
            "R10",
            "RI: bridge_competition_domain.competition_sk -> dim_competition.competition_sk",
            "bridge_competition_domain",
            counts.get("bridge_competition_domain", 0),
            "SELECT COUNT(*) FROM bridge_competition_domain b LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
            "SELECT CAST(b.competition_sk AS VARCHAR), 'Orphan competition_sk in bridge_competition_domain' FROM bridge_competition_domain b LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
        ),
        (
            "R11",
            "RI: bridge_competition_domain.domain_sk -> dim_domain.domain_sk",
            "bridge_competition_domain",
            counts.get("bridge_competition_domain", 0),
            "SELECT COUNT(*) FROM bridge_competition_domain b LEFT JOIN dim_domain dm USING (domain_sk) WHERE dm.domain_sk IS NULL",
            "SELECT CAST(b.domain_sk AS VARCHAR), 'Orphan domain_sk in bridge_competition_domain' FROM bridge_competition_domain b LEFT JOIN dim_domain dm USING (domain_sk) WHERE dm.domain_sk IS NULL",
        ),
        (
            "R12",
            "RI: bridge_competition_organizer.competition_sk -> dim_competition.competition_sk",
            "bridge_competition_organizer",
            counts.get("bridge_competition_organizer", 0),
            "SELECT COUNT(*) FROM bridge_competition_organizer b LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
            "SELECT CAST(b.competition_sk AS VARCHAR), 'Orphan competition_sk in bridge_competition_organizer' FROM bridge_competition_organizer b LEFT JOIN dim_competition d USING (competition_sk) WHERE d.competition_sk IS NULL",
        ),
        (
            "R13",
            "RI: bridge_competition_organizer.organizer_sk -> dim_organizer.organizer_sk",
            "bridge_competition_organizer",
            counts.get("bridge_competition_organizer", 0),
            "SELECT COUNT(*) FROM bridge_competition_organizer b LEFT JOIN dim_organizer o USING (organizer_sk) WHERE o.organizer_sk IS NULL",
            "SELECT CAST(b.organizer_sk AS VARCHAR), 'Orphan organizer_sk in bridge_competition_organizer' FROM bridge_competition_organizer b LEFT JOIN dim_organizer o USING (organizer_sk) WHERE o.organizer_sk IS NULL",
        ),
    ]
    return [
        _run_check(con, cid, cname, "referential_integrity", "relationships (0 orphans)", tbl, cnt, fail_sql, sample_sql)
        for cid, cname, tbl, cnt, fail_sql, sample_sql in edges
    ]


def _evaluate_suite4_reconciliation(
    con: duckdb.DuckDBPyConnection,
    counts: dict[str, int],
) -> tuple[list[GoldCheckResult], dict[str, Any]]:
    results: list[GoldCheckResult] = []
    n_silver = counts.get("silver_competitions", 0)

    # X01: Competitions row parity across Silver -> Core -> Marts
    results.append(
        _run_check(
            con,
            "X01",
            "Competition Row Count Parity (Silver == Dim == Fact == Explorer == KPI)",
            "reconciliation",
            "dbt_utils.equal_rowcount",
            "silver/gold_competitions",
            n_silver,
            """
            SELECT (
                (CASE WHEN (SELECT COUNT(*) FROM silver_competitions) != (SELECT COUNT(*) FROM dim_competition) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COUNT(*) FROM silver_competitions) != (SELECT COUNT(*) FROM fact_competitions) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COUNT(*) FROM silver_competitions) != (SELECT COUNT(*) FROM mart_competition_explorer) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COUNT(*) FROM silver_competitions) != (SELECT COALESCE(total_competitions, -1) FROM mart_kpi_overview LIMIT 1) THEN 1 ELSE 0 END)
            )
            """,
        )
    )

    # X02: Prizes row parity
    results.append(
        _run_check(
            con,
            "X02",
            "Prize Tier Row Parity (silver.prizes == fact_prize_tiers == SUM(prize_tier_count))",
            "reconciliation",
            "dbt_utils.equal_rowcount",
            "fact_prize_tiers",
            counts.get("silver_prizes", 0),
            """
            SELECT (
                (CASE WHEN (SELECT COUNT(*) FROM silver_prizes) != (SELECT COUNT(*) FROM fact_prize_tiers) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COUNT(*) FROM fact_prize_tiers) != (SELECT COALESCE(SUM(prize_tier_count), 0) FROM fact_competitions) THEN 1 ELSE 0 END)
            )
            """,
        )
    )

    # X03: Timeline stages row parity
    results.append(
        _run_check(
            con,
            "X03",
            "Timeline Stage Row Parity (silver.timeline_stages == fact_timeline_stages == SUM(stage_count))",
            "reconciliation",
            "dbt_utils.equal_rowcount",
            "fact_timeline_stages",
            counts.get("silver_timeline_stages", 0),
            """
            SELECT (
                (CASE WHEN (SELECT COUNT(*) FROM silver_timeline_stages) != (SELECT COUNT(*) FROM fact_timeline_stages) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COUNT(*) FROM fact_timeline_stages) != (SELECT COALESCE(SUM(stage_count), 0) FROM fact_competitions) THEN 1 ELSE 0 END)
            )
            """,
        )
    )

    # X04: Symmetric competition_key set equality
    results.append(
        _run_check(
            con,
            "X04",
            "Symmetric competition_key Set Equality (Silver EXCEPT Gold == 0)",
            "reconciliation",
            "set_equality (EXCEPT)",
            "dim_competition",
            n_silver,
            """
            SELECT COUNT(*) FROM (
                (SELECT competition_key FROM silver_competitions EXCEPT SELECT competition_key FROM dim_competition)
                UNION ALL
                (SELECT competition_key FROM dim_competition EXCEPT SELECT competition_key FROM silver_competitions)
            )
            """,
            """
            SELECT competition_key, 'Key mismatch between Silver and Gold' FROM (
                (SELECT competition_key FROM silver_competitions EXCEPT SELECT competition_key FROM dim_competition)
                UNION ALL
                (SELECT competition_key FROM dim_competition EXCEPT SELECT competition_key FROM silver_competitions)
            )
            """,
        )
    )

    # X05: Per-competition total_prize_vnd reconciliation
    results.append(
        _run_check(
            con,
            "X05",
            "Per-Competition total_prize_vnd Match (Silver vs fact_competitions)",
            "reconciliation",
            "row_level_sum_match",
            "fact_competitions",
            n_silver,
            """
            SELECT COUNT(*) FROM silver_competitions s
            JOIN dim_competition d USING (competition_key)
            JOIN fact_competitions f USING (competition_sk)
            WHERE s.total_prize_vnd != f.total_prize_vnd
            """,
            """
            SELECT s.competition_key, 'Silver=' || CAST(s.total_prize_vnd AS VARCHAR) || ' vs Gold=' || CAST(f.total_prize_vnd AS VARCHAR)
            FROM silver_competitions s
            JOIN dim_competition d USING (competition_key)
            JOIN fact_competitions f USING (competition_sk)
            WHERE s.total_prize_vnd != f.total_prize_vnd
            """,
        )
    )

    # X06: Global prize pool conservation (0 VND drift)
    results.append(
        _run_check(
            con,
            "X06",
            "Global Prize Pool Conservation (Silver == Fact == KPI == Explorer)",
            "reconciliation",
            "metric_conservation (0 VND)",
            "mart_kpi_overview",
            n_silver,
            """
            SELECT (
                (CASE WHEN (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM silver_competitions) != (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions) != (SELECT COALESCE(total_prize_pool_vnd, 0) FROM mart_kpi_overview LIMIT 1) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions) != (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM mart_competition_explorer) THEN 1 ELSE 0 END)
            )
            """,
        )
    )

    # X07: Domain weighted bridge conservation (<= 1.0 VND per SPEC-0003 EC-G1)
    results.append(
        _run_check(
            con,
            "X07",
            "Domain Weighted Bridge Prize Conservation (<= 1.0 VND, EC-G1)",
            "reconciliation",
            "bridge_conservation",
            "mart_domain_analytics",
            counts.get("mart_domain_analytics", 0),
            """
            SELECT CASE WHEN ABS(
                (SELECT COALESCE(total_prize_pool_vnd, 0) FROM mart_kpi_overview LIMIT 1)
                - (SELECT COALESCE(SUM(allocated_prize_vnd), 0) FROM mart_domain_analytics)
            ) <= 1.0 THEN 0 ELSE 1 END
            """,
        )
    )

    # X08: Seasonality & Mode-Team Matrix additivity
    results.append(
        _run_check(
            con,
            "X08",
            "Seasonality & Mode-Team Matrix Count and Prize Additivity",
            "reconciliation",
            "mart_additivity",
            "mart_seasonality_academic",
            counts.get("mart_seasonality_academic", 0) + counts.get("mart_team_and_mode_matrix", 0),
            """
            SELECT (
                (CASE WHEN (SELECT COALESCE(SUM(competition_count), 0) FROM mart_seasonality_academic) != (SELECT COUNT(*) FROM fact_competitions) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM mart_seasonality_academic) != (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COALESCE(SUM(competition_count), 0) FROM mart_team_and_mode_matrix) != (SELECT COUNT(*) FROM fact_competitions) THEN 1 ELSE 0 END)
                + (CASE WHEN (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM mart_team_and_mode_matrix) != (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions) THEN 1 ELSE 0 END)
            )
            """,
        )
    )

    # X09: Organizer weighted bridge conservation (<= 1.0 VND across contests with organizers)
    results.append(
        _run_check(
            con,
            "X09",
            "Organizer Bridge Prize Conservation (<= 1.0 VND float rounding)",
            "reconciliation",
            "bridge_conservation",
            "mart_organizer_ecosystem",
            counts.get("mart_organizer_ecosystem", 0),
            """
            SELECT CASE WHEN ABS(
                (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions WHERE organizer_count + sponsor_count > 0)
                - (SELECT COALESCE(SUM(allocated_prize_vnd), 0) FROM mart_organizer_ecosystem)
            ) <= 1.0 THEN 0 ELSE 1 END
            """,
        )
    )

    # X10: Prize tier estimated_value_vnd sum parity
    results.append(
        _run_check(
            con,
            "X10",
            "Prize Tier Sum Parity (silver.prizes vs fact_prize_tiers)",
            "reconciliation",
            "sum_reconciliation",
            "fact_prize_tiers",
            counts.get("silver_prizes", 0),
            """
            SELECT CASE WHEN
                (SELECT COALESCE(SUM(estimated_value_vnd), 0) FROM silver_prizes)
                = (SELECT COALESCE(SUM(estimated_value_vnd), 0) FROM fact_prize_tiers)
            THEN 0 ELSE 1 END
            """,
        )
    )

    # X11: Per-competition child counts (prize_tier_count, stage_count, domain_count, organizer_count, sponsor_count)
    results.append(
        _run_check(
            con,
            "X11",
            "Fact Child-Count Reconciliation (prizes, stages, domains, orgs, sponsors)",
            "reconciliation",
            "child_count_parity",
            "fact_competitions",
            n_silver,
            """
            WITH p_cnt AS (SELECT competition_sk, COUNT(*) AS cnt FROM fact_prize_tiers GROUP BY 1),
                 s_cnt AS (SELECT competition_sk, COUNT(*) AS cnt FROM fact_timeline_stages GROUP BY 1),
                 d_cnt AS (SELECT competition_sk, COUNT(*) AS cnt FROM bridge_competition_domain GROUP BY 1),
                 o_cnt AS (
                     SELECT competition_sk,
                            COUNT(*) FILTER (WHERE role_type = 'organizer') AS org_cnt,
                            COUNT(*) FILTER (WHERE role_type = 'partner_sponsor') AS sp_cnt
                     FROM bridge_competition_organizer GROUP BY 1
                 )
            SELECT COUNT(*) FROM fact_competitions f
            LEFT JOIN p_cnt p USING (competition_sk)
            LEFT JOIN s_cnt s USING (competition_sk)
            LEFT JOIN d_cnt d USING (competition_sk)
            LEFT JOIN o_cnt o USING (competition_sk)
            WHERE f.prize_tier_count != COALESCE(p.cnt, 0)
               OR f.stage_count != COALESCE(s.cnt, 0)
               OR f.domain_count != COALESCE(d.cnt, 0)
               OR f.organizer_count != COALESCE(o.org_cnt, 0)
               OR f.sponsor_count != COALESCE(o.sp_cnt, 0)
            """,
        )
    )

    # X12: FastAPI Gold Serving Service Parity (gold_queries.py)
    t0 = time.perf_counter()
    api_violations: list[GoldCheckViolation] = []
    invalidate_gold_mart_cache()
    try:
        overview = fetch_analytics_overview(con)
        seasonality = fetch_seasonality(con)
        items, total_explorer = fetch_competitions(con, page=1, page_size=100)
        kpi_row = con.execute("SELECT total_competitions, total_prize_pool_vnd FROM mart_kpi_overview").fetchone()
        expected_total = int(kpi_row[0]) if kpi_row else 0
        expected_prize = int(kpi_row[1]) if kpi_row else 0
        if overview.kpi.total_competitions != expected_total:
            api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", message=f"overview total_competitions={overview.kpi.total_competitions} != {expected_total}"))
        if overview.kpi.total_prize_pool_vnd != expected_prize:
            api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", message=f"overview total_prize_pool_vnd={overview.kpi.total_prize_pool_vnd} != {expected_prize}"))
        if total_explorer != expected_total:
            api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", message=f"fetch_competitions total={total_explorer} != {expected_total}"))
        if len(seasonality) != len(overview.seasonality):
            api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", message="fetch_seasonality count mismatch with overview"))
        if items:
            first_key = items[0].competition_key
            detail = fetch_competition_detail(con, first_key)
            checked_name = check_competition_name(con, first_key)
            meta_map = fetch_gold_metadata_map(con, [first_key])
            if detail is None or detail.competition_key != first_key:
                api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", key_sample=first_key, message="fetch_competition_detail returned None/mismatch"))
            if checked_name != items[0].name:
                api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", key_sample=first_key, message="check_competition_name mismatch"))
            if first_key not in meta_map or meta_map[first_key][1] != items[0].total_prize_vnd:
                api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", key_sample=first_key, message="fetch_gold_metadata_map mismatch"))
    except Exception as exc:  # noqa: BLE001
        api_violations.append(GoldCheckViolation(check_id="X12", table_name="gold_queries", message=f"Serving API error: {exc}"))
    finally:
        invalidate_gold_mart_cache()

    results.append(
        GoldCheckResult(
            check_id="X12",
            name="FastAPI gold_queries.py Serving Parity (Overview, Explorer, Detail, Metadata)",
            suite="reconciliation",
            dbt_equivalent="serving_contract_parity",
            status="PASS" if not api_violations else "FAIL",
            checked_count=6,
            failed_count=len(api_violations),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            sample_violations=api_violations,
        )
    )

    # Summary numbers for reporting
    reconcile_row = con.execute("""
        SELECT
            (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM silver_competitions) AS silver_prize_sum,
            (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions) AS gold_fact_prize_sum,
            (SELECT COALESCE(total_prize_pool_vnd, 0) FROM mart_kpi_overview LIMIT 1) AS kpi_prize_sum,
            (SELECT COALESCE(SUM(allocated_prize_vnd), 0) FROM mart_domain_analytics) AS domain_bridge_sum,
            (SELECT COALESCE(SUM(allocated_prize_vnd), 0) FROM mart_organizer_ecosystem) AS org_bridge_sum,
            (SELECT COALESCE(SUM(total_prize_vnd), 0) FROM fact_competitions WHERE organizer_count + sponsor_count > 0) AS org_fact_prize_sum
    """).fetchone()
    summary = {
        "silver_prize_sum_vnd": int(reconcile_row[0]),
        "gold_fact_prize_sum_vnd": int(reconcile_row[1]),
        "kpi_prize_sum_vnd": int(reconcile_row[2]),
        "domain_bridge_sum_vnd": float(reconcile_row[3]),
        "domain_bridge_drift_vnd": round(abs(float(reconcile_row[2]) - float(reconcile_row[3])), 4),
        "org_bridge_sum_vnd": float(reconcile_row[4]),
        "org_bridge_drift_vnd": round(abs(float(reconcile_row[5]) - float(reconcile_row[4])), 4),
    }
    return results, summary


def _evaluate_suite5_business_questions(
    con: duckdb.DuckDBPyConnection,
    rtm_path: Path = DEFAULT_RTM_PATH,
) -> tuple[list[BusinessQuestionExecResult], int]:
    raw_rtm = yaml.safe_load(rtm_path.read_text(encoding="utf-8"))
    stories = raw_rtm.get("user_stories") or []
    bq_results: list[BusinessQuestionExecResult] = []
    for st in stories:
        sql_stmt = st.get("gold_sql_template")
        if not sql_stmt:
            continue
        t0 = time.perf_counter()
        try:
            rows = con.execute(sql_stmt).fetchall()
            bq_results.append(
                BusinessQuestionExecResult(
                    us_id=str(st["us_id"]),
                    qa03_bq_id=str(st["qa03_bq_id"]),
                    persona_id=str(st["persona_id"]),
                    title=str(st["title"]),
                    status="PASS",
                    row_count=len(rows),
                    duration_ms=round((time.perf_counter() - t0) * 1000, 3),
                )
            )
        except duckdb.Error as exc:
            bq_results.append(
                BusinessQuestionExecResult(
                    us_id=str(st["us_id"]),
                    qa03_bq_id=str(st["qa03_bq_id"]),
                    persona_id=str(st["persona_id"]),
                    title=str(st["title"]),
                    status="FAIL",
                    row_count=0,
                    duration_ms=round((time.perf_counter() - t0) * 1000, 3),
                    error=str(exc),
                )
            )

    legacy_views = (
        "CREATE OR REPLACE VIEW gold_category_summary AS SELECT domain_group AS category, competition_count AS count, allocated_prize_vnd AS total_prize_vnd FROM mart_domain_analytics",
        "CREATE OR REPLACE VIEW gold_mode_distribution AS SELECT mode_canonical AS mode, SUM(competition_count) AS count FROM mart_team_and_mode_matrix GROUP BY mode_canonical",
        "CREATE OR REPLACE VIEW gold_seasonality AS SELECT CONCAT(year, '-', LPAD(CAST(month AS VARCHAR), 2, '0')) AS month_key, academic_term, SUM(competition_count) AS count FROM mart_seasonality_academic WHERE date_known = TRUE GROUP BY year, month, academic_term",
        "CREATE OR REPLACE VIEW gold_top_prizes AS SELECT competition_key, name, total_prize_vnd, mode_canonical AS mode FROM mart_competition_explorer ORDER BY total_prize_vnd DESC",
    )
    legacy_ok = 0
    for stmt in legacy_views:
        con.execute(stmt)
    for vname in ("gold_category_summary", "gold_mode_distribution", "gold_seasonality", "gold_top_prizes"):
        try:
            con.execute(f"SELECT COUNT(*) FROM {vname}").fetchone()
            legacy_ok += 1
        except duckdb.Error:
            pass
    return bq_results, legacy_ok


def validate_loaded_connection(
    con: duckdb.DuckDBPyConnection,
    *,
    source_label: str,
    mode: str,
    gold_filenames: list[str] | None = None,
    rtm_path: Path = DEFAULT_RTM_PATH,
) -> GoldValidationReport:
    """Run all 5 TASK-DQ-05 verification suites on a populated DuckDB connection."""
    t0 = time.perf_counter()
    counts: dict[str, int] = {}
    for s in SILVER_ENTITIES:
        tname = f"silver_{s}"
        counts[tname] = int(con.execute(f"SELECT COUNT(*) FROM {tname}").fetchone()[0])
    for g in GOLD_ENTITIES:
        counts[g] = int(con.execute(f"SELECT COUNT(*) FROM {g}").fetchone()[0])

    s1 = _evaluate_suite1_grain(con, counts)
    s2 = _evaluate_suite2_sk_kimball(con, counts, gold_filenames=gold_filenames)
    s3 = _evaluate_suite3_referential_integrity(con, counts)
    s4, reconcile_summary = _evaluate_suite4_reconciliation(con, counts)
    all_checks = [*s1, *s2, *s3, *s4]

    bq_results, legacy_ok = _evaluate_suite5_business_questions(con, rtm_path=rtm_path)

    suite_breakdown: dict[str, dict[str, int]] = {}
    for suite_name in ("grain", "sk_kimball", "referential_integrity", "reconciliation"):
        sub = [c for c in all_checks if c.suite == suite_name]
        suite_breakdown[suite_name] = {
            "total": len(sub),
            "passed": sum(1 for c in sub if c.status == "PASS"),
            "failed": sum(1 for c in sub if c.status == "FAIL"),
        }

    checks_passed = sum(1 for c in all_checks if c.status == "PASS")
    checks_failed = len(all_checks) - checks_passed
    bq_passed = sum(1 for b in bq_results if b.status == "PASS")
    passed = checks_failed == 0 and bq_passed == len(bq_results) and legacy_ok == 4

    return GoldValidationReport(
        source_label=source_label,
        mode=mode,
        passed=passed,
        elapsed_ms=round((time.perf_counter() - t0) * 1000, 2),
        checks_total=len(all_checks),
        checks_passed=checks_passed,
        checks_failed=checks_failed,
        business_questions_total=len(bq_results),
        business_questions_passed=bq_passed,
        legacy_views_verified=legacy_ok,
        record_counts=counts,
        reconciliation_summary=reconcile_summary,
        suite_breakdown=suite_breakdown,
        checks=all_checks,
        business_questions=bq_results,
    )


def audit_local_parquet_dirs(
    silver_dir: Path,
    gold_dir: Path,
    *,
    source_label: str | None = None,
    mode: str = "local_parquet",
    rtm_path: Path = DEFAULT_RTM_PATH,
) -> GoldValidationReport:
    """Audit Silver and Gold Parquet directories completely offline via DuckDB :memory:."""
    if not silver_dir.exists() or not gold_dir.exists():
        raise FileNotFoundError(f"Silver ({silver_dir}) or Gold ({gold_dir}) directory does not exist.")

    gold_filenames = sorted(p.name for p in gold_dir.glob("*.parquet"))
    con = duckdb.connect(":memory:")
    try:
        for s in SILVER_ENTITIES:
            s_path = str((silver_dir / f"{s}.parquet").resolve()).replace("'", "''")
            con.execute(f"CREATE TABLE silver_{s} AS SELECT * FROM read_parquet('{s_path}')")
        for g in GOLD_ENTITIES:
            g_file = gold_dir / f"{g}.parquet"
            if g_file.exists():
                g_path = str(g_file.resolve()).replace("'", "''")
                con.execute(f"CREATE TABLE {g} AS SELECT * FROM read_parquet('{g_path}')")
        return validate_loaded_connection(
            con,
            source_label=source_label or f"{silver_dir} -> {gold_dir}",
            mode=mode,
            gold_filenames=gold_filenames,
            rtm_path=rtm_path,
        )
    finally:
        con.close()


def audit_gold_on_r2(rtm_path: Path = DEFAULT_RTM_PATH) -> GoldValidationReport:
    """Execute read-only 5-Suite audit directly against live Cloudflare R2 Silver + Gold Parquets."""
    if not settings.bucket_name:
        raise RuntimeError("BUCKET_NAME is required in .env to run --audit-r2.")
    bucket = settings.bucket_name.strip().strip("/")
    s3 = settings.create_r2_client()
    paginator = s3.get_paginator("list_objects_v2")
    gold_filenames: list[str] = []
    for page in paginator.paginate(Bucket=bucket, Prefix="gold/"):
        for obj in page.get("Contents", []):
            key = str(obj["Key"])
            if key.endswith(".parquet"):
                gold_filenames.append(Path(key).name)

    con = duckdb.connect(":memory:")
    try:
        settings.configure_duckdb_r2(con)
        for s in SILVER_ENTITIES:
            con.execute(f"CREATE TABLE silver_{s} AS SELECT * FROM read_parquet('s3://{bucket}/silver/{s}.parquet')")
        for g in GOLD_ENTITIES:
            con.execute(f"CREATE TABLE {g} AS SELECT * FROM read_parquet('s3://{bucket}/gold/{g}.parquet')")
        return validate_loaded_connection(
            con,
            source_label=f"s3://{bucket}/silver+gold",
            mode="r2_read_only",
            gold_filenames=sorted(gold_filenames),
            rtm_path=rtm_path,
        )
    finally:
        con.close()


def audit_e2e_fixture(
    fixture_path: Path,
    *,
    rtm_path: Path = DEFAULT_RTM_PATH,
    enforce_contract: bool = True,
) -> GoldValidationReport:
    """Build Silver + Gold Parquets from a JSON fixture (after Entity Resolution) into temp dir and validate."""
    if not fixture_path.exists():
        raise FileNotFoundError(f"Fixture file not found: {fixture_path}")

    with tempfile.TemporaryDirectory(prefix="dq05_e2e_") as tmp_str:
        tmp_dir = Path(tmp_str)
        ext_dir = tmp_dir / "extractions"
        ext_dir.mkdir(parents=True, exist_ok=True)
        # Copy fixture as a single-batch extractions_*.json or domain json
        target_json = ext_dir / fixture_path.name
        target_json.write_text(fixture_path.read_text(encoding="utf-8"), encoding="utf-8")

        competitions, src_label = load_silver_competitions_with_source(ext_dir)
        silver_dir = tmp_dir / "silver"
        gold_dir = tmp_dir / "gold"
        export_silver_parquet(competitions, output_dir=silver_dir, enforce_contract=enforce_contract)
        build_gold_star_schema(
            db_path=None,
            competitions=competitions,
            source_batch_file=src_label,
            gold_dir=gold_dir,
            sync_r2=False,
            enforce_contract=enforce_contract,
        )
        return audit_local_parquet_dirs(
            silver_dir,
            gold_dir,
            source_label=str(fixture_path),
            mode="e2e_post_er_fixture",
            rtm_path=rtm_path,
        )


def _generate_synthetic_competitions(count: int) -> list[Competition]:
    domains_pool = [
        ["Artificial Intelligence", "Data Science"],
        ["Software", "Web"],
        ["Cybersecurity", "IoT"],
        ["Web3", "Blockchain"],
        ["Startup", "Business"],
    ]
    modes = ["online", "offline", "hybrid"]
    statuses = ["open", "upcoming", "closed"]
    comps: list[Competition] = []
    for i in range(1, count + 1):
        season = 2025 if i % 4 == 0 else 2026
        comps.append(
            Competition(
                name=f"Vietnam Tech Challenge #{i} {season}",
                url=f"https://contest-{i}.edu.vn/{season}",
                summary=f"Cuộc thi học thuật công nghệ sinh viên số {i} năm {season}.",
                organizers=[f"Trường Đại học Công nghệ #{(i % 8) + 1}"],
                partners_and_sponsors=[f"Tập đoàn Công nghệ #{(i % 5) + 1}"],
                category=domains_pool[i % len(domains_pool)],
                target_audience="Sinh viên đại học chuyên ngành CNTT, AI và Kỹ thuật Dữ liệu",
                team_size_min=1,
                team_size_max=4 if i % 3 else 5,
                mode=modes[i % len(modes)],
                location="TP. Hồ Chí Minh" if i % 2 else "Online",
                participation_fee="Miễn phí",
                total_prize_pool="100 triệu VNĐ",
                total_prize_vnd=100_000_000,
                registration_start=f"{season}-09-01",
                registration_deadline=f"{season}-11-15",
                event_start=f"{season}-11-20",
                event_end=f"{season}-12-05",
                registration_status=statuses[i % len(statuses)],
                prizes=[
                    PrizeTier(tier="Giải Nhất", reward="60 triệu VNĐ", tier_rank=1, estimated_value_vnd=60_000_000),
                    PrizeTier(tier="Giải Nhì", reward="40 triệu VNĐ", tier_rank=2, estimated_value_vnd=40_000_000),
                ],
                timeline_stages=[
                    TimelineStage(stage_name="Vòng Sơ loại", start_date=f"{season}-11-20", end_date=f"{season}-11-25"),
                    TimelineStage(stage_name="Vòng Chung kết", start_date=f"{season}-12-01", end_date=f"{season}-12-05"),
                ],
                season_year=season,
            )
        )
    return comps


def run_scaling_benchmark(scales: tuple[int, ...] = (10, 24, 100, 500)) -> dict[str, Any]:
    """Measure build + 5-Suite Gold validation latency across 10 -> 500 competitions."""
    rows: list[dict[str, Any]] = []
    for n in scales:
        comps = _generate_synthetic_competitions(n)
        with tempfile.TemporaryDirectory(prefix=f"dq05_bench_{n}_") as tmp_str:
            tmp_dir = Path(tmp_str)
            silver_dir = tmp_dir / "silver"
            gold_dir = tmp_dir / "gold"
            t_build = time.perf_counter()
            export_silver_parquet(comps, output_dir=silver_dir, enforce_contract=False)
            build_gold_star_schema(
                db_path=None,
                competitions=comps,
                source_batch_file=f"synthetic_{n}",
                gold_dir=gold_dir,
                sync_r2=False,
                enforce_contract=False,
            )
            build_ms = round((time.perf_counter() - t_build) * 1000, 2)

            report = audit_local_parquet_dirs(
                silver_dir,
                gold_dir,
                source_label=f"synthetic_{n}",
                mode="benchmark",
            )
            rows.append(
                {
                    "competitions": n,
                    "prizes": report.record_counts["fact_prize_tiers"],
                    "stages": report.record_counts["fact_timeline_stages"],
                    "build_ms": build_ms,
                    "validate_ms": report.elapsed_ms,
                    "checks_passed": report.checks_passed,
                    "checks_total": report.checks_total,
                    "bq_passed": report.business_questions_passed,
                    "bq_total": report.business_questions_total,
                    "passed": report.passed,
                }
            )
    return {
        "task_id": "TASK-DQ-05",
        "benchmarked_at_utc": datetime.now(UTC).isoformat(),
        "results": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TASK-DQ-05 Gold Integrity, RI & Silver Reconciliation Validator")
    parser.add_argument("--audit-r2", action="store_true", help="Audit live Cloudflare R2 Silver + Gold Parquets (read-only)")
    parser.add_argument("--audit-local", nargs=2, metavar=("SILVER_DIR", "GOLD_DIR"), help="Audit local Silver & Gold Parquet dirs")
    parser.add_argument("--audit-e2e-fixture", type=Path, default=None, help="Build Silver+Gold from fixture & run 5 suites")
    parser.add_argument("--benchmark", action="store_true", help="Benchmark validation latency across 10..500 competitions")
    parser.add_argument("--rtm", type=Path, default=DEFAULT_RTM_PATH, help="Path to rtm-registry.yaml")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args(argv)

    if args.benchmark:
        bench = run_scaling_benchmark()
        print("=" * 94)
        print("TASK-DQ-05 GOLD VALIDATION SCALING BENCHMARK (10 -> 500 COMPETITIONS)")
        print("-" * 94)
        print(f"{'Scale':>6} | {'Prizes':>6} | {'Stages':>6} | {'Build(ms)':>10} | {'Validate(ms)':>12} | {'Core':>7} | {'QA-02 BQ':>8}")
        print("-" * 94)
        for r in bench["results"]:
            print(
                f"{r['competitions']:>6} | {r['prizes']:>6} | {r['stages']:>6} | {r['build_ms']:>10.2f} | "
                f"{r['validate_ms']:>12.2f} | {r['checks_passed']:>3}/{r['checks_total']:<3} | {r['bq_passed']:>3}/{r['bq_total']:<4}"
            )
        print("=" * 94)
        if args.out is not None:
            import json

            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(bench, indent=2), encoding="utf-8")
            print(f">> [DQ-05 BENCHMARK SAVED] -> {args.out}")
        return 0

    if args.audit_r2:
        report = audit_gold_on_r2(rtm_path=args.rtm)
    elif args.audit_local:
        report = audit_local_parquet_dirs(Path(args.audit_local[0]), Path(args.audit_local[1]), rtm_path=args.rtm)
    elif args.audit_e2e_fixture is not None:
        report = audit_e2e_fixture(args.audit_e2e_fixture, rtm_path=args.rtm)
    else:
        parser.error("Specify one of --audit-r2, --audit-local, --audit-e2e-fixture, or --benchmark")

    print(report.to_console_table())
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        print(f">> [DQ-05 REPORT SAVED] -> {args.out}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
