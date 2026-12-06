"""TASK-DQ-06: Unified Pipeline Run Manifest, Data Lineage & E2E Idempotency Engine.

Implements Functional Data Engineering (Beauchemin) + OpenLineage-inspired provenance:
1. Pydantic v2 `PipelineRunManifest` capturing run_id, git commit SHA, code/schema/contract
   versions, LLM/prompt/embedding provenance, per-stage Input/Output dataset hashes,
   TASK-DQ-05 Gold validation summary, and 1-to-1 reverse `CompetitionLineageRecord` entries.
2. Deterministic canonical snapshot hashers for Two-Tier Gold (15 Parquets, masking volatile
   wall-clock `loaded_at`) and Qdrant vector points (sorted IDs, rounded vectors, stable payload).
3. Two-run consecutive End-to-End Idempotency harness across Discovery -> Bronze -> Silver ->
   Gold -> DQ-05 -> Qdrant (`InMemoryBronzeStore` + shared persistent `QdrantClient(":memory:")`).
4. Read-only Live Cloudflare R2 + Qdrant Cloud lineage coverage auditor (Option A).
5. Reverse lineage tracer (`competition_key` or Qdrant `point_id` -> Bronze/Prompt/Model).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import duckdb
from pydantic import BaseModel, Field, field_validator
from qdrant_client import QdrantClient

from acdp.config import settings
from acdp.v2 import bronze_crawl, gold_validate

if TYPE_CHECKING:
    from langchain_core.documents import Document
    from langchain_core.embeddings import Embeddings
from acdp.v2.entity_resolution import resolve_competition_entities
from acdp.v2.gold_star_schema import (
    GOLD_ENTITIES,
    build_gold_star_schema,
    export_silver_parquet,
    load_silver_competitions_with_source,
)
from acdp.v2.schemas import Competition, normalize_canonical_url
from acdp.v2.silver_transform import (
    EXTRACTION_PROMPT_SHA256,
    LLM_PROVIDER,
    SILVER_SCHEMA_SHA256,
    html_to_clean_markdown,
)

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DQ04_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "dq04" / "multi_source_and_season_batch.json"
DEFAULT_RTM_PATH = REPO_ROOT / "docs" / "contracts" / "rtm-registry.yaml"

GOLD_SCHEMA_VERSION = "spec-0003-v2"
CONTRACT_VERSION = "dq03-v1"
MANIFEST_SCHEMA_VERSION = "1.0.0"

GOLD_VOLATILE_COLUMNS: dict[str, set[str]] = {
    "dim_competition": {"loaded_at"},
}
QDRANT_VOLATILE_METADATA_KEYS: frozenset[str] = frozenset({"last_run_id", "run_id"})
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


# ---------------------------------------------------------------------------
# Pydantic v2 Manifest & Lineage Contracts
# ---------------------------------------------------------------------------


class DatasetArtifactRef(BaseModel):
    """OpenLineage-inspired input/output dataset facet."""

    namespace: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    uri: str = Field(..., min_length=1)
    sha256: str = Field(..., min_length=64, max_length=64)
    row_count: int | None = Field(default=None, ge=0)
    bytes_size: int | None = Field(default=None, ge=0)
    schema_version: str | None = None

    @field_validator("sha256")
    @classmethod
    def _validate_sha256(cls, v: str) -> str:
        val = v.strip().lower()
        if not _HEX64_RE.match(val):
            raise ValueError(f"Expected 64-char hex sha256 digest, got: {v!r}")
        return val


class CodeAndSchemaVersions(BaseModel):
    """Code, schema, and data contract fingerprint for run reproducibility."""

    git_commit_sha: str = Field(..., min_length=1)
    pipeline_version: str = Field(default="v2", min_length=1)
    manifest_schema_version: str = Field(default=MANIFEST_SCHEMA_VERSION, min_length=1)
    silver_schema_sha256: str = Field(..., min_length=64, max_length=64)
    gold_schema_version: str = Field(default=GOLD_SCHEMA_VERSION, min_length=1)
    contract_version: str = Field(default=CONTRACT_VERSION, min_length=1)
    python_version: str = Field(..., min_length=1)

    @field_validator("silver_schema_sha256")
    @classmethod
    def _validate_schema_sha(cls, v: str) -> str:
        val = v.strip().lower()
        if not _HEX64_RE.match(val):
            raise ValueError("silver_schema_sha256 must be a valid 64-char lowercase hex digest")
        return val


class AIProvenanceFacet(BaseModel):
    """Exact LLM, prompt template, chunker, and embedding configuration."""

    llm_model: str = Field(..., min_length=1)
    extraction_prompt_sha256: str = Field(..., min_length=64, max_length=64)
    embedding_model: str = Field(..., min_length=1)
    embedding_dim: int = Field(..., gt=0)
    chunker_name: str = Field(default="PercentileSemanticChunker", min_length=1)
    chunker_breakpoint_percentile: float = Field(default=90.0, ge=0.0, le=100.0)
    chunker_min_chunk_size: int = Field(default=200, ge=1)

    @field_validator("extraction_prompt_sha256")
    @classmethod
    def _validate_prompt_sha(cls, v: str) -> str:
        val = v.strip().lower()
        if not _HEX64_RE.match(val):
            raise ValueError("extraction_prompt_sha256 must be a valid 64-char lowercase hex digest")
        return val


class StageExecutionRecord(BaseModel):
    """OpenLineage RunEvent-style stage summary with typed input/output artifacts."""

    stage_name: Literal["discovery", "bronze", "silver", "gold", "gold_validate", "qdrant"]
    status: Literal["COMPLETE", "SKIPPED", "FAIL"]
    started_at_utc: str = Field(..., min_length=1)
    finished_at_utc: str = Field(..., min_length=1)
    duration_ms: float = Field(..., ge=0.0)
    inputs: list[DatasetArtifactRef] = Field(default_factory=list)
    outputs: list[DatasetArtifactRef] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


class CompetitionLineageRecord(BaseModel):
    """End-to-end lineage map linking Gold & Qdrant artifacts back to Bronze & Prompt."""

    competition_key: str = Field(..., min_length=16)
    competition_name: str = Field(..., min_length=1)
    canonical_url: str = Field(..., min_length=1)
    discovery_source_url: str = Field(..., min_length=1)
    bronze_key: str = Field(..., min_length=1)
    bronze_content_hash: str = Field(..., min_length=64, max_length=64)
    silver_md_key: str = Field(..., min_length=1)
    silver_json_key: str = Field(..., min_length=1)
    gold_competition_sk: int = Field(..., ge=1)
    qdrant_point_ids: list[str] = Field(default_factory=list)
    extraction_prompt_sha256: str = Field(..., min_length=64, max_length=64)
    llm_model: str = Field(..., min_length=1)
    embedding_model: str = Field(..., min_length=1)
    silver_schema_sha256: str = Field(..., min_length=64, max_length=64)

    @field_validator("bronze_content_hash", "extraction_prompt_sha256", "silver_schema_sha256")
    @classmethod
    def _validate_hashes(cls, v: str) -> str:
        val = v.strip().lower()
        if not _HEX64_RE.match(val):
            raise ValueError(f"Expected 64-char hex sha256 digest, got: {v!r}")
        return val


class PipelineRunManifest(BaseModel):
    """Unified run manifest proving lineage and reproducibility across all 6 ACDP stages."""

    task_id: str = "TASK-DQ-06"
    run_id: str = Field(..., min_length=1)
    batch_id: str = Field(..., min_length=1)
    mode: str = Field(..., min_length=1)
    status: Literal["COMPLETE", "FAIL"]
    started_at_utc: str = Field(..., min_length=1)
    finished_at_utc: str = Field(..., min_length=1)
    total_duration_ms: float = Field(..., ge=0.0)
    versions: CodeAndSchemaVersions
    ai_provenance: AIProvenanceFacet
    stages: list[StageExecutionRecord] = Field(default_factory=list)
    gold_validation_summary: dict[str, Any] = Field(default_factory=dict)
    gold_snapshot_sha256: str = Field(..., min_length=64, max_length=64)
    qdrant_snapshot_sha256: str = Field(..., min_length=64, max_length=64)
    row_counts: dict[str, int] = Field(default_factory=dict)
    competition_lineage: list[CompetitionLineageRecord] = Field(default_factory=list)

    @field_validator("gold_snapshot_sha256", "qdrant_snapshot_sha256")
    @classmethod
    def _validate_snapshot_sha(cls, v: str) -> str:
        val = v.strip().lower()
        if not _HEX64_RE.match(val):
            raise ValueError("Snapshot hash must be a valid 64-char lowercase hex digest")
        return val


class IdempotencyAuditReport(BaseModel):
    """Structured comparison between two consecutive pipeline runs on fixed input."""

    task_id: str = "TASK-DQ-06"
    source_label: str
    validated_at_utc: str
    passed: bool
    run_1_id: str
    run_2_id: str
    bronze_run1_uploaded: int
    bronze_run2_skipped_unchanged: int
    gold_tables_total: int
    gold_tables_matched: int
    gold_table_diffs: list[str] = Field(default_factory=list)
    gold_snapshot_match: bool
    gold_snapshot_sha256_run1: str
    gold_snapshot_sha256_run2: str
    gold_dq05_passed_run1: bool
    gold_dq05_passed_run2: bool
    qdrant_point_count_run1: int
    qdrant_point_count_run2: int
    qdrant_unique_ids_run2: int
    qdrant_snapshot_match: bool
    qdrant_snapshot_sha256_run1: str
    qdrant_snapshot_sha256_run2: str
    reverse_lineage_verified_count: int
    reverse_lineage_total_count: int
    run1_duration_ms: float
    run2_duration_ms: float
    lineage_sample: list[CompetitionLineageRecord] = Field(default_factory=list)

    def to_console_summary(self) -> str:
        lines = [
            "=" * 94,
            f"TASK-DQ-06 E2E IDEMPOTENCY & LINEAGE VERIFICATION ({self.source_label})",
            f"Status: {'PASSED' if self.passed else 'FAILED'} | Run1={self.run1_duration_ms:.2f} ms | Run2={self.run2_duration_ms:.2f} ms",
            f"Bronze : Run1 uploaded={self.bronze_run1_uploaded} -> Run2 skipped_unchanged={self.bronze_run2_skipped_unchanged}",
            (
                f"Gold   : {self.gold_tables_matched}/{self.gold_tables_total} Parquet tables SHA-256 identical | "
                f"Match={self.gold_snapshot_match} | sha256={self.gold_snapshot_sha256_run1[:16]}... | "
                f"DQ-05(R1/R2)={self.gold_dq05_passed_run1}/{self.gold_dq05_passed_run2}"
            ),
            (
                f"Qdrant : points(R1={self.qdrant_point_count_run1}, R2={self.qdrant_point_count_run2}, "
                f"unique={self.qdrant_unique_ids_run2}) | Match={self.qdrant_snapshot_match} | "
                f"sha256={self.qdrant_snapshot_sha256_run1[:16]}..."
            ),
            f"Lineage: {self.reverse_lineage_verified_count}/{self.reverse_lineage_total_count} reverse traces verified",
            "=" * 94,
        ]
        if self.gold_table_diffs:
            lines.append(f"Gold Diffs: {self.gold_table_diffs}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Helpers: Git Commit SHA, JSON Normalization & Canonical Snapshot Hashers
# ---------------------------------------------------------------------------


def get_git_commit_sha() -> str:
    """Read current short commit SHA via read-only git rev-parse (never mutates repository)."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        sha = proc.stdout.strip()
        return sha or "unknown"
    except OSError:
        return "unknown"


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_json(payload: Any) -> str:
    return _sha256_text(json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str))


def _normalize_cell(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return str(val)
        return round(val, 6)
    if isinstance(val, list):
        return [_normalize_cell(x) for x in val]
    if isinstance(val, tuple):
        return [_normalize_cell(x) for x in val]
    if isinstance(val, dict):
        return {str(k): _normalize_cell(v) for k, v in sorted(val.items(), key=lambda kv: str(kv[0]))}
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return val


def compute_gold_canonical_snapshot(
    gold_dir: Path | None = None,
    *,
    con: duckdb.DuckDBPyConnection | None = None,
    r2_bucket: str | None = None,
) -> dict[str, Any]:
    """Compute canonical content-based SHA-256 across all 15 Gold Parquets excluding volatile timestamps."""
    own_con = con is None
    active_con = con or duckdb.connect(":memory:")
    table_hashes: dict[str, dict[str, Any]] = {}
    try:
        if own_con and r2_bucket:
            settings.configure_duckdb_r2(active_con)

        for entity in sorted(GOLD_ENTITIES):
            if r2_bucket:
                uri = f"s3://{r2_bucket}/gold/{entity}.parquet"
            elif gold_dir is not None:
                uri = str((gold_dir / f"{entity}.parquet").resolve()).replace("'", "''")
            else:
                uri = entity

            query = f"SELECT * FROM {uri}" if (gold_dir is None and not r2_bucket) else f"SELECT * FROM read_parquet('{uri}')"
            cur = active_con.execute(query)
            cols = [desc[0] for desc in cur.description]
            volatile = GOLD_VOLATILE_COLUMNS.get(entity, set())
            keep_indices = [idx for idx, col in enumerate(cols) if col not in volatile]
            kept_cols = [cols[idx] for idx in keep_indices]

            serialized_rows: list[str] = []
            for row in cur.fetchall():
                rec = {kept_cols[pos]: _normalize_cell(row[idx]) for pos, idx in enumerate(keep_indices)}
                serialized_rows.append(json.dumps(rec, sort_keys=True, ensure_ascii=False))
            serialized_rows.sort()

            table_payload = "\n".join(serialized_rows)
            table_hashes[entity] = {
                "row_count": len(serialized_rows),
                "columns_hashed": len(kept_cols),
                "volatile_excluded": sorted(volatile),
                "sha256": _sha256_text(table_payload),
            }

        overall_sha256 = _sha256_json(
            [(name, table_hashes[name]["row_count"], table_hashes[name]["sha256"]) for name in sorted(table_hashes)]
        )
        return {
            "overall_sha256": overall_sha256,
            "table_count": len(table_hashes),
            "tables": table_hashes,
        }
    finally:
        if own_con:
            active_con.close()


def _sanitize_qdrant_payload(payload: dict[str, Any], exclude_keys: set[str]) -> dict[str, Any]:
    cleaned = dict(payload)
    meta = cleaned.get("metadata")
    if isinstance(meta, dict):
        cleaned["metadata"] = {
            k: _normalize_cell(v)
            for k, v in sorted(meta.items())
            if k not in exclude_keys
        }
    return {k: _normalize_cell(v) for k, v in sorted(cleaned.items())}


def compute_qdrant_canonical_snapshot(
    qdrant_client: QdrantClient,
    collection_name: str,
    *,
    exclude_metadata_keys: set[str] | None = None,
) -> dict[str, Any]:
    """Scroll all Qdrant points and hash sorted IDs, vectors, and sanitized payloads."""
    excluded = set(QDRANT_VOLATILE_METADATA_KEYS)
    if exclude_metadata_keys:
        excluded.update(exclude_metadata_keys)

    if not qdrant_client.collection_exists(collection_name):
        empty_hash = _sha256_text("EMPTY_COLLECTION")
        return {
            "overall_sha256": empty_hash,
            "point_count": 0,
            "unique_id_count": 0,
            "domains": [],
            "point_hashes": {},
        }

    all_points: list[Any] = []
    offset: Any = None
    while True:
        batch, next_offset = qdrant_client.scroll(
            collection_name=collection_name,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=True,
        )
        all_points.extend(batch)
        if next_offset is None or not batch:
            break
        offset = next_offset

    all_points.sort(key=lambda pt: str(pt.id))
    point_hashes: dict[str, str] = {}
    domains: set[str] = set()
    for pt in all_points:
        pid = str(pt.id)
        payload = _sanitize_qdrant_payload(pt.payload or {}, excluded)
        meta = payload.get("metadata") or {}
        if isinstance(meta, dict) and meta.get("domain"):
            domains.add(str(meta["domain"]))

        raw_vec = pt.vector
        if isinstance(raw_vec, dict):
            norm_vec: Any = {
                str(k): [round(float(x), 4) for x in v] for k, v in sorted(raw_vec.items())
            }
        elif isinstance(raw_vec, list):
            norm_vec = [round(float(x), 4) for x in raw_vec]
        else:
            norm_vec = None

        point_hashes[pid] = _sha256_json({"id": pid, "payload": payload, "vector": norm_vec})

    overall_sha256 = _sha256_json([(pid, point_hashes[pid]) for pid in sorted(point_hashes)])
    return {
        "overall_sha256": overall_sha256,
        "point_count": len(all_points),
        "unique_id_count": len(point_hashes),
        "domains": sorted(domains),
        "point_hashes": point_hashes,
    }


# ---------------------------------------------------------------------------
# Deterministic Offline Components (Zero-Network Embeddings & Bronze Store)
# ---------------------------------------------------------------------------


try:
    from langchain_core.embeddings import Embeddings as _EmbeddingsBase
except ImportError:  # Allow importing run_manifest without rag-ui extra in CI Data Gate
    _EmbeddingsBase = object  # type: ignore[assignment,misc]


class DeterministicHashEmbeddings(_EmbeddingsBase):
    """Deterministic unit-normalized SHA-256 token-ngram embeddings for offline idempotency."""

    def __init__(self, dim: int = 64) -> None:
        self.dim = dim

    def _embed_single(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = re.findall(r"[\w\u00C0-\u1EF9]+", (text or "").lower())
        if not tokens:
            vec[0] = 1.0
            return vec

        for i, tok in enumerate(tokens):
            feats = [tok]
            if i + 1 < len(tokens):
                feats.append(f"{tok}_{tokens[i + 1]}")
            for feat in feats:
                digest = hashlib.sha256(feat.encode("utf-8")).digest()
                bucket = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[bucket] += sign

        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [round(v / norm, 6) for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_single(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_single(text)


class InMemoryBronzeStore:
    """In-memory simulator mirroring R2 Bronze immutable keys + content_hash idempotent skip."""

    def __init__(self) -> None:
        self.objects: dict[str, dict[str, Any]] = {}
        self.latest_by_domain: dict[str, dict[str, Any]] = {}

    def put_idempotent(
        self,
        *,
        domain: str,
        source_url: str,
        html_content: str,
        crawl_date: str,
        timestamp: int,
    ) -> dict[str, Any]:
        utf8_bytes, sha256_hex, sha256_b64 = bronze_crawl.compute_content_sha256(html_content)
        latest = self.latest_by_domain.get(domain)
        if latest and latest["content_hash"] == sha256_hex:
            return {
                "status": "skipped_unchanged",
                "bronze_key": latest["key"],
                "content_hash": sha256_hex,
                "sha256_b64": sha256_b64,
                "bytes_size": len(utf8_bytes),
            }

        year, month, day = crawl_date.split("-")
        ts = timestamp
        key = f"bronze/{domain}/year={year}/month={month}/day={day}/{ts}.html"
        while key in self.objects:
            ts += 1
            key = f"bronze/{domain}/year={year}/month={month}/day={day}/{ts}.html"

        entry = {
            "key": key,
            "domain": domain,
            "source_url": source_url,
            "html": html_content,
            "content_hash": sha256_hex,
            "sha256_b64": sha256_b64,
            "bytes_size": len(utf8_bytes),
            "timestamp": ts,
            "crawl_date": crawl_date,
        }
        self.objects[key] = entry
        self.latest_by_domain[domain] = entry
        return {
            "status": "uploaded",
            "bronze_key": key,
            "content_hash": sha256_hex,
            "sha256_b64": sha256_b64,
            "bytes_size": len(utf8_bytes),
        }


# ---------------------------------------------------------------------------
# Synthetic Raw HTML Packaging for Reproducible E2E Pipeline Execution
# ---------------------------------------------------------------------------


def _competition_to_bronze_html(comp: Competition, *, source_idx: int) -> str:
    prizes_html = "".join(
        f"<li>{p.tier}: {p.reward}</li>" for p in (comp.prizes or [])
    )
    stages_html = "".join(
        f"<li>{s.stage_name}: {s.start_date or ''} - {s.end_date or ''}</li>"
        for s in (comp.timeline_stages or [])
    )
    organizers = ", ".join(comp.organizers or [])
    return (
        f'<!-- ACDP_PAGE_BOUNDARY url="{comp.url}" -->\n'
        "<!DOCTYPE html>\n"
        '<html lang="vi"><head><meta charset="utf-8" />\n'
        f"<title>{comp.name}</title>\n"
        f'<link rel="canonical" href="{comp.url}" />\n'
        f'<meta property="og:title" content="{comp.name}" />\n'
        f'<meta property="og:description" content="{comp.summary}" />\n'
        "</head><body>\n"
        f"<main data-source-seq=\"{source_idx}\">\n"
        f"<h1>{comp.name}</h1>\n"
        f"<p>{comp.summary}</p>\n"
        f"<p>Đơn vị tổ chức: {organizers}. Hình thức: {comp.mode}. Đội thi: {comp.team_description or ''}.</p>\n"
        f"<p>Tổng giải thưởng: {comp.total_prize_pool or 'Chưa công bố'}. Hạn đăng ký: {comp.registration_deadline or 'Chưa công bố'}.</p>\n"
        f"<section><h2>Thể lệ và thử thách</h2><p>{comp.challenge_overview or comp.summary}</p></section>\n"
        f"<section><h2>Cơ cấu giải thưởng</h2><ul>{prizes_html}</ul></section>\n"
        f"<section><h2>Lịch trình cuộc thi</h2><ul>{stages_html}</ul></section>\n"
        "</main></body></html>"
    )


def _execute_single_e2e_run(
    *,
    raw_competitions: list[Competition],
    html_overrides: dict[str, str] | None,
    source_label: str,
    run_id: str,
    batch_id: str,
    run_dir: Path,
    bronze_store: InMemoryBronzeStore,
    qdrant_client: QdrantClient,
    collection_name: str,
    embeddings: Embeddings,
    embedding_model_name: str,
    embedding_dim: int,
    bronze_timestamp_base: int,
    crawl_date: str = "2026-11-29",
    verify_dq05: bool = True,
) -> PipelineRunManifest:
    t_run_start = time.perf_counter()
    run_started_utc = datetime.now(UTC).isoformat()
    stages: list[StageExecutionRecord] = []
    from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
    from langchain_core.documents import Document

    from acdp.v2 import discovery, rag_ingest

    md_generator = DefaultMarkdownGenerator(options={"ignore_images": True, "body_width": 0})
    git_sha = get_git_commit_sha()

    # --- Stage 1: Discovery ---
    t0 = time.perf_counter()
    s0 = datetime.now(UTC).isoformat()
    canon_urls = [discovery.canonicalize_url(c.url) or c.url for c in raw_competitions]
    stages.append(
        StageExecutionRecord(
            stage_name="discovery",
            status="COMPLETE",
            started_at_utc=s0,
            finished_at_utc=datetime.now(UTC).isoformat(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=[
                DatasetArtifactRef(
                    namespace="fixture",
                    name="raw_urls",
                    uri=source_label,
                    sha256=_sha256_json([c.url for c in raw_competitions]),
                    row_count=len(raw_competitions),
                )
            ],
            outputs=[
                DatasetArtifactRef(
                    namespace="acdp://discovery",
                    name="canonical_candidates",
                    uri="bronze/_discovery/latest_manifest.json",
                    sha256=_sha256_json(canon_urls),
                    row_count=len(canon_urls),
                )
            ],
            metrics={"raw_urls": len(raw_competitions), "canonical_urls": len(set(canon_urls))},
        )
    )

    # --- Stage 2: Bronze (Immutable & Content-Hash Idempotent) ---
    t0 = time.perf_counter()
    s0 = datetime.now(UTC).isoformat()
    bronze_uploaded = 0
    bronze_skipped = 0
    bronze_by_idx: list[dict[str, Any]] = []
    bronze_outputs: list[DatasetArtifactRef] = []

    for idx, comp in enumerate(raw_competitions):
        domain_base = normalize_canonical_url(comp.url, comp.name)
        from urllib.parse import urlparse

        host = (urlparse(domain_base).netloc or f"contest-{idx}.local").lower().replace("www.", "")
        domain_slot = f"{host}__{idx:02d}"
        html_text = (
            html_overrides[comp.url]
            if html_overrides and comp.url in html_overrides
            else _competition_to_bronze_html(comp, source_idx=idx)
        )
        res = bronze_store.put_idempotent(
            domain=domain_slot,
            source_url=comp.url,
            html_content=html_text,
            crawl_date=crawl_date,
            timestamp=bronze_timestamp_base + idx,
        )
        if res["status"] == "uploaded":
            bronze_uploaded += 1
        else:
            bronze_skipped += 1
        bronze_by_idx.append({"domain_slot": domain_slot, "host": host, "html": html_text, **res})
        bronze_outputs.append(
            DatasetArtifactRef(
                namespace="r2://acdp-lakehouse/bronze",
                name=domain_slot,
                uri=res["bronze_key"],
                sha256=res["content_hash"],
                row_count=1,
                bytes_size=res["bytes_size"],
            )
        )

    stages.append(
        StageExecutionRecord(
            stage_name="bronze",
            status="COMPLETE",
            started_at_utc=s0,
            finished_at_utc=datetime.now(UTC).isoformat(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=stages[-1].outputs,
            outputs=bronze_outputs,
            metrics={"uploaded": bronze_uploaded, "skipped_unchanged": bronze_skipped, "total_sources": len(raw_competitions)},
        )
    )

    # --- Stage 3: Silver (Clean Markdown + Entity Resolution + Contract Gate + Silver Parquet) ---
    t0 = time.perf_counter()
    s0 = datetime.now(UTC).isoformat()
    silver_dir = run_dir / "silver"
    gold_dir = run_dir / "gold"

    # Resolve entities deterministically while retaining winning source metadata per competition_key
    resolved_comps, er_report = resolve_competition_entities(
        raw_competitions,
        source_label=source_label,
        drop_without_official_site=False,
    )
    export_silver_parquet(resolved_comps, output_dir=silver_dir, enforce_contract=True)

    # Pair each raw item with its bronze metadata and collapse by resolved competition_key
    raw_by_comp_key: dict[str, list[tuple[Competition, dict[str, Any]]]] = {}
    for comp, b_info in zip(raw_competitions, bronze_by_idx, strict=True):
        ckey = comp.competition_key
        raw_by_comp_key.setdefault(ckey, []).append((comp, b_info))

    resolved_docs: list[Document] = []
    lineage_seed_by_ckey: dict[str, dict[str, Any]] = {}
    bronze_hashes_by_source_key: dict[str, str] = {}

    for comp in resolved_comps:
        ckey = comp.competition_key
        candidates = raw_by_comp_key.get(ckey) or []
        if not candidates:
            # Find candidate sharing canonical_url or name when ER merged onto official domain
            canon_target = normalize_canonical_url(comp.url, comp.name)
            for orig_comp, b_info in zip(raw_competitions, bronze_by_idx, strict=True):
                if normalize_canonical_url(orig_comp.url, orig_comp.name) == canon_target or orig_comp.name == comp.name:
                    candidates.append((orig_comp, b_info))
        if not candidates:
            candidates = [(comp, bronze_by_idx[0])]

        winning_orig, win_bronze = candidates[0]
        from urllib.parse import urlparse

        win_host = (urlparse(normalize_canonical_url(comp.url, comp.name)).netloc or win_bronze["host"]).lower().replace("www.", "")
        clean_md = html_to_clean_markdown([(comp.url, win_bronze["html"])], md_generator=md_generator)
        if not clean_md:
            clean_md = f"# {comp.name}\n\n{comp.summary}"

        year, month, day = crawl_date.split("-")
        # Use stable timestamp parsed from bronze_key so Silver keys match across re-runs
        bronze_ts = Path(win_bronze["bronze_key"]).stem
        silver_md_key = f"silver/markdown/{win_host}/year={year}/month={month}/day={day}/{bronze_ts}.md"
        silver_json_key = f"silver/extractions/{win_host}/year={year}/month={month}/day={day}/{bronze_ts}.json"
        bronze_hashes_by_source_key[silver_md_key] = win_bronze["content_hash"]

        lineage_seed_by_ckey[ckey] = {
            "competition_key": ckey,
            "competition_name": comp.name,
            "canonical_url": normalize_canonical_url(comp.url, comp.name),
            "discovery_source_url": winning_orig.url,
            "bronze_key": win_bronze["bronze_key"],
            "bronze_content_hash": win_bronze["content_hash"],
            "silver_md_key": silver_md_key,
            "silver_json_key": silver_json_key,
        }
        resolved_docs.append(
            Document(
                page_content=clean_md,
                metadata={
                    "domain": win_host,
                    "competition_key": ckey,
                    "competition_name": comp.name,
                    "source_url": comp.url,
                    "canonical_url": normalize_canonical_url(comp.url, comp.name),
                    "source_key": silver_md_key,
                    "bronze_key": win_bronze["bronze_key"],
                    "bronze_content_hash": win_bronze["content_hash"],
                    "crawl_date": crawl_date,
                    "crawl_timestamp": int(bronze_ts),
                    "layer": "silver",
                    "gold_enriched": False,
                },
            )
        )

    silver_snap_hash = _sha256_json([c.model_dump(mode="json") for c in resolved_comps])
    stages.append(
        StageExecutionRecord(
            stage_name="silver",
            status="COMPLETE",
            started_at_utc=s0,
            finished_at_utc=datetime.now(UTC).isoformat(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=bronze_outputs,
            outputs=[
                DatasetArtifactRef(
                    namespace="local://silver",
                    name="silver_competitions",
                    uri=str(silver_dir / "competitions.parquet"),
                    sha256=silver_snap_hash,
                    row_count=len(resolved_comps),
                    schema_version=SILVER_SCHEMA_SHA256[:12],
                )
            ],
            metrics={
                "input_raw": len(raw_competitions),
                "resolved_entities": len(resolved_comps),
                "clusters_merged": er_report.clusters_merged if hasattr(er_report, "clusters_merged") else 0,
            },
        )
    )

    # --- Stage 4: Gold Star Schema Build (15 Parquets) ---
    t0 = time.perf_counter()
    s0 = datetime.now(UTC).isoformat()
    build_gold_star_schema(
        db_path=None,
        competitions=resolved_comps,
        source_batch_file=source_label,
        gold_dir=gold_dir,
        sync_r2=False,
        enforce_contract=True,
        run_id=run_id,
    )
    gold_snap = compute_gold_canonical_snapshot(gold_dir)
    gold_outputs = [
        DatasetArtifactRef(
            namespace="local://gold",
            name=entity,
            uri=str(gold_dir / f"{entity}.parquet"),
            sha256=gold_snap["tables"][entity]["sha256"],
            row_count=gold_snap["tables"][entity]["row_count"],
            schema_version=GOLD_SCHEMA_VERSION,
        )
        for entity in sorted(GOLD_ENTITIES)
    ]
    stages.append(
        StageExecutionRecord(
            stage_name="gold",
            status="COMPLETE",
            started_at_utc=s0,
            finished_at_utc=datetime.now(UTC).isoformat(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=stages[-1].outputs,
            outputs=gold_outputs,
            metrics={
                "gold_tables": gold_snap["table_count"],
                "gold_snapshot_sha256": gold_snap["overall_sha256"],
            },
        )
    )

    # --- Stage 5: Gold Validation Gate (TASK-DQ-05) ---
    t0 = time.perf_counter()
    s0 = datetime.now(UTC).isoformat()
    if verify_dq05:
        dq05_report = gold_validate.audit_local_parquet_dirs(
            silver_dir,
            gold_dir,
            source_label=source_label,
            mode="dq06_e2e_gate",
            rtm_path=DEFAULT_RTM_PATH,
        )
        dq05_summary = {
            "passed": dq05_report.passed,
            "checks_passed": dq05_report.checks_passed,
            "checks_total": dq05_report.checks_total,
            "business_questions_passed": dq05_report.business_questions_passed,
            "business_questions_total": dq05_report.business_questions_total,
            "legacy_views_verified": dq05_report.legacy_views_verified,
            "elapsed_ms": dq05_report.elapsed_ms,
        }
        dq05_status: Literal["COMPLETE", "SKIPPED", "FAIL"] = "COMPLETE" if dq05_report.passed else "FAIL"
    else:
        dq05_summary = {
            "passed": True,
            "checks_passed": 0,
            "checks_total": 0,
            "business_questions_passed": 0,
            "business_questions_total": 0,
            "skipped": True,
        }
        dq05_status = "SKIPPED"

    stages.append(
        StageExecutionRecord(
            stage_name="gold_validate",
            status=dq05_status,
            started_at_utc=s0,
            finished_at_utc=datetime.now(UTC).isoformat(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=gold_outputs,
            outputs=[],
            metrics=dq05_summary,
        )
    )

    # --- Stage 6: Dual-Layer Qdrant RAG Ingestion (Idempotent UUIDv5 Upsert) ---
    t0 = time.perf_counter()
    s0 = datetime.now(UTC).isoformat()

    # Load Gold mart_competition_explorer to enrich documents via the same production helper
    import pyarrow.parquet as pq

    explorer_table = pq.read_table(gold_dir / "mart_competition_explorer.parquet")
    gold_by_url: dict[str, dict[str, Any]] = {}
    gold_by_domain: dict[str, dict[str, Any]] = {}
    gold_by_ckey: dict[str, dict[str, Any]] = {}
    sk_by_ckey: dict[str, int] = {}
    for row in explorer_table.to_pylist():
        ckey = str(row.get("competition_key") or "")
        sk_by_ckey[ckey] = int(row.get("competition_sk") or 0)
        canon = normalize_canonical_url(row.get("canonical_url"), row.get("name") or "")
        rec = {
            "competition_key": ckey,
            "competition_name": str(row.get("name") or ""),
            "canonical_url": canon,
            "domain_groups": list(row.get("domain_groups") or []),
            "domain_slugs": list(row.get("domain_slugs") or []),
            "mode_canonical": str(row.get("mode_canonical") or "Unknown"),
            "is_free": bool(row.get("is_free", False)),
            "total_prize_vnd": int(row.get("total_prize_vnd") or 0),
            "has_scholarship": bool(row.get("has_scholarship", False)),
            "registration_status": str(row.get("registration_status") or "unknown"),
            "registration_deadline_raw": row.get("registration_deadline_raw"),
            "team_size_min": row.get("team_size_min"),
            "team_size_max": row.get("team_size_max"),
            "team_profile": str(row.get("team_profile") or "Unspecified"),
        }
        if ckey:
            gold_by_ckey[ckey] = rec
        if canon:
            gold_by_url[canon] = rec
            from urllib.parse import urlparse

            h = urlparse(canon).netloc.lower()
            if h and h not in gold_by_domain:
                gold_by_domain[h] = rec

    enriched_docs = [
        rag_ingest.enrich_document_with_gold_metadata(d, gold_by_url, gold_by_domain, gold_by_ckey=gold_by_ckey)
        for d in resolved_docs
    ]
    lineage_context = {
        "prompt_sha256": EXTRACTION_PROMPT_SHA256,
        "llm_model": LLM_PROVIDER,
        "embedding_model": embedding_model_name,
        "silver_schema_sha256": SILVER_SCHEMA_SHA256,
        "gold_schema_version": GOLD_SCHEMA_VERSION,
        "bronze_hashes_by_source_key": bronze_hashes_by_source_key,
    }
    qdrant_res = rag_ingest.ingest_documents_idempotent(
        docs=enriched_docs,
        embeddings=embeddings,
        qdrant_client=qdrant_client,
        collection_name=collection_name,
        expected_dim=embedding_dim,
        lineage_context=lineage_context,
        quiet=True,
    )
    qdrant_snap = compute_qdrant_canonical_snapshot(qdrant_client, collection_name)
    stages.append(
        StageExecutionRecord(
            stage_name="qdrant",
            status="COMPLETE",
            started_at_utc=s0,
            finished_at_utc=datetime.now(UTC).isoformat(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=[gold_outputs[0], stages[2].outputs[0]],
            outputs=[
                DatasetArtifactRef(
                    namespace="qdrant://memory",
                    name=collection_name,
                    uri=f"qdrant://memory/{collection_name}",
                    sha256=qdrant_snap["overall_sha256"],
                    row_count=qdrant_snap["point_count"],
                )
            ],
            metrics={
                "chunks_upserted": qdrant_res["total_chunks"],
                "point_count": qdrant_snap["point_count"],
                "unique_id_count": qdrant_snap["unique_id_count"],
            },
        )
    )

    # Assemble 1-to-1 CompetitionLineageRecord entries
    points_by_ckey = qdrant_res["point_ids_by_competition_key"]
    comp_lineage: list[CompetitionLineageRecord] = []
    for ckey, seed in sorted(lineage_seed_by_ckey.items(), key=lambda kv: sk_by_ckey.get(kv[0], 999999)):
        comp_lineage.append(
            CompetitionLineageRecord(
                **seed,
                gold_competition_sk=sk_by_ckey[ckey],
                qdrant_point_ids=list(points_by_ckey.get(ckey, [])),
                extraction_prompt_sha256=EXTRACTION_PROMPT_SHA256,
                llm_model=LLM_PROVIDER,
                embedding_model=embedding_model_name,
                silver_schema_sha256=SILVER_SCHEMA_SHA256,
            )
        )

    row_counts = {
        "discovery_candidates": len(canon_urls),
        "bronze_objects_total": len(bronze_store.objects),
        "silver_competitions": len(resolved_comps),
        **{name: int(info["row_count"]) for name, info in gold_snap["tables"].items()},
        "qdrant_points": int(qdrant_snap["point_count"]),
    }

    overall_ok = bool(dq05_summary.get("passed", True))
    return PipelineRunManifest(
        run_id=run_id,
        batch_id=batch_id,
        mode="e2e_idempotency_simulation",
        status="COMPLETE" if overall_ok else "FAIL",
        started_at_utc=run_started_utc,
        finished_at_utc=datetime.now(UTC).isoformat(),
        total_duration_ms=round((time.perf_counter() - t_run_start) * 1000, 3),
        versions=CodeAndSchemaVersions(
            git_commit_sha=git_sha,
            silver_schema_sha256=SILVER_SCHEMA_SHA256,
            python_version=platform.python_version(),
        ),
        ai_provenance=AIProvenanceFacet(
            llm_model=LLM_PROVIDER,
            extraction_prompt_sha256=EXTRACTION_PROMPT_SHA256,
            embedding_model=embedding_model_name,
            embedding_dim=embedding_dim,
        ),
        stages=stages,
        gold_validation_summary=dq05_summary,
        gold_snapshot_sha256=gold_snap["overall_sha256"],
        qdrant_snapshot_sha256=qdrant_snap["overall_sha256"],
        row_counts=row_counts,
        competition_lineage=comp_lineage,
    )


def load_raw_fixture_competitions(fixture_path: Path) -> tuple[list[Competition], str]:
    """Load raw un-deduplicated Silver fixture records from a JSON file or directory."""
    if fixture_path.is_dir():
        return load_silver_competitions_with_source(fixture_path)
    if not fixture_path.exists():
        raise FileNotFoundError(f"Fixture file does not exist: {fixture_path}")
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    raw_items: list[dict[str, Any]] = []
    if isinstance(payload, dict) and isinstance(payload.get("competitions"), list):
        raw_items = list(payload["competitions"])
    elif isinstance(payload, dict) and isinstance(payload.get("results"), list):
        for res in payload["results"]:
            if isinstance(res, dict) and isinstance(res.get("competitions"), list):
                raw_items.extend(res["competitions"])
    elif isinstance(payload, list):
        raw_items = list(payload)
    comps = [Competition.model_validate(item) for item in raw_items]
    if not comps:
        raise RuntimeError(f"No valid Competition records parsed from fixture: {fixture_path}")
    return comps, fixture_path.name


def run_e2e_idempotency_check(
    fixture_path: Path = DEFAULT_DQ04_FIXTURE,
    *,
    embedding_dim: int = 64,
    html_overrides_run2: dict[str, str] | None = None,
) -> tuple[IdempotencyAuditReport, PipelineRunManifest, PipelineRunManifest]:
    """Execute 2 consecutive E2E runs on identical input and assert bit-level Gold & Qdrant idempotency."""
    comps, source_label = load_raw_fixture_competitions(fixture_path)
    bronze_store = InMemoryBronzeStore()
    qdrant_client = QdrantClient(":memory:")
    embeddings = DeterministicHashEmbeddings(dim=embedding_dim)
    collection_name = "acdp_dq06_idempotency"
    embedding_model_name = f"deterministic-sha256-offline-{embedding_dim}d"
    batch_id = f"batch_{fixture_path.stem}"
    ts_base = 1796000000

    with tempfile.TemporaryDirectory(prefix="dq06_e2e_") as tmp:
        root = Path(tmp)
        manifest_1 = _execute_single_e2e_run(
            raw_competitions=comps,
            html_overrides=None,
            source_label=source_label,
            run_id=f"{batch_id}_run1",
            batch_id=batch_id,
            run_dir=root / "run1",
            bronze_store=bronze_store,
            qdrant_client=qdrant_client,
            collection_name=collection_name,
            embeddings=embeddings,
            embedding_model_name=embedding_model_name,
            embedding_dim=embedding_dim,
            bronze_timestamp_base=ts_base,
            verify_dq05=True,
        )
        # Enforce slight clock progression before Run 2 to prove volatile loaded_at masking works
        time.sleep(0.01)
        manifest_2 = _execute_single_e2e_run(
            raw_competitions=comps,
            html_overrides=html_overrides_run2,
            source_label=source_label,
            run_id=f"{batch_id}_run2",
            batch_id=batch_id,
            run_dir=root / "run2",
            bronze_store=bronze_store,
            qdrant_client=qdrant_client,
            collection_name=collection_name,
            embeddings=embeddings,
            embedding_model_name=embedding_model_name,
            embedding_dim=embedding_dim,
            bronze_timestamp_base=ts_base,
            verify_dq05=True,
        )

    gold_stage_1 = next(s for s in manifest_1.stages if s.stage_name == "gold")
    gold_stage_2 = next(s for s in manifest_2.stages if s.stage_name == "gold")
    out1 = {o.name: o for o in gold_stage_1.outputs}
    out2 = {o.name: o for o in gold_stage_2.outputs}

    gold_diffs: list[str] = []
    matched_tables = 0
    for name in sorted(GOLD_ENTITIES):
        if out1[name].sha256 == out2[name].sha256 and out1[name].row_count == out2[name].row_count:
            matched_tables += 1
        else:
            gold_diffs.append(
                f"{name}: r1=({out1[name].row_count},{out1[name].sha256[:12]}) != r2=({out2[name].row_count},{out2[name].sha256[:12]})"
            )

    bronze_1 = next(s for s in manifest_1.stages if s.stage_name == "bronze").metrics
    bronze_2 = next(s for s in manifest_2.stages if s.stage_name == "bronze").metrics
    q_snap_1 = next(s for s in manifest_1.stages if s.stage_name == "qdrant").metrics
    q_snap_2 = next(s for s in manifest_2.stages if s.stage_name == "qdrant").metrics

    # Verify reverse lineage works for every record
    verified_traces = 0
    for rec in manifest_2.competition_lineage:
        tr = trace_lineage(manifest_2, rec.competition_key)
        if tr["found"] and tr["matches"][0]["bronze_content_hash"] == rec.bronze_content_hash:
            verified_traces += 1

    gold_match = manifest_1.gold_snapshot_sha256 == manifest_2.gold_snapshot_sha256 and not gold_diffs
    qdrant_match = (
        manifest_1.qdrant_snapshot_sha256 == manifest_2.qdrant_snapshot_sha256
        and q_snap_1["point_count"] == q_snap_2["point_count"] > 0
        and q_snap_2["unique_id_count"] == q_snap_2["point_count"]
    )
    dq05_1 = bool(manifest_1.gold_validation_summary.get("passed"))
    dq05_2 = bool(manifest_2.gold_validation_summary.get("passed"))

    all_passed = (
        gold_match
        and qdrant_match
        and dq05_1
        and dq05_2
        and bronze_1["uploaded"] == len(comps)
        and bronze_2["skipped_unchanged"] == len(comps)
        and verified_traces == len(manifest_2.competition_lineage)
    )

    report = IdempotencyAuditReport(
        source_label=source_label,
        validated_at_utc=datetime.now(UTC).isoformat(),
        passed=all_passed,
        run_1_id=manifest_1.run_id,
        run_2_id=manifest_2.run_id,
        bronze_run1_uploaded=int(bronze_1["uploaded"]),
        bronze_run2_skipped_unchanged=int(bronze_2["skipped_unchanged"]),
        gold_tables_total=len(GOLD_ENTITIES),
        gold_tables_matched=matched_tables,
        gold_table_diffs=gold_diffs,
        gold_snapshot_match=gold_match,
        gold_snapshot_sha256_run1=manifest_1.gold_snapshot_sha256,
        gold_snapshot_sha256_run2=manifest_2.gold_snapshot_sha256,
        gold_dq05_passed_run1=dq05_1,
        gold_dq05_passed_run2=dq05_2,
        qdrant_point_count_run1=int(q_snap_1["point_count"]),
        qdrant_point_count_run2=int(q_snap_2["point_count"]),
        qdrant_unique_ids_run2=int(q_snap_2["unique_id_count"]),
        qdrant_snapshot_match=qdrant_match,
        qdrant_snapshot_sha256_run1=manifest_1.qdrant_snapshot_sha256,
        qdrant_snapshot_sha256_run2=manifest_2.qdrant_snapshot_sha256,
        reverse_lineage_verified_count=verified_traces,
        reverse_lineage_total_count=len(manifest_2.competition_lineage),
        run1_duration_ms=manifest_1.total_duration_ms,
        run2_duration_ms=manifest_2.total_duration_ms,
        lineage_sample=manifest_2.competition_lineage[:5],
    )
    return report, manifest_1, manifest_2


# ---------------------------------------------------------------------------
# Reverse Lineage Tracer
# ---------------------------------------------------------------------------


def trace_lineage(manifest: PipelineRunManifest, query: str) -> dict[str, Any]:
    """Trace backward from Gold competition_key, name, or Qdrant point_id to Bronze/Prompt/Model."""
    q = (query or "").strip().lower()
    if not q:
        return {"query": query, "found": False, "match_count": 0, "matches": []}

    matches: list[dict[str, Any]] = []
    for rec in manifest.competition_lineage:
        matched_by: list[str] = []
        if rec.competition_key.lower() == q:
            matched_by.append("competition_key")
        if q in rec.competition_name.lower():
            matched_by.append("competition_name")
        if any(pid.lower() == q for pid in rec.qdrant_point_ids):
            matched_by.append("qdrant_point_id")
        if matched_by:
            matches.append(
                {
                    "matched_by": matched_by,
                    "run_id": manifest.run_id,
                    "git_commit_sha": manifest.versions.git_commit_sha,
                    "gold_snapshot_sha256": manifest.gold_snapshot_sha256,
                    "qdrant_snapshot_sha256": manifest.qdrant_snapshot_sha256,
                    **rec.model_dump(mode="json"),
                }
            )
    return {
        "query": query,
        "found": len(matches) > 0,
        "match_count": len(matches),
        "matches": matches,
    }


# ---------------------------------------------------------------------------
# Read-Only Live Cloudflare R2 + Qdrant Cloud Lineage Coverage Audit
# ---------------------------------------------------------------------------


def audit_live_r2_and_qdrant_lineage() -> dict[str, Any]:
    """Perform read-only lineage & hash coverage audit across live R2 and Qdrant Cloud (Option A)."""
    if not settings.bucket_name:
        raise RuntimeError("BUCKET_NAME is required in .env for Cloudflare R2 audit.")
    s3 = settings.create_r2_client()
    bucket = settings.bucket_name
    paginator = s3.get_paginator("list_objects_v2")

    bronze_keys: list[str] = []
    bronze_with_content_hash = 0
    for page in paginator.paginate(Bucket=bucket, Prefix="bronze/"):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if key.endswith(".html") and obj.get("Size", 0) > 0:
                bronze_keys.append(key)
                head = s3.head_object(Bucket=bucket, Key=key)
                meta = head.get("Metadata") or {}
                if meta.get("content_hash"):
                    bronze_with_content_hash += 1

    silver_md_count = 0
    silver_json_count = 0
    silver_with_prompt_sha = 0
    for page in paginator.paginate(Bucket=bucket, Prefix="silver/"):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if key.startswith("silver/markdown/") and key.endswith(".md") and obj.get("Size", 0) > 0:
                silver_md_count += 1
            elif key.startswith("silver/extractions/") and key.endswith(".json") and obj.get("Size", 0) > 0:
                silver_json_count += 1
                raw = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8", errors="replace")
                try:
                    payload = json.loads(raw)
                    meta = payload.get("_metadata") or {}
                    if meta.get("prompt_sha256"):
                        silver_with_prompt_sha += 1
                except json.JSONDecodeError:
                    continue

    gold_snap = compute_gold_canonical_snapshot(r2_bucket=bucket)

    qdrant_audit: dict[str, Any] = {"status": "skipped"}
    try:
        qc = QdrantClient(url=settings.get_qdrant_url(), api_key=settings.get_qdrant_api_key(), timeout=20)
        col_name = settings.get_qdrant_collection()
        info = qc.get_collection(col_name)
        pts, _ = qc.scroll(collection_name=col_name, limit=100, with_payload=True, with_vectors=False)
        lineage_fields = ("source_key", "bronze_key", "canonical_url", "competition_key", "bronze_content_hash", "prompt_sha256")
        field_coverage = {f: 0 for f in lineage_fields}
        for pt in pts:
            meta = (pt.payload or {}).get("metadata") or {}
            for f in lineage_fields:
                if meta.get(f):
                    field_coverage[f] += 1
        qdrant_audit = {
            "status": "ok",
            "collection": col_name,
            "points_count": int(getattr(info, "points_count", 0) or 0),
            "sampled_points": len(pts),
            "field_coverage_in_sample": field_coverage,
        }
    except Exception as exc:
        qdrant_audit = {"status": "error", "error": str(exc)}

    return {
        "task_id": "TASK-DQ-06",
        "mode": "r2_and_qdrant_read_only",
        "audited_at_utc": datetime.now(UTC).isoformat(),
        "r2_bucket": bucket,
        "git_commit_sha": get_git_commit_sha(),
        "current_code_versions": {
            "extraction_prompt_sha256": EXTRACTION_PROMPT_SHA256,
            "silver_schema_sha256": SILVER_SCHEMA_SHA256,
            "gold_schema_version": GOLD_SCHEMA_VERSION,
            "contract_version": CONTRACT_VERSION,
        },
        "bronze": {
            "html_objects": len(bronze_keys),
            "with_content_hash_metadata": bronze_with_content_hash,
        },
        "silver": {
            "markdown_objects": silver_md_count,
            "extraction_json_objects": silver_json_count,
            "extraction_json_with_prompt_sha256": silver_with_prompt_sha,
        },
        "gold": {
            "table_count": gold_snap["table_count"],
            "gold_snapshot_sha256": gold_snap["overall_sha256"],
            "tables": {k: {"row_count": v["row_count"], "sha256": v["sha256"]} for k, v in gold_snap["tables"].items()},
        },
        "qdrant_cloud": qdrant_audit,
    }


# ---------------------------------------------------------------------------
# Scaling Benchmark (10 -> 500 Competitions)
# ---------------------------------------------------------------------------


def run_manifest_scaling_benchmark(
    scales: tuple[int, ...] = (10, 24, 100, 500),
    *,
    embedding_dim: int = 64,
) -> dict[str, Any]:
    """Benchmark Gold snapshot hashing, Qdrant 2x idempotent upsert, and manifest overhead."""
    base_comps, _ = load_raw_fixture_competitions(DEFAULT_DQ04_FIXTURE)
    results: list[dict[str, Any]] = []

    for scale in scales:
        synth: list[Competition] = []
        for idx in range(scale):
            src = base_comps[idx % len(base_comps)]
            domain = f"https://scale-{idx:04d}.example.edu.vn/"
            synth.append(
                src.model_copy(
                    update={
                        "name": f"{src.name} Scale {idx:04d} 2026",
                        "url": domain,
                        "organizers": [f"Organizer {idx:04d}"],
                        "prizes": src.prizes[:1],
                        "timeline_stages": src.timeline_stages[:1],
                    }
                )
            )

        bronze_store = InMemoryBronzeStore()
        qdrant_client = QdrantClient(":memory:")
        embeddings = DeterministicHashEmbeddings(dim=embedding_dim)
        with tempfile.TemporaryDirectory(prefix=f"dq06_bench_{scale}_") as tmp:
            root = Path(tmp)
            t1 = time.perf_counter()
            m1 = _execute_single_e2e_run(
                raw_competitions=synth,
                html_overrides=None,
                source_label=f"synthetic_{scale}",
                run_id=f"bench_{scale}_r1",
                batch_id=f"bench_{scale}",
                run_dir=root / "r1",
                bronze_store=bronze_store,
                qdrant_client=qdrant_client,
                collection_name=f"bench_{scale}",
                embeddings=embeddings,
                embedding_model_name=f"deterministic-{embedding_dim}d",
                embedding_dim=embedding_dim,
                bronze_timestamp_base=1797000000,
                verify_dq05=False,
            )
            r1_ms = (time.perf_counter() - t1) * 1000

            t2 = time.perf_counter()
            m2 = _execute_single_e2e_run(
                raw_competitions=synth,
                html_overrides=None,
                source_label=f"synthetic_{scale}",
                run_id=f"bench_{scale}_r2",
                batch_id=f"bench_{scale}",
                run_dir=root / "r2",
                bronze_store=bronze_store,
                qdrant_client=qdrant_client,
                collection_name=f"bench_{scale}",
                embeddings=embeddings,
                embedding_model_name=f"deterministic-{embedding_dim}d",
                embedding_dim=embedding_dim,
                bronze_timestamp_base=1797000000,
                verify_dq05=False,
            )
            r2_ms = (time.perf_counter() - t2) * 1000

            t_snap = time.perf_counter()
            _ = compute_gold_canonical_snapshot(root / "r2" / "gold")
            gold_snap_ms = (time.perf_counter() - t_snap) * 1000

            t_manifest = time.perf_counter()
            manifest_bytes = len(m2.model_dump_json().encode("utf-8"))
            manifest_ser_ms = (time.perf_counter() - t_manifest) * 1000

        b2 = next(s for s in m2.stages if s.stage_name == "bronze").metrics
        results.append(
            {
                "competitions": scale,
                "run1_ms": round(r1_ms, 2),
                "run2_ms": round(r2_ms, 2),
                "gold_snapshot_hash_ms": round(gold_snap_ms, 2),
                "manifest_serialize_ms": round(manifest_ser_ms, 2),
                "manifest_bytes": manifest_bytes,
                "bronze_run2_skipped": int(b2["skipped_unchanged"]),
                "gold_hash_match": m1.gold_snapshot_sha256 == m2.gold_snapshot_sha256,
                "qdrant_hash_match": m1.qdrant_snapshot_sha256 == m2.qdrant_snapshot_sha256,
                "qdrant_points": int(m2.row_counts["qdrant_points"]),
            }
        )

    return {
        "task_id": "TASK-DQ-06",
        "benchmarked_at_utc": datetime.now(UTC).isoformat(),
        "results": results,
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ACDP v2 Run Manifest, Lineage & Idempotency CLI (TASK-DQ-06)")
    parser.add_argument("--run-idempotency-e2e", action="store_true", help="Run 2 consecutive E2E runs on fixture & compare")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_DQ04_FIXTURE, help="Input Silver fixture JSON path")
    parser.add_argument("--audit-r2-lineage", action="store_true", help="Audit live R2 + Qdrant Cloud lineage coverage (read-only)")
    parser.add_argument("--benchmark", action="store_true", help="Benchmark manifest & snapshot overhead from 10 to 500 competitions")
    parser.add_argument("--trace", type=Path, default=None, help="Path to a PipelineRunManifest JSON file to inspect")
    parser.add_argument("--key", type=str, default=None, help="competition_key, name, or qdrant_point_id to trace")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output report path")
    parser.add_argument("--manifest-out", type=Path, default=None, help="Optional output path for Run 2 PipelineRunManifest JSON")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.trace:
        manifest = PipelineRunManifest.model_validate_json(args.trace.read_text(encoding="utf-8"))
        trace_res = trace_lineage(manifest, args.key or "")
        print(json.dumps(trace_res, indent=2, ensure_ascii=False))
        return 0 if trace_res["found"] else 1

    if args.run_idempotency_e2e:
        report, _m1, m2 = run_e2e_idempotency_check(args.fixture)
        print(report.to_console_summary())
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
            print(f">> [DQ-06 REPORT SAVED] -> {args.out}")
        if args.manifest_out:
            args.manifest_out.parent.mkdir(parents=True, exist_ok=True)
            args.manifest_out.write_text(m2.model_dump_json(indent=2), encoding="utf-8")
            print(f">> [DQ-06 MANIFEST SAVED] -> {args.manifest_out}")
        return 0 if report.passed else 1

    if args.audit_r2_lineage:
        audit = audit_live_r2_and_qdrant_lineage()
        print(json.dumps(audit, indent=2, ensure_ascii=False))
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f">> [DQ-06 R2 LINEAGE AUDIT SAVED] -> {args.out}")
        return 0

    if args.benchmark:
        bench = run_manifest_scaling_benchmark()
        print("=" * 102)
        print("TASK-DQ-06 LINEAGE MANIFEST & IDEMPOTENCY SCALING BENCHMARK (10 -> 500 COMPETITIONS)")
        print("-" * 102)
        print(f"{'Scale':>6} | {'Run1(ms)':>9} | {'Run2(ms)':>9} | {'Snap(ms)':>9} | {'Ser(ms)':>8} | {'Bytes':>8} | {'GoldEq':>6} | {'QdrantEq':>8}")
        print("-" * 102)
        for row in bench["results"]:
            print(
                f"{row['competitions']:>6} | {row['run1_ms']:>9.2f} | {row['run2_ms']:>9.2f} | "
                f"{row['gold_snapshot_hash_ms']:>9.2f} | {row['manifest_serialize_ms']:>8.2f} | "
                f"{row['manifest_bytes']:>8} | {str(row['gold_hash_match']):>6} | {str(row['qdrant_hash_match']):>8}"
            )
        print("=" * 102)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f">> [DQ-06 BENCHMARK SAVED] -> {args.out}")
        return 0 if all(r["gold_hash_match"] and r["qdrant_hash_match"] for r in bench["results"]) else 1

    print("Use --run-idempotency-e2e, --audit-r2-lineage, --benchmark, or --trace <manifest> --key <key>.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
