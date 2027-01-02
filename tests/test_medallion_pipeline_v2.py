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
    from acdp.v2 import delta_storage

    subset_comps = list({c.competition_key: c for c in sample_comps}.values())[:3]
    monkeypatch.setattr(
        delta_storage, "write_or_merge_competitions",
        lambda uri, comps: {"version": 0, "inserted": len(comps), "updated": 0, "unchanged": 0},
    )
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
        lambda target_date=None, dry_run=False, max_docs=0, prune_orphans=True: {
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


def test_filter_new_discovery_urls_skips_existing_and_allows_new_aggregator_posts() -> None:
    """_filter_new_discovery_urls skips existing URLs/standalone hosts while keeping new aggregator posts."""
    from acdp.v2.discovery import DiscoveredCandidate

    candidates = [
        DiscoveredCandidate(canonical_url="https://codetour.org/about", raw_url="https://codetour.org/about", domain="codetour.org", discovery_tier="tier1_zero_quota", needs_crawl=True),
        DiscoveredCandidate(canonical_url="https://ybox.vn/cuoc-thi/old-post", raw_url="https://ybox.vn/cuoc-thi/old-post", domain="ybox.vn", discovery_tier="tier1_zero_quota", needs_crawl=True),
        DiscoveredCandidate(canonical_url="https://ybox.vn/cuoc-thi/brand-new-2027", raw_url="https://ybox.vn/cuoc-thi/brand-new-2027", domain="ybox.vn", discovery_tier="tier1_zero_quota", needs_crawl=True),
        DiscoveredCandidate(canonical_url="https://newcontest.example.vn/", raw_url="https://newcontest.example.vn/", domain="newcontest.example.vn", discovery_tier="tier2_search_api", needs_crawl=True),
        DiscoveredCandidate(canonical_url="https://skip.example.vn/", raw_url="https://skip.example.vn/", domain="skip.example.vn", discovery_tier="tier2_search_api", needs_crawl=False),
    ]
    new_urls, skipped = flow_mod._filter_new_discovery_urls(
        candidates,
        existing_urls={"https://ybox.vn/cuoc-thi/old-post"},
        existing_hosts={"codetour.org"},
    )
    assert skipped == 2
    assert new_urls == [
        "https://ybox.vn/cuoc-thi/brand-new-2027",
        "https://newcontest.example.vn/",
    ]


def test_silver_select_bronze_snapshots_respects_only_bronze_keys() -> None:
    """_select_bronze_snapshots downloads ONLY the requested only_bronze_keys."""
    target_key = "bronze/newcontest.vn/year=2027/month=01/day=02/1800000001.html"
    old_key = "bronze/aaa-old.vn/year=2026/month=09/day=01/1700000001.html"
    downloaded: list[str] = []

    class _FakePaginator:
        def paginate(self, **_kwargs: Any) -> list[dict[str, Any]]:
            return [{"Contents": [{"Key": old_key, "Size": 100}, {"Key": target_key, "Size": 120}]}]

    class _FakeBody:
        def __init__(self, text: str) -> None:
            self._text = text

        def read(self) -> bytes:
            return self._text.encode("utf-8")

    class _FakeS3:
        def get_paginator(self, _name: str) -> _FakePaginator:
            return _FakePaginator()

        def get_object(self, **_kwargs: Any) -> dict[str, Any]:
            k = _kwargs["Key"]
            downloaded.append(k)
            return {"Body": _FakeBody("<html><body><h1>New Contest 2027</h1></body></html>"), "Metadata": {}}

    chosen_date, snaps = silver_transform._select_bronze_snapshots(
        _FakeS3(),
        "acdp-lakehouse-test",
        only_bronze_keys=[target_key],
    )
    assert chosen_date == "2027-01-02"
    assert [s["key"] for s in snaps] == [target_key]
    assert downloaded == [target_key]


def test_rag_ingest_only_competition_keys_skips_prune(monkeypatch: pytest.MonkeyPatch) -> None:
    """Targeted append ingestion filters docs to only_competition_keys and never prunes old Qdrant points."""
    from langchain_core.documents import Document

    docs = [
        Document(page_content="Old contest rules", metadata={"domain": "old.vn", "canonical_url": "https://old.vn", "competition_key": "k_old"}),
        Document(page_content="New contest rules", metadata={"domain": "new.vn", "canonical_url": "https://new.vn", "competition_key": "k_new"}),
    ]
    ingested_keys: list[str] = []
    prune_called = False

    monkeypatch.setattr(rag_ingest.settings, "bucket_name", "acdp-lakehouse-test")
    monkeypatch.setattr(type(rag_ingest.settings), "create_r2_client", lambda _self: object())
    monkeypatch.setattr(rag_ingest, "load_competition_documents_from_silver", lambda **_kwargs: ("2027-01-02", docs))
    monkeypatch.setattr(rag_ingest, "CloudflareWorkersAIEmbeddings", lambda: object())
    monkeypatch.setattr(rag_ingest, "QdrantClient", lambda **_kwargs: object())

    def _fake_upsert(**kwargs: Any) -> dict[str, Any]:
        ingested_keys.extend(d.metadata["competition_key"] for d in kwargs["docs"])
        return {"docs_loaded": len(kwargs["docs"]), "completed_domains": ["new.vn"], "total_chunks": 2}

    def _spy_prune(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        nonlocal prune_called
        prune_called = True
        return {}

    monkeypatch.setattr(rag_ingest, "ingest_documents_idempotent", _fake_upsert)
    monkeypatch.setattr(rag_ingest, "prune_orphan_qdrant_points", _spy_prune)

    res = rag_ingest.ingest(dry_run=False, prune_orphans=True, only_competition_keys={"k_new"})
    assert ingested_keys == ["k_new"]
    assert prune_called is False
    assert res["total_chunks"] == 2


def test_append_new_flow_discovers_merges_delta_rebuilds_full_gold_and_appends_qdrant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Single-command append_new discovers brand-new URL, merges Delta, rebuilds full Gold, appends Qdrant safely."""
    from acdp.v2 import bronze_crawl, delta_storage, discovery
    from acdp.v2.schemas import Competition, compute_competition_key

    existing_comps = [
        Competition(
            name="Alpha AI Contest 2026",
            url="https://alpha.example.vn",
            source_url="https://alpha.example.vn",
            summary="Alpha AI contest.",
            organizers=["Alpha Org"],
            category=["Artificial Intelligence"],
            mode="online",
            season_year=2026,
            competition_key=compute_competition_key("https://alpha.example.vn", season_year=2026),
        ),
        Competition(
            name="Beta Data Challenge 2026",
            url="https://beta.example.vn",
            source_url="https://beta.example.vn",
            summary="Beta data challenge.",
            organizers=["Beta Org"],
            category=["Data Science"],
            mode="offline",
            season_year=2026,
            competition_key=compute_competition_key("https://beta.example.vn", season_year=2026),
        ),
    ]
    new_comp = Competition(
        name="Gamma Security CTF 2027",
        url="https://gamma.example.vn",
        source_url="https://gamma.example.vn",
        summary="Gamma security CTF.",
        organizers=["Gamma Org"],
        category=["Cybersecurity"],
        mode="hybrid",
        season_year=2027,
        competition_key=compute_competition_key("https://gamma.example.vn", season_year=2027),
    )
    new_url = discovery.canonicalize_url(new_comp.url) or new_comp.url
    new_bronze_key = "bronze/newcontest.vn/year=2027/month=01/day=02/1800000002.html"

    captured: dict[str, Any] = {}

    class _FakeS3:
        def get_paginator(self, _name: str) -> Any:
            class _P:
                def paginate(self, **_kwargs: Any) -> list[dict[str, Any]]:
                    return [{"Contents": [{"Key": "bronze/old.vn/year=2026/month=09/day=01/1700000001.html", "Size": 10}]}]
            return _P()

        def put_object(self, **kwargs: Any) -> dict[str, Any]:
            return {"ETag": '"ok"'}

    monkeypatch.setattr(flow_mod.settings, "bucket_name", "acdp-lakehouse-test")
    monkeypatch.setattr(type(flow_mod.settings), "create_r2_client", lambda _self: _FakeS3())

    async def _fake_disc(**kwargs: Any) -> Any:
        captured["include_seeds"] = kwargs.get("include_seeds")
        return discovery.DiscoveryManifest(
            generated_at_utc="2027-01-02T00:00:00Z",
            total_raw=3,
            total_deduplicated=2,
            filtered_noise=1,
            tier1_count=2,
            tier2_count=0,
            budget=discovery.QueryBudgetReport(provider="none", monthly_limit=1000, queries_used=0, max_allowed_per_run=5),
            candidates=[
                discovery.DiscoveredCandidate(canonical_url=existing_comps[0].url, raw_url=existing_comps[0].url, domain="old.vn", discovery_tier="tier1_zero_quota", needs_crawl=True),
                discovery.DiscoveredCandidate(canonical_url=new_url, raw_url=new_url, domain="newcontest.vn", discovery_tier="tier1_zero_quota", needs_crawl=True),
            ],
        )

    async def _fake_crawl(urls: list[str]) -> list[str]:
        captured["crawled_urls"] = list(urls)
        return [new_bronze_key]

    monkeypatch.setattr(discovery, "run_discovery_pipeline", _fake_disc)
    monkeypatch.setattr(bronze_crawl, "crawl_urls_to_bronze", _fake_crawl)
    monkeypatch.setattr(
        bronze_validate,
        "audit_bronze_bucket",
        lambda _s3, _b: bronze_validate.BronzeValidationReport(
            bucket="acdp-lakehouse-test",
            audited_at_utc="2027-01-02T00:00:00Z",
            total_objects=2,
            v2_html_count=2,
            v1_legacy_count=0,
            system_count=0,
            v2_total_bytes=2048,
            v2_unique_domains=2,
            taxonomy_pass_count=2,
            non_empty_pass_count=2,
            utf8_pass_count=2,
            boundary_pass_count=2,
            provenance_pass_count=2,
            hash_integrity_pass_count=2,
            provenance_pass_rate=100.0,
            utf8_pass_rate=100.0,
            hash_integrity_pass_rate=100.0,
            boundary_pass_rate=100.0,
            taxonomy_pass_rate=100.0,
            non_empty_pass_rate=100.0,
            duplicate_content_groups={},
            downstream=bronze_validate.DownstreamTraceabilityAudit(),
            overall_status="PASS",
        ),
    )

    def _fake_silver(**kwargs: Any) -> dict[str, Any]:
        captured["only_bronze_keys"] = kwargs.get("only_bronze_keys")
        return {
            "uploaded_json_count": 1,
            "extracted_competitions": [new_comp.model_dump(mode="json")],
            "extracted_competition_keys": [new_comp.competition_key],
        }

    monkeypatch.setattr(silver_transform, "run_silver_transform", _fake_silver)

    delta_state: list[Competition] = list(existing_comps)

    def _fake_read_delta(_uri: str, version: int | None = None) -> list[Competition]:
        return list(delta_state)

    def _fake_merge_delta(_uri: str, comps: list[Competition], *, replace_all: bool = False) -> dict[str, Any]:
        captured["replace_all"] = replace_all
        captured["merged_keys"] = [c.competition_key for c in comps]
        delta_state.extend(comps)
        return {"version": 3, "inserted": len(comps), "updated": 0, "unchanged": 0, "total_rows": len(delta_state)}

    monkeypatch.setattr(delta_storage, "read_competitions_from_delta", _fake_read_delta)
    monkeypatch.setattr(delta_storage, "write_or_merge_competitions", _fake_merge_delta)
    monkeypatch.setattr(
        data_contracts,
        "validate_silver_records_pydantic",
        lambda comps: [
            data_contracts.RuleResult(
                rule_id="C01", name="ok", layer="silver", engine="pydantic",
                severity="CRITICAL", status="PASS", checked_count=len(comps),
            )
        ],
    )
    monkeypatch.setattr(
        gold_star_schema,
        "export_silver_parquet",
        lambda comps, output_dir=None, enforce_contract=True: ["s3://acdp-lakehouse-test/silver/competitions.parquet"],
    )
    monkeypatch.setattr(
        gold_star_schema,
        "build_gold_star_schema",
        lambda **kwargs: captured.__setitem__("gold_input_count", len(kwargs["competitions"])) or [],
    )
    monkeypatch.setattr(
        flow_mod,
        "compute_gold_canonical_snapshot",
        lambda **_kwargs: {
            "table_count": len(gold_star_schema.GOLD_ENTITIES),
            "overall_sha256": "c" * 64,
            "tables": {e: {"row_count": 3, "sha256": "d" * 64} for e in gold_star_schema.GOLD_ENTITIES},
        },
    )
    monkeypatch.setattr(
        gold_validate,
        "audit_gold_on_r2",
        lambda rtm_path=None: gold_validate.GoldValidationReport(
            source_label="r2://acdp-lakehouse-test/gold/",
            mode="r2_audit", passed=True, checks_total=50, checks_passed=50, checks_failed=0,
            business_questions_total=19, business_questions_passed=19, legacy_views_verified=4, elapsed_ms=90.0,
        ),
    )

    def _fake_qdrant(**kwargs: Any) -> dict[str, Any]:
        captured["qdrant_prune_orphans"] = kwargs.get("prune_orphans")
        captured["qdrant_only_keys"] = kwargs.get("only_competition_keys")
        return {"chosen_date": "2027-01-02", "docs_loaded": 1, "completed_domains": ["newcontest.vn"], "total_chunks": 3, "dry_run": False}

    monkeypatch.setattr(rag_ingest, "ingest", _fake_qdrant)

    args = flow_mod._parse_args(["--append-new", "--max-items", "1"])
    assert args.append_new is True
    assert args.max_items == 1

    res = flow_mod.medallion_lakehouse_flow.fn(
        run_discovery=True,
        run_crawl=True,
        execute_llm=True,
        ingest_qdrant=True,
        append_new=True,
        max_items=1,
        direct=True,
    )
    assert res["status"] == "COMPLETE"
    assert res["append_new"] is True
    assert res["silver_competitions"] == 3
    assert res["new_competition_keys"] == [new_comp.competition_key]
    assert captured["include_seeds"] is False
    assert captured["crawled_urls"] == [new_url]
    assert captured["only_bronze_keys"] == [new_bronze_key]
    assert captured["replace_all"] is False
    assert captured["merged_keys"] == [new_comp.competition_key]
    assert captured["gold_input_count"] == 3
    assert captured["qdrant_prune_orphans"] is False
    assert captured["qdrant_only_keys"] == {new_comp.competition_key}

    # Recover the same commit after a failed Silver export.
    captured.clear()
    monkeypatch.setattr(delta_storage, "get_delta_history", lambda uri, limit: [{"version": 3}])
    monkeypatch.setattr(delta_storage, "compare_delta_versions", lambda uri, a, b: {
        "added_keys": [new_comp.competition_key], "changed": [], "removed_keys": [],
    })
    args = flow_mod._parse_args(["--resume-delta", "3", "--ingest-qdrant"])
    resumed = flow_mod.medallion_lakehouse_flow.fn(
        resume_delta=args.resume_delta, ingest_qdrant=args.ingest_qdrant, direct=True,
    )
    assert resumed["status"] == "COMPLETE"
    assert resumed["bronze_objects"] == 0
    assert captured["gold_input_count"] == 3
    assert captured["qdrant_only_keys"] == {new_comp.competition_key}
    assert captured["qdrant_prune_orphans"] is False
    assert not {"merged_keys", "only_bronze_keys", "crawled_urls"} & captured.keys()
    with pytest.raises(ValueError, match="Refusing stale export"):
        flow_mod.medallion_lakehouse_flow.fn(resume_delta=2, direct=True)
    with pytest.raises(ValueError, match="resume-delta"):
        flow_mod.medallion_lakehouse_flow.fn(resume_delta=3, append_new=True, direct=True)


def test_filter_new_discovery_urls_future_first_diversity_and_name_dedup() -> None:
    """Pre-crawl filter drops past 2026 contests, skips name duplicates on hubs, and ranks new root domains first."""
    from acdp.v2.discovery import DiscoveredCandidate

    candidates = [
        DiscoveredCandidate(
            canonical_url="https://ntt.edu.vn/?p=110248",
            raw_url="https://ntt.edu.vn/?p=110248",
            domain="ntt.edu.vn",
            title="AI Contest 2027",
            discovery_tier="tier2_search_api",
            relevance_score=0.95,
            needs_crawl=True,
        ),
        DiscoveredCandidate(
            canonical_url="https://oldcontest.example.vn/hackathon-2026",
            raw_url="https://oldcontest.example.vn/hackathon-2026",
            domain="oldcontest.example.vn",
            title="Old Hackathon 2026",
            discovery_tier="tier2_search_api",
            relevance_score=0.99,
            needs_crawl=True,
        ),
        DiscoveredCandidate(
            canonical_url="https://ybox.vn/cuoc-thi/code-tour-2027-dang-ky-6a1234",
            raw_url="https://ybox.vn/cuoc-thi/code-tour-2027-dang-ky-6a1234",
            domain="ybox.vn",
            title="Code Tour 2027",
            discovery_tier="tier2_search_api",
            relevance_score=0.92,
            needs_crawl=True,
        ),
        DiscoveredCandidate(
            canonical_url="https://brandnew.example.vn/",
            raw_url="https://brandnew.example.vn/",
            domain="brandnew.example.vn",
            title="Brand New AI Hackathon 2027",
            discovery_tier="tier2_search_api",
            relevance_score=0.72,
            needs_crawl=True,
        ),
    ]
    urls, stats = flow_mod._filter_new_discovery_urls(
        candidates,
        existing_urls=set(),
        existing_hosts={"cntt.ntt.edu.vn"},
        existing_root_domains={"ntt.edu.vn"},
        existing_name_tokens=[("code-tour", frozenset({"code", "tour"}), 2027)],
        reference_year=2027,
        future_only=True,
        return_stats=True,
    )
    assert stats["skipped_past_year"] == 1
    assert stats["skipped_name_dup"] == 1
    assert urls == ["https://brandnew.example.vn/", "https://ntt.edu.vn/?p=110248"]
