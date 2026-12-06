"""TASK-QA-08: Offline CI/CD Automated Data Validation Gate & Gold Fixture Seeder.

Executes a 100% offline, zero-secret 4-stage Medallion Data Quality Gate designed for
GitHub Actions (`ci-validation.yml`) and local pre-push verification:
  Stage 1 (Bronze - TASK-DQ-01): Provenance, UTF-8, ACDP_PAGE_BOUNDARY, SHA-256 integrity,
      2-pass idempotent re-crawl, IfNoneMatch="*" HTTP 412 immutability, and 1-byte tamper trap.
  Stage 2 (Silver - TASK-DQ-03): ODCS v3.2.0 contract sync (19 rules) + positive/negative
      Write-Audit-Publish (WAP) Circuit Breaker verification against DIR-022 fixtures.
  Stage 3 (Gold - TASK-DQ-05): E2E Kimball Star Schema build + 50/50 Core Grain/SK/RI/Reconciliation
      assertions + 19/19 RTM Gold SQL business questions + 4/4 legacy BI views.
  Stage 4 (Determinism - TASK-DQ-06): Two consecutive Gold builds over fixed input produce
      identical canonical SHA-256 digests across all 15 Parquet tables.

Also provides `--seed-ci-gold-dir <dir>` to materialize a deterministic 20-competition Gold
Star Schema covering all 5 canonical domains and solo/team/unspecified team-size profiles so
all FastAPI + PostgreSQL 18 integration tests run offline in CI without Cloudflare R2 secrets.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import pyarrow as pa
import pyarrow.parquet as pq
from botocore.exceptions import ClientError
from pydantic import BaseModel, Field

from acdp.v2 import bronze_crawl, bronze_validate, data_contracts, gold_validate
from acdp.v2.gold_star_schema import (
    GOLD_ENTITIES,
    build_gold_star_schema,
    export_silver_parquet,
    load_silver_competitions_with_source,
)
from acdp.v2.run_manifest import DEFAULT_DQ04_FIXTURE, compute_gold_canonical_snapshot
from acdp.v2.schemas import Competition, PrizeTier, TimelineStage, compute_competition_key

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_VALID_SILVER_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "dq03" / "valid_silver_batch.json"
DEFAULT_INVALID_SILVER_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "dq03" / "invalid_silver_batch.json"


class _FakeBody:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self) -> bytes:
        return self._data


class InMemoryR2Client:
    """In-memory Cloudflare R2 S3 stub implementing conditional writes, checksums, and listings."""

    def __init__(self) -> None:
        self.objects: dict[str, dict[str, Any]] = {}
        self.put_calls: list[dict[str, Any]] = []

    def seed_object(
        self,
        key: str,
        body: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: dict[str, str] | None = None,
    ) -> None:
        self.objects[key] = {
            "Body": body,
            "ContentType": content_type,
            "Metadata": dict(metadata or {}),
            "ETag": f'"{hashlib.md5(body).hexdigest()}"',
            "LastModified": datetime.now(UTC),
        }

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        ContentType: str = "application/octet-stream",
        Metadata: dict[str, str] | None = None,
        IfNoneMatch: str | None = None,
        ChecksumAlgorithm: str | None = None,
        ChecksumSHA256: str | None = None,
    ) -> dict[str, Any]:
        self.put_calls.append({"Bucket": Bucket, "Key": Key, "IfNoneMatch": IfNoneMatch})

        if IfNoneMatch == "*" and Key in self.objects:
            raise ClientError(
                {
                    "Error": {"Code": "PreconditionFailed", "Message": "Object already exists"},
                    "ResponseMetadata": {"HTTPStatusCode": 412},
                },
                "PutObject",
            )

        if ChecksumAlgorithm == "SHA256" and ChecksumSHA256 is not None:
            expected_b64 = base64.b64encode(hashlib.sha256(Body).digest()).decode("ascii")
            if ChecksumSHA256 != expected_b64:
                raise ClientError(
                    {
                        "Error": {"Code": "BadDigest", "Message": "SHA-256 checksum mismatch"},
                        "ResponseMetadata": {"HTTPStatusCode": 400},
                    },
                    "PutObject",
                )

        etag = f'"{hashlib.md5(Body).hexdigest()}"'
        self.objects[Key] = {
            "Body": Body,
            "ContentType": ContentType,
            "Metadata": dict(Metadata or {}),
            "ETag": etag,
            "LastModified": datetime.now(UTC),
        }
        return {"ETag": etag}

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        if Key not in self.objects:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )
        obj = self.objects[Key]
        return {
            "ContentType": obj["ContentType"],
            "Metadata": dict(obj["Metadata"]),
            "ETag": obj["ETag"],
            "ContentLength": len(obj["Body"]),
            "LastModified": obj["LastModified"],
        }

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        if Key not in self.objects:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "GetObject",
            )
        obj = self.objects[Key]
        return {
            "Body": _FakeBody(obj["Body"]),
            "ContentType": obj["ContentType"],
            "Metadata": dict(obj["Metadata"]),
            "ETag": obj["ETag"],
            "LastModified": obj["LastModified"],
        }

    def list_objects_v2(
        self,
        *,
        Bucket: str,
        Prefix: str = "",
        ContinuationToken: str | None = None,
    ) -> dict[str, Any]:
        del Bucket, ContinuationToken
        contents = [
            {
                "Key": k,
                "Size": len(v["Body"]),
                "ETag": v["ETag"],
                "LastModified": v["LastModified"],
            }
            for k, v in sorted(self.objects.items())
            if k.startswith(Prefix)
        ]
        return {"Contents": contents, "IsTruncated": False}


class GateStageResult(BaseModel):
    """Execution result for a single offline CI Data Validation Gate stage."""

    stage_id: str
    name: str
    layer: Literal["Bronze", "Silver", "Gold", "End-to-End"]
    passed: bool
    elapsed_ms: float
    checks_summary: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class CiDataGateReport(BaseModel):
    """Aggregate report emitted by `acdp.v2.ci_data_gate` for CLI, JSON, and GitHub Step Summary."""

    task_id: str = "TASK-QA-08"
    mode: str = "offline_ci_fixture"
    validated_at_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    passed: bool
    stages_passed: int
    stages_total: int
    total_elapsed_ms: float
    stages: list[GateStageResult] = Field(default_factory=list)

    def to_console_table(self) -> str:
        lines = [
            "=" * 94,
            f"TASK-QA-08 OFFLINE MEDALLION DATA VALIDATION GATE | Status: {'PASSED' if self.passed else 'FAILED'} "
            f"({self.stages_passed}/{self.stages_total} stages) | Elapsed: {self.total_elapsed_ms:.2f} ms",
            "-" * 94,
            f"{'Stage ID':<24} {'Layer':<12} {'Status':<8} {'Time(ms)':>9}  Summary",
            "-" * 94,
        ]
        for st in self.stages:
            status_txt = "PASS" if st.passed else "FAIL"
            lines.append(
                f"{st.stage_id:<24} {st.layer:<12} {status_txt:<8} {st.elapsed_ms:>9.2f}  {st.checks_summary}"
            )
            for err in st.errors:
                lines.append(f"  [ERROR] {err}")
        lines.append("=" * 94)
        return "\n".join(lines)

    def to_github_step_summary(self) -> str:
        badge = "PASS" if self.passed else "FAIL"
        lines = [
            f"### Automated Data Validation Gate (`TASK-QA-08`) — **{badge}** ({self.stages_passed}/{self.stages_total})",
            "",
            f"- **Mode**: `{self.mode}` (Zero Cloud/LLM/R2 Secrets)",
            f"- **Validated At (UTC)**: `{self.validated_at_utc}`",
            f"- **Total Latency**: `{self.total_elapsed_ms:.2f} ms`",
            "",
            "| Stage ID | Layer | Status | Latency (ms) | Verification Summary |",
            "| :--- | :---: | :---: | ---: | :--- |",
        ]
        for st in self.stages:
            status_label = "PASS" if st.passed else "FAIL"
            lines.append(
                f"| `{st.stage_id}` | {st.layer} | **{status_label}** | {st.elapsed_ms:.2f} | {st.checks_summary} |"
            )
        lines.append("")
        return "\n".join(lines)


def _parquet_bytes(rows: list[dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows), buf)
    return buf.getvalue()


def run_bronze_ci_gate() -> GateStageResult:
    """Stage 1: Verify Bronze provenance, UTF-8, boundary markers, SHA-256, 412 immutability & tamper detection."""
    t0 = time.perf_counter()
    errors: list[str] = []
    client = InMemoryR2Client()
    bucket = "acdp-ci-bronze"
    prev_bucket = bronze_crawl.settings.bucket_name
    bronze_crawl.settings.bucket_name = bucket
    try:
        samples = [
            (
                "https://codetour.org/",
                '<!-- ACDP_PAGE_BOUNDARY url="https://codetour.org/" -->\n'
                "<html><head><title>Code Tour 2026</title></head><body><h1>Code Tour 2026</h1></body></html>",
                datetime(2026, 11, 28, 8, 0, 0, tzinfo=UTC),
            ),
            (
                "https://challenge.zalo.ai/",
                '<!-- ACDP_PAGE_BOUNDARY url="https://challenge.zalo.ai/" -->\n'
                "<html><head><title>Zalo AI Challenge 2026</title></head><body><p>Cuộc thi AI</p></body></html>\n\n"
                '<!-- ACDP_PAGE_BOUNDARY url="https://challenge.zalo.ai/rules" -->\n'
                "<html><body><p>Thể lệ cuộc thi</p></body></html>",
                datetime(2026, 11, 28, 8, 5, 0, tzinfo=UTC),
            ),
            (
                "https://www.datathon.site/",
                '<!-- ACDP_PAGE_BOUNDARY url="https://www.datathon.site/" -->\n'
                "<html><head><title>Datathon 2026</title></head><body><p>VinUni Data Science</p></body></html>",
                datetime(2026, 11, 28, 8, 10, 0, tzinfo=UTC),
            ),
        ]

        bronze_keys: list[str] = []
        comp_keys: list[str] = []
        for url, html_body, crawled_at in samples:
            res = bronze_crawl.upload_to_bronze_with_result(
                html_body,
                url,
                http_status=200,
                crawl_mode="adaptive",
                crawled_at=crawled_at,
                skip_if_unchanged=True,
                enforce_immutable=True,
                s3_client=client,
            )
            if res.status != "uploaded" or not res.bronze_key:
                errors.append(f"Expected initial upload for {url}, got {res.status}")
                continue
            bronze_keys.append(res.bronze_key)
            comp_keys.append(compute_competition_key(url, season_year=2026))

        # 2-pass idempotent skip check
        pass2 = bronze_crawl.upload_to_bronze_with_result(
            samples[0][1],
            samples[0][0],
            http_status=200,
            crawl_mode="adaptive",
            crawled_at=datetime(2026, 11, 28, 9, 0, 0, tzinfo=UTC),
            skip_if_unchanged=True,
            enforce_immutable=True,
            s3_client=client,
        )
        idempotent_skip_ok = pass2.status == "skipped_unchanged" and len(client.objects) == 3
        if not idempotent_skip_ok:
            errors.append(f"2-pass Bronze idempotency failed: status={pass2.status}, objects={len(client.objects)}")

        # Immutability IfNoneMatch="*" HTTP 412 probe
        immutability_412_ok = False
        if bronze_keys:
            try:
                client.put_object(
                    Bucket=bucket,
                    Key=bronze_keys[0],
                    Body=b"<html>overwrite attempt</html>",
                    IfNoneMatch="*",
                )
            except ClientError as exc:
                immutability_412_ok = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 412
        if not immutability_412_ok:
            errors.append("IfNoneMatch='*' immutability probe did not return HTTP 412")

        # Seed Silver & Gold lineage Parquets in memory to verify full traceability
        if len(bronze_keys) == 3:
            client.seed_object(
                "silver/competitions.parquet",
                _parquet_bytes(
                    [
                        {"competition_key": ck, "name": f"Comp {idx}", "bronze_key": bk}
                        for idx, (ck, bk) in enumerate(zip(comp_keys, bronze_keys, strict=True))
                    ]
                ),
            )
            client.seed_object(
                "gold/dim_competition.parquet",
                _parquet_bytes(
                    [{"competition_sk": idx + 1, "competition_key": ck} for idx, ck in enumerate(comp_keys)]
                ),
            )

        audit = bronze_validate.audit_bronze_bucket(
            s3_client=client,
            bucket_name=bucket,
            verify_hashes=True,
            check_downstream=True,
            check_qdrant=False,
        )
        if audit.overall_status != "PASS":
            errors.append(f"Bronze audit failed: status={audit.overall_status}")
        if audit.provenance_pass_rate != 100.0 or audit.hash_integrity_pass_rate != 100.0:
            errors.append(
                f"Expected 100% Bronze rates, got provenance={audit.provenance_pass_rate}%, sha256={audit.hash_integrity_pass_rate}%"
            )
        if audit.downstream.silver_resolved_in_bronze != 3 or audit.downstream.gold_linked_to_silver != 3:
            errors.append("Downstream Silver/Gold lineage resolution count mismatch")

        # Negative tamper trap: corrupt 1 byte on stored HTML and ensure SHA-256 check catches it
        tamper_detected = False
        if bronze_keys:
            original_body = client.objects[bronze_keys[0]]["Body"]
            client.objects[bronze_keys[0]]["Body"] = original_body + b" "
            tampered_audit = bronze_validate.audit_bronze_bucket(
                s3_client=client,
                bucket_name=bucket,
                verify_hashes=True,
                check_downstream=False,
                check_qdrant=False,
            )
            tamper_detected = (
                tampered_audit.overall_status == "FAIL"
                and tampered_audit.hash_integrity_pass_count == 2
            )
            client.objects[bronze_keys[0]]["Body"] = original_body
        if not tamper_detected:
            errors.append("Bronze tamper probe failed to detect 1-byte SHA-256 corruption")

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return GateStageResult(
            stage_id="bronze_dq01",
            name="Bronze Provenance, Immutability & Tamper Gate",
            layer="Bronze",
            passed=len(errors) == 0,
            elapsed_ms=elapsed_ms,
            checks_summary=(
                f"{audit.v2_html_count}/3 v2 HTML | 100% Provenance & SHA-256 | "
                f"2-Pass Skip={idempotent_skip_ok} | 412 Guard={immutability_412_ok} | TamperTrap={tamper_detected}"
            ),
            metrics={
                "v2_html_count": audit.v2_html_count,
                "provenance_pass_rate": audit.provenance_pass_rate,
                "hash_integrity_pass_rate": audit.hash_integrity_pass_rate,
                "utf8_pass_rate": audit.utf8_pass_rate,
                "boundary_pass_rate": audit.boundary_pass_rate,
                "silver_resolved": audit.downstream.silver_resolved_in_bronze,
                "gold_linked": audit.downstream.gold_linked_to_silver,
                "idempotent_skip_ok": idempotent_skip_ok,
                "immutability_412_ok": immutability_412_ok,
                "tamper_detected": tamper_detected,
            },
            errors=errors,
        )
    finally:
        bronze_crawl.settings.bucket_name = prev_bucket


def run_silver_ci_gate(
    *,
    valid_fixture: Path = DEFAULT_VALID_SILVER_FIXTURE,
    invalid_fixture: Path = DEFAULT_INVALID_SILVER_FIXTURE,
) -> GateStageResult:
    """Stage 2: Verify ODCS v3.2.0 sync + Silver Pydantic/DuckDB valid pass and invalid circuit breaker."""
    t0 = time.perf_counter()
    errors: list[str] = []

    odcs = data_contracts.validate_odcs_contract_sync()
    if odcs.get("status") != "ok" or odcs.get("rules_count", 0) < 19:
        errors.append(f"ODCS contract sync invalid: {odcs}")

    valid_rep = data_contracts.audit_local_source(valid_fixture, reference_year=2026, fail_fast=False)
    if valid_rep.circuit_breaker_tripped or valid_rep.critical_failed != 0:
        errors.append(
            f"Valid Silver fixture tripped circuit breaker: critical_failed={valid_rep.critical_failed}"
        )

    invalid_rep = data_contracts.audit_local_source(invalid_fixture, reference_year=2026, fail_fast=False)
    if not invalid_rep.circuit_breaker_tripped or invalid_rep.critical_failed < 10:
        errors.append(
            f"Invalid Silver fixture did not trip circuit breaker as expected: critical_failed={invalid_rep.critical_failed}"
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateStageResult(
        stage_id="silver_odcs_dq03",
        name="Silver ODCS v3.2.0 & DIR-022 Circuit Breaker",
        layer="Silver",
        passed=len(errors) == 0,
        elapsed_ms=elapsed_ms,
        checks_summary=(
            f"ODCS {odcs.get('apiVersion')} ({odcs.get('rules_count')} rules) | "
            f"Valid Batch: 0 critical fails | Invalid Batch: {invalid_rep.critical_failed} critical fails tripped"
        ),
        metrics={
            "odcs_api_version": odcs.get("apiVersion"),
            "odcs_rules_count": odcs.get("rules_count"),
            "valid_critical_failed": valid_rep.critical_failed,
            "valid_warnings": valid_rep.warning_count,
            "invalid_critical_failed": invalid_rep.critical_failed,
            "invalid_tripped": invalid_rep.circuit_breaker_tripped,
        },
        errors=errors,
    )


def run_gold_ci_gate(*, fixture_path: Path = DEFAULT_DQ04_FIXTURE) -> GateStageResult:
    """Stage 3: Verify Gold 5-Suite Integrity (Grain/SK/RI/Reconciliation) & 19/19 RTM SQL queries."""
    t0 = time.perf_counter()
    errors: list[str] = []

    report = gold_validate.audit_e2e_fixture(fixture_path)
    if not report.passed:
        errors.append(f"Gold 5-Suite failed: {report.checks_passed}/{report.checks_total}")
    if report.checks_passed != 50 or report.checks_total != 50:
        errors.append(f"Expected 50/50 Core Gold checks, got {report.checks_passed}/{report.checks_total}")
    if report.business_questions_passed != 19 or report.business_questions_total != 19:
        errors.append(
            f"Expected 19/19 Gold BQ checks, got {report.business_questions_passed}/{report.business_questions_total}"
        )
    if report.legacy_views_verified != 4:
        errors.append(f"Expected 4 legacy BI views verified, got {report.legacy_views_verified}")

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateStageResult(
        stage_id="gold_integrity_dq05",
        name="Gold Kimball 5-Suite RI & Reconciliation Gate",
        layer="Gold",
        passed=len(errors) == 0,
        elapsed_ms=elapsed_ms,
        checks_summary=(
            f"Core {report.checks_passed}/{report.checks_total} | "
            f"RTM Gold BQ {report.business_questions_passed}/{report.business_questions_total} | "
            f"Legacy Views {report.legacy_views_verified}/4 | Drift={report.reconciliation_summary.get('domain_bridge_drift_vnd', 'n/a')} VND"
        ),
        metrics={
            "checks_passed": report.checks_passed,
            "checks_total": report.checks_total,
            "business_questions_passed": report.business_questions_passed,
            "business_questions_total": report.business_questions_total,
            "legacy_views_verified": report.legacy_views_verified,
            "reconciliation_summary": report.reconciliation_summary,
        },
        errors=errors,
    )


def run_gold_determinism_ci_gate(*, fixture_path: Path = DEFAULT_DQ04_FIXTURE) -> GateStageResult:
    """Stage 4: Run two independent Gold Star Schema builds and assert 15/15 canonical SHA-256 parity."""
    t0 = time.perf_counter()
    errors: list[str] = []

    with tempfile.TemporaryDirectory(prefix="qa08_det_") as tmp_str:
        tmp_dir = Path(tmp_str)
        ext_dir = tmp_dir / "extractions"
        ext_dir.mkdir(parents=True, exist_ok=True)
        (ext_dir / fixture_path.name).write_text(fixture_path.read_text(encoding="utf-8"), encoding="utf-8")
        comps, _ = load_silver_competitions_with_source(ext_dir)

        snapshots: list[dict[str, Any]] = []
        for idx in (1, 2):
            silver_dir = tmp_dir / f"run{idx}" / "silver"
            gold_dir = tmp_dir / f"run{idx}" / "gold"
            export_silver_parquet(comps, output_dir=silver_dir, enforce_contract=True)
            build_gold_star_schema(
                db_path=None,
                competitions=comps,
                source_batch_file="qa08_det_fixed",
                gold_dir=gold_dir,
                sync_r2=False,
                enforce_contract=True,
                run_id=f"qa08-det-run-{idx}",
            )
            snapshots.append(compute_gold_canonical_snapshot(gold_dir))

    snap1, snap2 = snapshots[0], snapshots[1]
    matched_tables = sum(
        1
        for entity in GOLD_ENTITIES
        if snap1["tables"].get(entity, {}).get("sha256") == snap2["tables"].get(entity, {}).get("sha256")
    )
    overall_match = snap1["overall_sha256"] == snap2["overall_sha256"]
    if not overall_match or matched_tables != len(GOLD_ENTITIES):
        errors.append(
            f"Gold 2-pass determinism drift: matched={matched_tables}/{len(GOLD_ENTITIES)}, "
            f"sha1={snap1['overall_sha256'][:12]}, sha2={snap2['overall_sha256'][:12]}"
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateStageResult(
        stage_id="gold_determinism_dq06",
        name="Gold 2-Pass SHA-256 Determinism Gate",
        layer="End-to-End",
        passed=len(errors) == 0,
        elapsed_ms=elapsed_ms,
        checks_summary=(
            f"{matched_tables}/{len(GOLD_ENTITIES)} Gold Parquet tables SHA-256 identical | "
            f"digest={snap1['overall_sha256'][:16]}..."
        ),
        metrics={
            "tables_matched": matched_tables,
            "tables_total": len(GOLD_ENTITIES),
            "overall_sha256": snap1["overall_sha256"],
            "overall_match": overall_match,
        },
        errors=errors,
    )


def run_all_ci_data_gates() -> CiDataGateReport:
    """Execute all 4 offline Medallion CI validation gates sequentially and aggregate report."""
    t_total = time.perf_counter()
    stages = [
        run_bronze_ci_gate(),
        run_silver_ci_gate(),
        run_gold_ci_gate(),
        run_gold_determinism_ci_gate(),
    ]
    passed_count = sum(1 for s in stages if s.passed)
    return CiDataGateReport(
        passed=passed_count == len(stages),
        stages_passed=passed_count,
        stages_total=len(stages),
        total_elapsed_ms=round((time.perf_counter() - t_total) * 1000, 2),
        stages=stages,
    )


def _build_ci_seed_competitions(count: int = 20) -> list[Competition]:
    """Build deterministic valid Silver v2 competitions spanning all 5 domains and team-size variants."""
    domain_specs: tuple[tuple[list[str], str], ...] = (
        (["AI & Data Science", "Machine Learning"], "HCM-UTE FIT"),
        (["Web3", "Blockchain", "FinTech"], "Vietnam FinTech Alliance"),
        (["Software Engineering", "Web Development"], "VNG Corporation"),
        (["Cybersecurity", "IoT", "Embedded"], "UIT Information Security Lab"),
        (["Startup", "UI/UX Design"], "NIC Vietnam"),
    )
    modes: tuple[Literal["online", "offline", "hybrid"], ...] = ("online", "hybrid", "offline")
    statuses: tuple[Literal["open", "upcoming", "closed"], ...] = ("open", "upcoming", "open")

    competitions: list[Competition] = []
    for i in range(count):
        categories, org = domain_specs[i % len(domain_specs)]
        season = 2025 + (i % 3)
        if i in (0, 5):
            tmin, tmax, is_ind = 1, 1, True
        elif i in (4, 9):
            tmin, tmax, is_ind = None, None, True
        else:
            tmin, tmax, is_ind = 2, 4, False

        url = f"https://ci-contest-{i + 1:02d}.edu.vn"
        competitions.append(
            Competition(
                competition_key=compute_competition_key(url, season_year=season),
                name=f"ACDP CI Student Tech Challenge #{i + 1:02d} ({season})",
                tagline="Cuộc thi công nghệ dành cho sinh viên đại học",
                url=url,
                source_url=url,
                bronze_key=f"bronze/ci-contest-{i + 1:02d}.edu.vn/year={season}/month=10/day=15/17958500{i:02d}.html",
                summary="Cuộc thi học thuật CNTT, AI, Dữ liệu và An toàn thông tin dành cho sinh viên đại học.",
                challenge_overview="Xây dựng giải pháp phần mềm, dữ liệu hoặc mô hình AI thực tế trong 48 giờ.",
                organizers=[org],
                partners_and_sponsors=[f"Tech Sponsor #{(i % 4) + 1}"],
                category=categories,
                target_audience="Sinh viên đại học ngành CNTT và Kỹ thuật Dữ liệu",
                team_size_min=tmin,
                team_size_max=tmax,
                is_individual_allowed=is_ind,
                eligibility_level="undergraduate",
                allowed_majors=["Kỹ thuật Dữ liệu", "Công nghệ Thông tin"],
                required_skills=["Python", "SQL", "Git"],
                mode=modes[i % len(modes)],
                location="TP. Hồ Chí Minh" if i % 2 == 0 else "Online",
                participation_fee="Miễn phí",
                total_prize_pool="50 triệu VNĐ",
                total_prize_vnd=50_000_000,
                registration_start=f"{season}-09-01",
                registration_deadline=f"{season}-10-20",
                event_start=f"{season}-11-01",
                event_end=f"{season}-11-15",
                registration_status=statuses[i % len(statuses)],
                official_rules_url=f"{url}/rules.pdf",
                organizer_contact=f"contact@ci-contest-{i + 1:02d}.edu.vn",
                requires_advisor=True,
                prizes=[
                    PrizeTier(
                        tier="Giải Nhất",
                        reward="30 triệu VNĐ",
                        tier_rank=1,
                        quantity=1,
                        currency="VND",
                        prize_type="cash",
                        estimated_value_vnd=30_000_000,
                    ),
                    PrizeTier(
                        tier="Giải Nhì",
                        reward="20 triệu VNĐ",
                        tier_rank=2,
                        quantity=1,
                        currency="VND",
                        prize_type="cash",
                        estimated_value_vnd=20_000_000,
                    ),
                ],
                timeline_stages=[
                    TimelineStage(
                        stage_name="Vòng Sơ loại",
                        start_date=f"{season}-11-01",
                        end_date=f"{season}-11-05",
                    ),
                    TimelineStage(
                        stage_name="Vòng Chung kết",
                        start_date=f"{season}-11-10",
                        end_date=f"{season}-11-15",
                    ),
                ],
                season_year=season,
                schema_version="2.0.0",
            )
        )
    return competitions


def seed_ci_gold_fixture(gold_dir: Path, *, count: int = 20) -> dict[str, Any]:
    """Materialize a deterministic 20-competition Gold Star Schema into `gold_dir` for offline API CI."""
    t0 = time.perf_counter()
    gold_dir.mkdir(parents=True, exist_ok=True)
    competitions = _build_ci_seed_competitions(count=count)
    build_gold_star_schema(
        db_path=None,
        competitions=competitions,
        source_batch_file=f"ci_seed_{count}",
        gold_dir=gold_dir,
        sync_r2=False,
        enforce_contract=True,
    )
    parquet_files = sorted(p.name for p in gold_dir.glob("*.parquet"))
    return {
        "gold_dir": str(gold_dir.resolve()),
        "competitions_seeded": len(competitions),
        "parquet_files_count": len(parquet_files),
        "parquet_files": parquet_files,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TASK-QA-08 Offline CI Data Validation Gate & Seeder")
    parser.add_argument("--run-all", action="store_true", help="Run all 4 offline Medallion DQ gates (default).")
    parser.add_argument(
        "--seed-ci-gold-dir",
        type=Path,
        default=None,
        help="Generate deterministic 20-competition Gold Parquets into <dir> for offline FastAPI tests.",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="Optional JSON output report path.")
    parser.add_argument("--summary-file", type=Path, default=None, help="Append Markdown summary (e.g. $GITHUB_STEP_SUMMARY).")
    parser.add_argument("--benchmark", action="store_true", help="Run 3 consecutive gate iterations and emit latency stats.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    if args.seed_ci_gold_dir is not None:
        seed_info = seed_ci_gold_fixture(args.seed_ci_gold_dir)
        print(json.dumps(seed_info, ensure_ascii=False, indent=2))
        if not args.run_all and not args.benchmark:
            return 0

    if args.benchmark:
        runs = [run_all_ci_data_gates() for _ in range(3)]
        bench_payload = {
            "task_id": "TASK-QA-08",
            "benchmarked_at_utc": datetime.now(UTC).isoformat(),
            "iterations": len(runs),
            "all_passed": all(r.passed for r in runs),
            "runs": [
                {
                    "iteration": idx + 1,
                    "total_elapsed_ms": r.total_elapsed_ms,
                    "stages": {s.stage_id: s.elapsed_ms for s in r.stages},
                }
                for idx, r in enumerate(runs)
            ],
            "mean_total_ms": round(sum(r.total_elapsed_ms for r in runs) / len(runs), 2),
        }
        print(json.dumps(bench_payload, ensure_ascii=False, indent=2))
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json.dumps(bench_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0 if bench_payload["all_passed"] else 1

    report = run_all_ci_data_gates()
    print(report.to_console_table())

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
        print(f">> [QA-08 REPORT SAVED] -> {args.json_out}")

    if args.summary_file is not None:
        args.summary_file.parent.mkdir(parents=True, exist_ok=True)
        with args.summary_file.open("a", encoding="utf-8") as fh:
            fh.write(report.to_github_step_summary() + "\n")

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
