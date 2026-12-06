"""Automated End-to-End Lineage, Run Manifest & Idempotency Tests (TASK-DQ-06)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.heavy_extras

pytest.importorskip("langchain_core")
pytest.importorskip("langchain_qdrant")

from langchain_core.documents import Document  # noqa: E402
from pydantic import ValidationError  # noqa: E402
from qdrant_client import QdrantClient  # noqa: E402

from acdp.v2 import rag_ingest  # noqa: E402
from acdp.v2 import run_manifest as rm  # noqa: E402
from acdp.v2.silver_transform import EXTRACTION_PROMPT_SHA256, SILVER_SCHEMA_SHA256  # noqa: E402


def test_e2e_two_consecutive_runs_are_100pct_idempotent() -> None:
    """Two consecutive runs on fixed fixture produce identical Gold 15 Parquets, Qdrant snapshots, and Bronze skips."""
    report, manifest_1, manifest_2 = rm.run_e2e_idempotency_check(rm.DEFAULT_DQ04_FIXTURE)
    assert report.passed is True, report.to_console_summary()
    assert report.bronze_run1_uploaded == 16
    assert report.bronze_run2_skipped_unchanged == 16
    assert report.gold_tables_total == 15
    assert report.gold_tables_matched == 15
    assert report.gold_snapshot_match is True
    assert report.gold_snapshot_sha256_run1 == report.gold_snapshot_sha256_run2
    assert report.gold_dq05_passed_run1 is True
    assert report.gold_dq05_passed_run2 is True
    assert report.qdrant_point_count_run1 == report.qdrant_point_count_run2 > 0
    assert report.qdrant_unique_ids_run2 == report.qdrant_point_count_run2
    assert report.qdrant_snapshot_match is True
    assert report.reverse_lineage_verified_count == report.reverse_lineage_total_count == 12
    assert manifest_1.run_id != manifest_2.run_id


def test_qdrant_chunk_shrinkage_leaves_zero_orphan_vectors() -> None:
    """Shrinking a document's chunk count on Run 2 deletes trailing orphan chunks under the same domain."""
    qdrant_client = QdrantClient(":memory:")
    embeddings = rm.DeterministicHashEmbeddings(dim=64)
    chunker = rag_ingest.PercentileSemanticChunker(
        embeddings=embeddings,
        breakpoint_percentile=50.0,
        min_chunk_size=120,
    )
    domain = "shrink-test.edu.vn"
    source_key = f"silver/markdown/{domain}/year=2026/month=11/day=29/1796000001.md"

    long_sentences = [
        f"Dieu khoan so {i}: Cuoc thi hoc thuat cong nghe thong tin danh cho sinh vien dai hoc nam 2026 voi tong giai thuong hap dan va lich trinh chi tiet vong loai den chung ket."
        for i in range(1, 16)
    ]
    doc_long = Document(
        page_content="\n".join(long_sentences),
        metadata={
            "domain": domain,
            "competition_name": "Shrink Test Contest 2026",
            "competition_key": "shrink_key_2026_abcd1234",
            "canonical_url": f"https://{domain}/",
            "source_url": f"https://{domain}/",
            "source_key": source_key,
            "bronze_key": f"bronze/{domain}/year=2026/month=11/day=29/1796000001.html",
        },
    )

    res1 = rag_ingest.ingest_documents_idempotent(
        docs=[doc_long],
        embeddings=embeddings,
        qdrant_client=qdrant_client,
        collection_name="shrink_col",
        expected_dim=64,
        chunker=chunker,
        quiet=True,
    )
    snap1 = rm.compute_qdrant_canonical_snapshot(qdrant_client, "shrink_col")
    assert res1["total_chunks"] > 1
    assert snap1["point_count"] == res1["total_chunks"]

    doc_short = Document(
        page_content="Dieu khoan rut gon duy nhat nam 2026 cho sinh vien.",
        metadata=dict(doc_long.metadata),
    )
    res2 = rag_ingest.ingest_documents_idempotent(
        docs=[doc_short],
        embeddings=embeddings,
        qdrant_client=qdrant_client,
        collection_name="shrink_col",
        expected_dim=64,
        chunker=chunker,
        quiet=True,
    )
    snap2 = rm.compute_qdrant_canonical_snapshot(qdrant_client, "shrink_col")
    assert res2["total_chunks"] == 1
    assert snap2["point_count"] == 1
    assert snap2["point_count"] < snap1["point_count"]


def test_bronze_content_mutation_changes_lineage_and_snapshot_hashes(tmp_path: Path) -> None:
    """Mutating a single Bronze input propagates deterministically to bronze hash, Gold hash, and Qdrant hash."""
    comps, _ = rm.load_raw_fixture_competitions(rm.DEFAULT_DQ04_FIXTURE)
    mutated_comps = [c.model_copy(deep=True) for c in comps]
    mutated_comps[0] = mutated_comps[0].model_copy(
        update={
            "total_prize_pool": "999,000,000 VND",
            "summary": f"{mutated_comps[0].summary} Cap nhat quy giai thuong dac biet 999 trieu dong.",
        }
    )

    embeddings = rm.DeterministicHashEmbeddings(dim=64)
    m_base = rm._execute_single_e2e_run(
        raw_competitions=comps,
        html_overrides=None,
        source_label="baseline",
        run_id="base_run",
        batch_id="mut_test",
        run_dir=tmp_path / "base",
        bronze_store=rm.InMemoryBronzeStore(),
        qdrant_client=QdrantClient(":memory:"),
        collection_name="col_base",
        embeddings=embeddings,
        embedding_model_name="det-64",
        embedding_dim=64,
        bronze_timestamp_base=1796000000,
        verify_dq05=False,
    )
    m_mut = rm._execute_single_e2e_run(
        raw_competitions=mutated_comps,
        html_overrides=None,
        source_label="mutated",
        run_id="mut_run",
        batch_id="mut_test",
        run_dir=tmp_path / "mut",
        bronze_store=rm.InMemoryBronzeStore(),
        qdrant_client=QdrantClient(":memory:"),
        collection_name="col_mut",
        embeddings=embeddings,
        embedding_model_name="det-64",
        embedding_dim=64,
        bronze_timestamp_base=1796000000,
        verify_dq05=False,
    )

    assert m_base.gold_snapshot_sha256 != m_mut.gold_snapshot_sha256
    assert m_base.qdrant_snapshot_sha256 != m_mut.qdrant_snapshot_sha256
    base_hashes = {r.bronze_key: r.bronze_content_hash for r in m_base.competition_lineage}
    mut_hashes = {r.bronze_key: r.bronze_content_hash for r in m_mut.competition_lineage}
    assert base_hashes != mut_hashes


def test_reverse_lineage_trace_from_gold_key_and_qdrant_point_id() -> None:
    """Both Gold competition_key and Qdrant point_id resolve back to exact Bronze hash, prompt SHA, and model."""
    _report, _m1, manifest = rm.run_e2e_idempotency_check(rm.DEFAULT_DQ04_FIXTURE)
    target = next(rec for rec in manifest.competition_lineage if rec.qdrant_point_ids)

    by_ckey = rm.trace_lineage(manifest, target.competition_key)
    assert by_ckey["found"] is True
    assert by_ckey["matches"][0]["bronze_key"] == target.bronze_key
    assert len(by_ckey["matches"][0]["bronze_content_hash"]) == 64
    assert by_ckey["matches"][0]["extraction_prompt_sha256"] == EXTRACTION_PROMPT_SHA256
    assert by_ckey["matches"][0]["silver_schema_sha256"] == SILVER_SCHEMA_SHA256

    point_id = target.qdrant_point_ids[0]
    by_pid = rm.trace_lineage(manifest, point_id)
    assert by_pid["found"] is True
    assert by_pid["matches"][0]["competition_key"] == target.competition_key
    assert "qdrant_point_id" in by_pid["matches"][0]["matched_by"]


def test_manifest_pydantic_validation_rejects_missing_provenance() -> None:
    """PipelineRunManifest strictly rejects empty/malformed SHA-256 provenance fields."""
    with pytest.raises(ValidationError):
        rm.AIProvenanceFacet(
            llm_model="gemini/gemini-3.5-flash-lite",
            extraction_prompt_sha256="not-a-valid-sha256",
            embedding_model="bge-m3",
            embedding_dim=1024,
        )

    with pytest.raises(ValidationError):
        rm.DatasetArtifactRef(
            namespace="r2://acdp-lakehouse",
            name="gold_fact",
            uri="gold/fact_competitions.parquet",
            sha256="",
        )


def test_cli_idempotency_and_trace_exit_codes(tmp_path: Path) -> None:
    """CLI --run-idempotency-e2e and --trace return exact exit codes 0 and 1."""
    report_path = tmp_path / "dq06_report.json"
    manifest_path = tmp_path / "dq06_manifest.json"
    exit_ok = rm.main(
        [
            "--run-idempotency-e2e",
            "--fixture",
            str(rm.DEFAULT_DQ04_FIXTURE),
            "--out",
            str(report_path),
            "--manifest-out",
            str(manifest_path),
        ]
    )
    assert exit_ok == 0
    assert report_path.exists()
    assert manifest_path.exists()

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    first_ckey = payload["competition_lineage"][0]["competition_key"]
    assert rm.main(["--trace", str(manifest_path), "--key", first_ckey]) == 0
    assert rm.main(["--trace", str(manifest_path), "--key", "nonexistent_key_000"]) == 1
