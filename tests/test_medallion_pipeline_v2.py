"""Automated verification tests for Prefect 3 v2 Medallion Flow (TASK-OPS-05)."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.heavy_extras

pytest.importorskip("prefect")
pytest.importorskip("langchain_core")
pytest.importorskip("langchain_qdrant")
pytest.importorskip("crawl4ai")

from prefect.settings import (  # noqa: E402
    PREFECT_API_URL,
    PREFECT_SERVER_ALLOW_EPHEMERAL_MODE,
    temporary_settings,
)

from acdp.v2 import (  # noqa: E402
    bronze_validate,
    data_contracts,
    gold_star_schema,
    gold_validate,
    rag_ingest,
    run_manifest,
    silver_transform,
)
from acdp.v2.data_contracts import DataContractViolationError  # noqa: E402
from acdp.v2.flow import medallion_pipeline as flow_mod  # noqa: E402
from acdp.v2.run_manifest import DEFAULT_DQ04_FIXTURE, PipelineRunManifest, trace_lineage  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
V2_FLOW_PATH = REPO_ROOT / "src" / "acdp" / "v2" / "flow" / "medallion_pipeline.py"
V1_FLOW_PATH = REPO_ROOT / "src" / "acdp" / "flows" / "medallion_pipeline.py"


def test_v2_flow_has_zero_v1_imports_and_five_prefect_tasks() -> None:
    """Verify v2 flow uses zero legacy v1 modules, keeps v1 file intact, and exposes 5 @task + 1 @flow."""
    assert V1_FLOW_PATH.exists(), "Legacy v1 flow must remain preserved under src/acdp/flows/"
    source = V2_FLOW_PATH.read_text(encoding="utf-8")
    for legacy_token in ("1_crawl_to_bronze", "2_instruction", "3_ingest_to_qdrant", "4_analytics_gold"):
        assert legacy_token not in source, f"Legacy v1 reference '{legacy_token}' found in v2 flow"

    tree = ast.parse(source)
    task_names: list[str] = []
    flow_names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            for dec in node.decorator_list:
                dec_name = dec.func.id if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name) else getattr(dec, "id", "")
                if dec_name == "task":
                    task_names.append(node.name)
                elif dec_name == "flow":
                    flow_names.append(node.name)

    assert task_names == [
        "task_discovery_and_bronze",
        "task_silver_hybrid_and_odcs",
        "task_build_gold_and_validate",
        "task_ingest_qdrant_v2",
        "task_emit_run_manifest",
    ]
    assert flow_names == ["medallion_lakehouse_flow"]


def test_dry_run_e2e_with_qdrant_and_reverse_lineage() -> None:
    """Run full 5-task v2 flow offline on DQ-04 fixture with Qdrant + reverse lineage verification."""
    res = flow_mod.medallion_lakehouse_flow.fn(
        dry_run=True,
        ingest_qdrant=True,
        fixture_path=DEFAULT_DQ04_FIXTURE,
        direct=True,
    )
    assert res["status"] == "COMPLETE"
    assert res["bronze_objects"] == 16
    assert res["silver_competitions"] == 12
    assert res["gold_tables"] == 15
    assert res["dq05_passed"] is True
    assert res["qdrant_collection"] == "acdp_prefect_v2_dry_run"
    assert res["qdrant_points"] > 0

    manifest = PipelineRunManifest.model_validate(res["manifest"])
    assert manifest.task_id == "TASK-OPS-05"
    assert manifest.versions.pipeline_version == "v2"
    assert [s.stage_name for s in manifest.stages] == [
        "discovery",
        "bronze",
        "silver",
        "gold",
        "gold_validate",
        "qdrant",
    ]
    assert all(s.status == "COMPLETE" for s in manifest.stages)
    assert len(manifest.competition_lineage) == 12
    for rec in manifest.competition_lineage:
        traced_key = trace_lineage(manifest, rec.competition_key)
        assert traced_key["found"] is True
        assert rec.qdrant_point_ids, f"Missing Qdrant points for {rec.competition_key}"
        traced_pt = trace_lineage(manifest, rec.qdrant_point_ids[0])
        assert traced_pt["found"] is True


def test_dry_run_without_qdrant_marks_stage_skipped() -> None:
    """Verify Qdrant stage logs SKIPPED while Discovery/Bronze/Silver/Gold/Manifest complete cleanly."""
    res = flow_mod.medallion_lakehouse_flow.fn(
        dry_run=True,
        ingest_qdrant=False,
        fixture_path=DEFAULT_DQ04_FIXTURE,
        direct=True,
    )
    assert res["status"] == "COMPLETE"
    assert res["qdrant_collection"] is None
    assert res["qdrant_points"] == 0
    assert res["dq05_passed"] is True

    manifest = PipelineRunManifest.model_validate(res["manifest"])
    qdrant_stage = next(s for s in manifest.stages if s.stage_name == "qdrant")
    assert qdrant_stage.status == "SKIPPED"
    assert len(manifest.competition_lineage) == 12


def test_dry_run_two_consecutive_runs_are_idempotent() -> None:
    """Two consecutive offline flow runs on identical input yield bit-identical Gold & Qdrant snapshots."""
    r1 = flow_mod.medallion_lakehouse_flow.fn(dry_run=True, ingest_qdrant=True, run_id="ops05-idem-r1", direct=True)
    r2 = flow_mod.medallion_lakehouse_flow.fn(dry_run=True, ingest_qdrant=True, run_id="ops05-idem-r2", direct=True)

    assert r1["gold_snapshot_sha256"] == r2["gold_snapshot_sha256"]
    assert r1["qdrant_snapshot_sha256"] == r2["qdrant_snapshot_sha256"]
    assert r1["qdrant_points"] == r2["qdrant_points"] > 0


def test_odcs_fail_fast_blocks_gold_and_qdrant(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Critical ODCS failure in Task 2 raises DataContractViolationError and never calls Gold/Qdrant."""
    bad_fixture = tmp_path / "invalid_odcs_batch.json"
    bad_fixture.write_text(
        json.dumps(
            {
                "competitions": [
                    {
                        "name": "Cuộc thi vẽ tranh mầm non mùa hè 2026",
                        "url": "https://ybox.vn/tin-tuc/cuoc-thi-ve-tranh-mam-non",
                        "source_url": "https://ybox.vn/tin-tuc/cuoc-thi-ve-tranh-mam-non",
                        "summary": "Cuộc thi năng khiếu mỹ thuật dành cho trẻ em mầm non.",
                        "organizers": ["CLB Mỹ thuật"],
                        "category": ["Nghệ thuật"],
                        "mode": "offline",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    gold_calls = 0
    qdrant_calls = 0

    def _spy_gold(*args: Any, **kwargs: Any) -> dict[str, Any]:
        nonlocal gold_calls
        gold_calls += 1
        return {}

    def _spy_qdrant(*args: Any, **kwargs: Any) -> dict[str, Any]:
        nonlocal qdrant_calls
        qdrant_calls += 1
        return {}

    monkeypatch.setattr(flow_mod, "task_build_gold_and_validate", _spy_gold)
    monkeypatch.setattr(flow_mod, "task_ingest_qdrant_v2", _spy_qdrant)

    with pytest.raises(DataContractViolationError):
        flow_mod.medallion_lakehouse_flow.fn(
            dry_run=True,
            strict_gate=True,
            ingest_qdrant=True,
            fixture_path=bad_fixture,
            direct=True,
        )

    assert gold_calls == 0
    assert qdrant_calls == 0


def test_live_r2_mode_orchestrates_v2_modules_and_uploads_manifest(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify live R2 path wires all v2 modules and persists Run Manifest to R2 manifests/."""
    sample_comps, _ = run_manifest.load_raw_fixture_competitions(DEFAULT_DQ04_FIXTURE)
    subset_comps = sample_comps[:3]
    put_calls: list[dict[str, Any]] = []

    class _FakeS3Client:
        def put_object(self, **kwargs: Any) -> dict[str, Any]:
            put_calls.append(kwargs)
            return {"ETag": '"mock-etag"'}

    monkeypatch.setattr(flow_mod.settings, "bucket_name", "acdp-lakehouse-test")
    monkeypatch.setattr(type(flow_mod.settings), "create_r2_client", lambda _self: _FakeS3Client())

    fake_audit = bronze_validate.BronzeValidationReport(
        bucket="acdp-lakehouse-test",
        audited_at_utc="2026-12-06T00:00:00Z",
        total_objects=3,
        v2_html_count=3,
        v1_legacy_count=0,
        system_count=0,
        v2_total_bytes=4096,
        v2_unique_domains=3,
        taxonomy_pass_count=3,
        non_empty_pass_count=3,
        utf8_pass_count=3,
        boundary_pass_count=3,
        provenance_pass_count=3,
        hash_integrity_pass_count=3,
        provenance_pass_rate=100.0,
        utf8_pass_rate=100.0,
        hash_integrity_pass_rate=100.0,
        boundary_pass_rate=100.0,
        taxonomy_pass_rate=100.0,
        non_empty_pass_rate=100.0,
        duplicate_content_groups={},
        downstream=bronze_validate.DownstreamTraceabilityAudit(),
        overall_status="PASS",
    )
    monkeypatch.setattr(bronze_validate, "audit_bronze_bucket", lambda _s3, _b: fake_audit)
    monkeypatch.setattr(
        silver_transform,
        "run_silver_transform",
        lambda **kwargs: {"uploaded_json_count": 3, "run_id": kwargs.get("run_id")},
    )
    monkeypatch.setattr(
        gold_star_schema,
        "load_silver_competitions_from_r2",
        lambda target_date=None: (subset_comps, "r2:silver/extractions@2026-12-06"),
    )
    monkeypatch.setattr(
        data_contracts,
        "validate_silver_records_pydantic",
        lambda comps: [
            data_contracts.RuleResult(
                rule_id="C01",
                name="mock_pass",
                layer="silver",
                engine="pydantic",
                severity="CRITICAL",
                status="PASS",
                checked_count=len(comps),
            )
        ],
    )
    monkeypatch.setattr(
        gold_star_schema,
        "export_silver_parquet",
        lambda comps, output_dir=None, enforce_contract=True: [
            "s3://acdp-lakehouse-test/silver/competitions.parquet",
            "s3://acdp-lakehouse-test/silver/prizes.parquet",
            "s3://acdp-lakehouse-test/silver/timeline_stages.parquet",
        ],
    )

    gold_calls: list[dict[str, Any]] = []

    def _fake_build_gold(**kwargs: Any) -> list[str]:
        gold_calls.append(kwargs)
        return [f"s3://acdp-lakehouse-test/gold/{e}.parquet" for e in gold_star_schema.GOLD_ENTITIES]

    monkeypatch.setattr(gold_star_schema, "build_gold_star_schema", _fake_build_gold)
    monkeypatch.setattr(
        flow_mod,
        "compute_gold_canonical_snapshot",
        lambda **_kwargs: {
            "table_count": len(gold_star_schema.GOLD_ENTITIES),
            "overall_sha256": "a" * 64,
            "tables": {e: {"row_count": 3, "sha256": "b" * 64} for e in gold_star_schema.GOLD_ENTITIES},
        },
    )
    monkeypatch.setattr(
        gold_validate,
        "audit_gold_on_r2",
        lambda rtm_path=None: gold_validate.GoldValidationReport(
            source_label="r2://acdp-lakehouse-test/gold/",
            mode="r2_audit",
            passed=True,
            checks_total=22,
            checks_passed=22,
            checks_failed=0,
            business_questions_total=24,
            business_questions_passed=24,
            legacy_views_verified=4,
            elapsed_ms=120.5,
        ),
    )
    monkeypatch.setattr(
        rag_ingest,
        "ingest",
        lambda target_date=None, dry_run=False, max_docs=0: {
            "chosen_date": target_date or "2026-12-06",
            "docs_loaded": 3,
            "completed_domains": ["codetour.org"],
            "total_chunks": 9,
            "dry_run": False,
        },
    )

    res = flow_mod.medallion_lakehouse_flow.fn(
        dry_run=False,
        execute_llm=True,
        ingest_qdrant=True,
        target_date="2026-12-06",
        run_id="ops05-live-test",
        direct=True,
    )

    assert res["status"] == "COMPLETE"
    assert res["bronze_objects"] == 3
    assert res["silver_competitions"] == 3
    assert res["gold_tables"] == 15
    assert res["dq05_passed"] is True
    assert res["qdrant_points"] == 9
    assert gold_calls and gold_calls[0]["sync_r2"] is True
    uploaded_keys = {call["Key"] for call in put_calls}
    assert flow_mod.R2_MANIFEST_LATEST_KEY in uploaded_keys
    assert any(k.startswith("manifests/year=") and k.endswith("/ops05-live-test.json") for k in uploaded_keys)


def test_prefect_ephemeral_engine_runs_flow_and_retries_transient_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Execute real Prefect 3 ephemeral engine and confirm task retry recovers from transient error."""
    attempts = 0
    real_builder = flow_mod._build_dry_run_discovery_and_bronze

    def _flaky_builder(*, fixture_path: Path | None, max_items: int) -> dict[str, Any]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("Simulated transient R2/network timeout")
        return real_builder(fixture_path=fixture_path, max_items=max_items)

    monkeypatch.setattr(flow_mod, "_build_dry_run_discovery_and_bronze", _flaky_builder)
    monkeypatch.setattr(
        flow_mod,
        "task_discovery_and_bronze",
        flow_mod.task_discovery_and_bronze.with_options(retry_delay_seconds=0),
    )

    with temporary_settings({PREFECT_API_URL: None, PREFECT_SERVER_ALLOW_EPHEMERAL_MODE: True}):
        res = flow_mod.medallion_lakehouse_flow(
            dry_run=True,
            ingest_qdrant=False,
            fixture_path=DEFAULT_DQ04_FIXTURE,
            run_id="ops05-prefect-retry",
        )

    assert attempts == 2
    assert res["status"] == "COMPLETE"
    assert res["dq05_passed"] is True


def test_cli_dry_run_direct_writes_valid_manifest_file(tmp_path: Path) -> None:
    """CLI --dry-run --direct --ingest-qdrant --manifest-out exits 0 and writes valid PipelineRunManifest."""
    out_file = tmp_path / "ops05_manifest.json"
    exit_code = flow_mod.main(
        [
            "--dry-run",
            "--direct",
            "--ingest-qdrant",
            "--manifest-out",
            str(out_file),
        ]
    )
    assert exit_code == 0
    assert out_file.exists()
    manifest = PipelineRunManifest.model_validate_json(out_file.read_text(encoding="utf-8"))
    assert manifest.task_id == "TASK-OPS-05"
    assert manifest.status == "COMPLETE"
    assert manifest.row_counts["silver_competitions"] == 12
    assert manifest.row_counts["qdrant_points"] > 0
