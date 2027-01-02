"""TASK-OPS-05: Prefect 3.x Medallion Lakehouse Orchestration Flow (ACDP v2).

Orchestrates the 5-task ACDP v2 DAG strictly on Cloudflare R2 (`DIR-021`) with an
offline fixture `--dry-run` mode for zero-cost verification and CI gating:
1. Task 1 (`task_discovery_and_bronze`): 3-tier URL discovery + raw HTML Bronze crawl/audit.
2. Task 2 (`task_silver_hybrid_and_odcs`): Hybrid Silver extraction + ER + ODCS quality gate.
3. Task 3 (`task_build_gold_and_validate`): Two-Tier Gold Star Schema + TASK-DQ-05 integrity gate.
4. Task 4 (`task_ingest_qdrant_v2`): Dual-Layer Qdrant RAG upsert (UUIDv5 idempotent).
5. Task 5 (`task_emit_run_manifest`): OpenLineage-inspired `PipelineRunManifest` on R2 `manifests/`.

Preserves legacy v1 flow (`src/acdp/flows/medallion_pipeline.py`) intact per DIR-022.

Lineage:
- Nguyen Van Quang Duy (``@QuangDuyReal``) contributed the R2-oriented v1
  orchestration refactor in commit ``9cce59a``.
- The v2 Prefect 3 DAG, strict quality gates, dry-run fixtures, and run manifest
  were implemented by Do Kien Hung. See
  ``docs/academic/PHAN_CONG_DONG_GOP_QUANG_DUY_V1_V2.md``.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import os
import platform
import sys
import tempfile
import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import pyarrow.parquet as pq
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from langchain_core.documents import Document
from prefect import flow, task
from prefect.settings import (
    PREFECT_API_URL,
    PREFECT_SERVER_ALLOW_EPHEMERAL_MODE,
    temporary_settings,
)
from qdrant_client import QdrantClient

from acdp.config import settings
from acdp.v2 import (
    bronze_crawl,
    bronze_validate,
    data_contracts,
    discovery,
    gold_star_schema,
    gold_validate,
    rag_ingest,
    silver_transform,
)
from acdp.v2.data_contracts import DataContractViolationError
from acdp.v2.entity_resolution import resolve_competition_entities
from acdp.v2.run_manifest import (
    CONTRACT_VERSION,
    DEFAULT_DQ04_FIXTURE,
    DEFAULT_RTM_PATH,
    GOLD_SCHEMA_VERSION,
    AIProvenanceFacet,
    CodeAndSchemaVersions,
    CompetitionLineageRecord,
    DatasetArtifactRef,
    DeterministicHashEmbeddings,
    InMemoryBronzeStore,
    PipelineRunManifest,
    StageExecutionRecord,
    _competition_to_bronze_html,
    _sha256_json,
    compute_gold_canonical_snapshot,
    compute_qdrant_canonical_snapshot,
    get_git_commit_sha,
    load_raw_fixture_competitions,
)
from acdp.v2.schemas import Competition, fold_vietnamese, normalize_canonical_url, normalize_competition_name
from acdp.v2.silver_transform import (
    EXTRACTION_PROMPT_SHA256,
    LLM_PROVIDER,
    SILVER_SCHEMA_SHA256,
    html_to_clean_markdown,
)

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

R2_MANIFEST_PREFIX = "manifests"
R2_MANIFEST_LATEST_KEY = f"{R2_MANIFEST_PREFIX}/latest_run_manifest.json"
SKIPPED_QDRANT_SHA256 = hashlib.sha256(b"qdrant:skipped").hexdigest()
DEFAULT_DRY_RUN_CRAWL_DATE = "2026-11-29"
DEFAULT_DRY_RUN_TS_BASE = 1796000000


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _call_task(task_obj: Any, direct: bool, *args: Any, **kwargs: Any) -> Any:
    """Invoke a Prefect @task through the engine or directly via .fn in --direct mode."""
    runner = task_obj.fn if direct and hasattr(task_obj, "fn") else task_obj
    return runner(*args, **kwargs)


def _is_prefect_api_reachable(api_url: str, timeout_s: float = 1.0) -> bool:
    """Return True when a dedicated Prefect API server responds cleanly."""
    if not api_url:
        return False
    health_url = f"{api_url.rstrip('/')}/health"
    try:
        resp = httpx.get(health_url, timeout=timeout_s)
        return resp.status_code < 500
    except Exception:  # noqa: BLE001 - Any network/connection error triggers ephemeral fallback
        return False


def _upload_manifest_to_r2(
    s3_client: Any,
    bucket_name: str,
    manifest: PipelineRunManifest,
) -> tuple[str, str]:
    """Persist PipelineRunManifest JSON to partitioned R2 snapshot and latest pointer."""
    now = datetime.now(UTC)
    snapshot_key = (
        f"{R2_MANIFEST_PREFIX}/year={now.year:04d}/month={now.month:02d}/day={now.day:02d}/{manifest.run_id}.json"
    )
    payload_bytes = manifest.model_dump_json(indent=2).encode("utf-8")
    meta = {
        "layer": "ops",
        "run_id": manifest.run_id,
        "pipeline_version": "v2",
        "status": manifest.status,
    }
    for key in (R2_MANIFEST_LATEST_KEY, snapshot_key):
        s3_client.put_object(
            Bucket=bucket_name,
            Key=key,
            Body=payload_bytes,
            ContentType="application/json; charset=utf-8",
            Metadata=meta,
        )
    return R2_MANIFEST_LATEST_KEY, snapshot_key


def _load_gold_explorer_maps(
    gold_dir: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, int]]:
    """Load Gold mart_competition_explorer.parquet lookup maps for RAG enrichment and lineage."""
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
            host = urlparse(canon).netloc.lower()
            if host and host not in gold_by_domain:
                gold_by_domain[host] = rec
    return gold_by_url, gold_by_domain, gold_by_ckey, sk_by_ckey


def _build_dry_run_discovery_and_bronze(
    *,
    fixture_path: Path | None,
    max_items: int,
) -> dict[str, Any]:
    resolved_fixture = fixture_path or DEFAULT_DQ04_FIXTURE
    raw_comps, source_label = load_raw_fixture_competitions(resolved_fixture)
    if max_items > 0:
        raw_comps = raw_comps[:max_items]

    t_disc = time.perf_counter()
    s_disc = _utc_now_iso()
    canon_urls = [discovery.canonicalize_url(c.url) or c.url for c in raw_comps]
    discovery_stage = StageExecutionRecord(
        stage_name="discovery",
        status="COMPLETE",
        started_at_utc=s_disc,
        finished_at_utc=_utc_now_iso(),
        duration_ms=round((time.perf_counter() - t_disc) * 1000, 3),
        inputs=[
            DatasetArtifactRef(
                namespace="fixture",
                name="raw_urls",
                uri=source_label,
                sha256=_sha256_json([c.url for c in raw_comps]),
                row_count=len(raw_comps),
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
        metrics={"mode": "dry_run", "raw_urls": len(raw_comps), "canonical_urls": len(set(canon_urls))},
    )

    t_brz = time.perf_counter()
    s_brz = _utc_now_iso()
    bronze_store = InMemoryBronzeStore()
    bronze_records: list[dict[str, Any]] = []
    bronze_outputs: list[DatasetArtifactRef] = []

    for idx, comp in enumerate(raw_comps):
        canon = normalize_canonical_url(comp.url, comp.name)
        host = (urlparse(canon).netloc or f"contest-{idx}.local").lower().replace("www.", "")
        domain_slot = f"{host}__{idx:02d}"
        html_text = _competition_to_bronze_html(comp, source_idx=idx)
        put_res = bronze_store.put_idempotent(
            domain=domain_slot,
            source_url=comp.url,
            html_content=html_text,
            crawl_date=DEFAULT_DRY_RUN_CRAWL_DATE,
            timestamp=DEFAULT_DRY_RUN_TS_BASE + idx,
        )
        bronze_records.append(
            {
                "domain_slot": domain_slot,
                "host": host,
                "source_url": comp.url,
                "canonical_url": canon,
                "html": html_text,
                "crawl_date": DEFAULT_DRY_RUN_CRAWL_DATE,
                "crawl_timestamp": DEFAULT_DRY_RUN_TS_BASE + idx,
                **put_res,
            }
        )
        bronze_outputs.append(
            DatasetArtifactRef(
                namespace="memory://bronze",
                name=domain_slot,
                uri=put_res["bronze_key"],
                sha256=put_res["content_hash"],
                row_count=1,
                bytes_size=put_res["bytes_size"],
            )
        )

    bronze_stage = StageExecutionRecord(
        stage_name="bronze",
        status="COMPLETE",
        started_at_utc=s_brz,
        finished_at_utc=_utc_now_iso(),
        duration_ms=round((time.perf_counter() - t_brz) * 1000, 3),
        inputs=discovery_stage.outputs,
        outputs=bronze_outputs,
        metrics={
            "mode": "dry_run",
            "uploaded": len(bronze_records),
            "total_sources": len(raw_comps),
        },
    )
    print(f">> [TASK 1: DRY-RUN] Discovery={len(canon_urls)} URLs | Bronze HTML={len(bronze_records)} objects.")
    return {
        "mode": "dry_run",
        "source_label": source_label,
        "bronze_count": len(bronze_records),
        "raw_competitions": [c.model_dump(mode="json") for c in raw_comps],
        "bronze_records": bronze_records,
        "discovery_stage": discovery_stage.model_dump(mode="json"),
        "bronze_stage": bronze_stage.model_dump(mode="json"),
    }


def _load_existing_competition_identities(
    s3_client: Any,
    bucket: str,
) -> tuple[set[str], set[str], set[str], list[tuple[str, frozenset[str], int | None]]]:
    """Collect existing URLs, hosts, root domains, and normalized name tokens from Delta + Bronze."""
    existing_urls: set[str] = set()
    existing_hosts: set[str] = set()
    existing_root_domains: set[str] = set()
    existing_name_tokens: list[tuple[str, frozenset[str], int | None]] = []

    def _add_url(raw_url: str | None) -> None:
        if not raw_url:
            return
        canon = discovery.canonicalize_url(str(raw_url)) or str(raw_url).strip().rstrip("/")
        if not canon:
            return
        existing_urls.add(canon)
        host = urlparse(canon).netloc.lower().removeprefix("www.")
        if host and not discovery.is_true_contest_hub(canon):
            existing_hosts.add(host)
            root = discovery.extract_root_domain(host)
            if root:
                existing_root_domains.add(root)

    try:
        from acdp.v2 import delta_storage

        delta_uri = delta_storage.default_silver_delta_uri()
        for comp in delta_storage.read_competitions_from_delta(delta_uri):
            _add_url(comp.url)
            _add_url(comp.source_url)
            for merged_url in comp.merged_source_urls:
                _add_url(merged_url)
            full_norm, core_slug = normalize_competition_name(comp.name)
            toks = frozenset(t for t in (core_slug.replace("-", " ").split() or full_norm.split()) if len(t) >= 2)
            if toks:
                existing_name_tokens.append((core_slug, toks, comp.season_year))
    except Exception as exc:  # noqa: BLE001 - Missing Delta table falls back to Bronze scan only
        print(f">> [STEP 1/6] Note: Unable to read existing Delta table ({exc}); scanning Bronze only.")

    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix="bronze/"):
            for obj in page.get("Contents", []):
                key = str(obj.get("Key") or "")
                parts = key.split("/")
                if len(parts) < 3:
                    continue
                domain_folder = parts[1].strip().lower().removeprefix("www.")
                if not domain_folder or domain_folder.startswith("_"):
                    continue
                if not discovery.is_true_contest_hub(domain_folder):
                    existing_hosts.add(domain_folder)
                    root = discovery.extract_root_domain(domain_folder)
                    if root:
                        existing_root_domains.add(root)
    except Exception as exc:  # noqa: BLE001 - Non-fatal if Bronze listing fails in mocked/partial runs
        print(f">> [STEP 1/6] Note: Unable to scan Bronze domains ({exc}).")

    return existing_urls, existing_hosts, existing_root_domains, existing_name_tokens


_PRE_CRAWL_STOPWORDS = frozenset(
    {
        "cuoc", "thi", "hoi", "nam", "toan", "quoc", "cho", "tai", "cua", "va", "do",
        "mien", "phi", "tham", "du", "vnd", "co", "nhan", "tong", "giai", "thuong",
        "to", "chuc", "truong", "dai", "hoc", "sinh", "vien", "khoa", "tin", "tuc",
        "thong", "bao", "khoi", "dong", "phat", "hoat", "the", "le", "tu", "qua",
    }
)


def _token_dice(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    return (2.0 * len(a & b)) / (len(a) + len(b))


def _matches_existing_name(
    canon_url: str,
    title: str,
    existing_name_tokens: list[tuple[str, frozenset[str], int | None]],
    cand_years: list[int],
) -> bool:
    if not existing_name_tokens:
        return False
    title_folded = fold_vietnamese(title)
    title_toks = frozenset(t for t in title_folded.split() if len(t) >= 2 and t not in _PRE_CRAWL_STOPWORDS)
    path_folded = fold_vietnamese(urlparse(canon_url).path)
    path_toks = frozenset(t for t in path_folded.split() if len(t) >= 2 and t not in _PRE_CRAWL_STOPWORDS)
    combined_toks = title_toks | path_toks
    if len(combined_toks) < 2:
        return False
    cand_year = max(cand_years) if cand_years else None
    for _, ex_toks, ex_year in existing_name_tokens:
        if cand_year is not None and ex_year is not None and cand_year != ex_year:
            continue
        clean_ex = frozenset(t for t in ex_toks if t not in _PRE_CRAWL_STOPWORDS and not t.isdigit())
        if len(clean_ex) < 2:
            continue
        if (title_toks and _token_dice(title_toks, clean_ex) >= 0.72) or (
            path_toks and _token_dice(path_toks, clean_ex) >= 0.72
        ) or (
            _token_dice(combined_toks, clean_ex) >= 0.72
        ) or (
            len(clean_ex) >= 2 and clean_ex.issubset(title_toks)
        ):
            return True
    return False


def _filter_new_discovery_urls(
    candidates: list[Any],
    existing_urls: set[str],
    existing_hosts: set[str],
    *,
    existing_root_domains: set[str] | None = None,
    existing_name_tokens: list[tuple[str, frozenset[str], int | None]] | None = None,
    reference_year: int | None = None,
    future_only: bool = False,
    return_stats: bool = False,
) -> Any:
    """Filter noise, existing URLs/hosts/names, and past contests; rank future & new root domains first."""
    ref_year = reference_year if reference_year is not None else datetime.now(UTC).year
    roots_known = existing_root_domains or set()
    names_known = existing_name_tokens or []

    ranked_new: list[tuple[tuple[int, int, int, float], str]] = []
    seen: set[str] = set()
    skipped_existing = 0
    skipped_past = 0
    skipped_noise = 0
    skipped_name = 0

    for cand in candidates:
        if not getattr(cand, "needs_crawl", True):
            continue
        raw_target = getattr(cand, "canonical_url", "") or getattr(cand, "raw_url", "")
        title = str(getattr(cand, "title", "") or "")
        snippet = str(getattr(cand, "snippet", "") or "")
        score = float(getattr(cand, "relevance_score", 0.0) or 0.0)
        canon = discovery.canonicalize_url(raw_target) or str(raw_target).strip().rstrip("/")
        if not canon or canon in seen:
            continue
        seen.add(canon)

        if discovery.is_noise_url(canon, title, snippet):
            skipped_noise += 1
            continue

        host = urlparse(canon).netloc.lower().removeprefix("www.")
        root = discovery.extract_root_domain(host)
        is_hub = discovery.is_true_contest_hub(canon)
        if canon in existing_urls or (not is_hub and host in existing_hosts):
            skipped_existing += 1
            continue

        url_years = discovery.extract_candidate_years(canon)
        title_years = discovery.extract_candidate_years("", title)
        cand_years = url_years or title_years or discovery.extract_candidate_years(canon, title, snippet)
        if _matches_existing_name(canon, title, names_known, cand_years):
            skipped_name += 1
            continue

        if cand_years and max(cand_years) < ref_year:
            if future_only:
                skipped_past += 1
                continue
            year_rank = 2
        elif cand_years and max(cand_years) >= ref_year:
            year_rank = 0
        else:
            year_rank = 1

        is_known_root = 1 if (not is_hub and root in roots_known) else 0
        is_hub_post = 1 if is_hub else 0
        sort_key = (is_known_root, year_rank, is_hub_post, -score)
        ranked_new.append((sort_key, canon))

    ranked_new.sort(key=lambda item: item[0])
    new_urls = [url for _, url in ranked_new]
    total_skipped = skipped_existing + skipped_name + skipped_past + skipped_noise
    if return_stats:
        return new_urls, {
            "skipped_existing": skipped_existing,
            "skipped_name_dup": skipped_name,
            "skipped_past_year": skipped_past,
            "skipped_noise": skipped_noise,
            "brand_new": len(new_urls),
        }
    return new_urls, total_skipped


@task(name="1. Discovery & Bronze", retries=2, retry_delay_seconds=5)
def task_discovery_and_bronze(
    *,
    resume_delta: int | None = None,
    run_discovery: bool = False,
    run_crawl: bool = False,
    append_new: bool = False,
    allow_past: bool = False,
    explicit_urls: list[str] | None = None,
    discovery_max_queries: int | None = None,
    discovery_limit: int = 80,
    target_date: str | None = None,
    max_items: int = 0,
    dry_run: bool = False,
    fixture_path: Path | None = None,
) -> dict[str, Any]:
    """Task 1: Run 3-tier discovery + raw HTML Bronze crawl/audit (or offline fixture simulation)."""
    if resume_delta is not None:
        now = _utc_now_iso()
        return {
            "mode": "live_r2", "bronze_count": 0, "resume_delta": resume_delta,
            **{
                f"{name}_stage": StageExecutionRecord(
                    stage_name=name, status="SKIPPED", started_at_utc=now, finished_at_utc=now,
                    duration_ms=0, metrics={"resume_delta": resume_delta},
                ).model_dump(mode="json")
                for name in ("discovery", "bronze")
            },
        }
    _ = target_date  # Discovery/Bronze always inspects latest R2 snapshots; target_date filters Silver+
    if dry_run:
        return _build_dry_run_discovery_and_bronze(fixture_path=fixture_path, max_items=max_items)

    if not settings.bucket_name:
        raise RuntimeError("BUCKET_NAME is required in .env for Cloudflare R2 pipeline execution.")

    bucket = settings.bucket_name
    s3_client = settings.create_r2_client()
    cleaned_explicit = [
        discovery.canonicalize_url(u) or u.strip().rstrip("/")
        for u in (explicit_urls or [])
        if str(u).strip()
    ]

    # Stage 1: Discovery
    t_disc = time.perf_counter()
    s_disc = _utc_now_iso()
    discovered_urls: list[str] = []
    skipped_existing = 0
    if cleaned_explicit:
        discovered_urls = list(dict.fromkeys(cleaned_explicit))
        print(f"\n>> [STEP 1/6 — DISCOVERY] Explicit --urls provided ({len(discovered_urls)} URL): {discovered_urls}")
        discovery_stage = StageExecutionRecord(
            stage_name="discovery",
            status="COMPLETE",
            started_at_utc=s_disc,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t_disc) * 1000, 3),
            outputs=[
                DatasetArtifactRef(
                    namespace="cli://urls",
                    name="explicit_urls",
                    uri="cli://--urls",
                    sha256=_sha256_json(discovered_urls),
                    row_count=len(discovered_urls),
                )
            ],
            metrics={
                "mode": "explicit_urls",
                "crawl_candidates": len(discovered_urls),
            },
        )
    elif run_discovery or append_new:
        print(
            f"\n>> [STEP 1/6 — DISCOVERY] Running 3-tier discovery "
            f"(include_seeds={not append_new}, append_new={append_new})..."
        )
        disc_manifest = asyncio.run(
            discovery.run_discovery_pipeline(
                tier1_only=False,
                include_seeds=not append_new,
                check_http=append_new,
                max_queries=discovery_max_queries,
                limit=discovery_limit,
                dry_run=False,
            )
        )
        if append_new:
            existing_urls, existing_hosts, existing_roots, existing_names = _load_existing_competition_identities(
                s3_client,
                bucket,
            )
            discovered_urls, stats = _filter_new_discovery_urls(
                disc_manifest.candidates,
                existing_urls,
                existing_hosts,
                existing_root_domains=existing_roots,
                existing_name_tokens=existing_names,
                future_only=not allow_past,
                return_stats=True,
            )
            skipped_existing = stats["skipped_existing"] + stats["skipped_name_dup"]
            print(
                f">> [STEP 1/6 — DISCOVERY] raw={disc_manifest.total_raw} | "
                f"deduped={disc_manifest.total_deduplicated} | "
                f"skipped_existing={stats['skipped_existing']} | "
                f"skipped_name_dup={stats['skipped_name_dup']} | "
                f"skipped_past_year={stats['skipped_past_year']} | "
                f"skipped_noise={stats['skipped_noise']} | "
                f"brand_new_future={stats['brand_new']}"
            )
            for idx_u, cand_u in enumerate(discovered_urls[:10], 1):
                root = discovery.extract_root_domain(cand_u)
                yrs = discovery.extract_candidate_years(cand_u)
                dom_tag = "existing_root" if root in existing_roots else "new_domain"
                print(f"   {idx_u}. [NEW|{dom_tag}|years={yrs or 'unknown'}] {cand_u}")
        else:
            discovered_urls = [c.canonical_url for c in disc_manifest.candidates if c.needs_crawl]
        discovery_stage = StageExecutionRecord(
            stage_name="discovery",
            status="COMPLETE",
            started_at_utc=s_disc,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t_disc) * 1000, 3),
            outputs=[
                DatasetArtifactRef(
                    namespace=f"r2://{bucket}",
                    name="discovery_manifest",
                    uri=f"s3://{bucket}/{discovery.R2_DISCOVERY_LATEST_KEY}",
                    sha256=_sha256_json(discovered_urls),
                    row_count=len(discovered_urls),
                )
            ],
            metrics={
                "total_raw": disc_manifest.total_raw,
                "total_deduplicated": disc_manifest.total_deduplicated,
                "skipped_existing": skipped_existing,
                "crawl_candidates": len(discovered_urls),
            },
        )
    else:
        discovery_stage = StageExecutionRecord(
            stage_name="discovery",
            status="SKIPPED",
            started_at_utc=s_disc,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t_disc) * 1000, 3),
            metrics={"reason": "run_discovery=False"},
        )

    # Stage 2: Bronze Crawl (optional) + Bronze Validation Gate (DQ-01)
    t_brz = time.perf_counter()
    s_brz = _utc_now_iso()
    uploaded_keys: list[str] = []
    crawl_targets: list[str] = []
    should_crawl = run_crawl or append_new or bool(cleaned_explicit)
    if should_crawl:
        if append_new or cleaned_explicit:
            crawl_targets = list(discovered_urls)
            cap = max_items if max_items > 0 else (len(cleaned_explicit) if cleaned_explicit else 1)
            if cap > 0:
                crawl_targets = crawl_targets[:cap]
        else:
            crawl_targets = discovered_urls or list(bronze_crawl.DEFAULT_URLS)
            if max_items > 0:
                crawl_targets = crawl_targets[:max_items]

        if crawl_targets:
            print(f"\n>> [STEP 2/6 — BRONZE] Crawling {len(crawl_targets)} URL(s): {crawl_targets}")
            uploaded_keys = asyncio.run(bronze_crawl.crawl_urls_to_bronze(crawl_targets))
            print(f">> [STEP 2/6 — BRONZE] Uploaded {len(uploaded_keys)} new HTML object(s): {uploaded_keys}")
        else:
            print("\n>> [STEP 2/6 — BRONZE] No brand-new URL candidates found; skipping crawl (existing data preserved).")

    bronze_audit = bronze_validate.audit_bronze_bucket(s3_client, bucket)
    if bronze_audit.v2_html_count == 0:
        raise RuntimeError(
            f"No v2 raw HTML objects found in s3://{bucket}/bronze/. "
            "Run with --run-crawl or execute `uv run python -m acdp.v2.bronze_crawl` first."
        )

    audit_dict = asdict(bronze_audit)
    bronze_stage = StageExecutionRecord(
        stage_name="bronze",
        status="COMPLETE",
        started_at_utc=s_brz,
        finished_at_utc=_utc_now_iso(),
        duration_ms=round((time.perf_counter() - t_brz) * 1000, 3),
        inputs=discovery_stage.outputs,
        outputs=[
            DatasetArtifactRef(
                namespace=f"r2://{bucket}",
                name="bronze_v2_html",
                uri=f"s3://{bucket}/bronze/",
                sha256=_sha256_json(
                    {
                        "v2_html_count": bronze_audit.v2_html_count,
                        "v2_total_bytes": bronze_audit.v2_total_bytes,
                        "provenance_pass_rate": bronze_audit.provenance_pass_rate,
                    }
                ),
                row_count=bronze_audit.v2_html_count,
                bytes_size=bronze_audit.v2_total_bytes,
            )
        ],
        metrics={
            "crawled_uploaded": len(uploaded_keys),
            "selected_new_urls": crawl_targets,
            "v2_html_count": bronze_audit.v2_html_count,
            "v2_unique_domains": bronze_audit.v2_unique_domains,
            "provenance_pass_rate": bronze_audit.provenance_pass_rate,
            "overall_status": bronze_audit.overall_status,
        },
    )
    print(
        f">> [TASK 1: LIVE R2] Bronze verified: {bronze_audit.v2_html_count} v2 HTML objects "
        f"({bronze_audit.v2_unique_domains} domains, status={bronze_audit.overall_status})."
    )
    return {
        "mode": "live_r2",
        "source_label": f"r2://{bucket}/bronze/",
        "bronze_count": bronze_audit.v2_html_count,
        "uploaded_keys": uploaded_keys,
        "selected_new_urls": crawl_targets,
        "discovery_stage": discovery_stage.model_dump(mode="json"),
        "bronze_stage": bronze_stage.model_dump(mode="json"),
        "bronze_audit": audit_dict,
    }


@task(name="2. Silver Hybrid & ODCS", retries=1, retry_delay_seconds=5)
def task_silver_hybrid_and_odcs(
    bronze_payload: dict[str, Any],
    *,
    execute_llm: bool = False,
    append_new: bool = False,
    strict_gate: bool = True,
    target_date: str | None = None,
    max_items: int = 0,
    run_id: str = "",
    work_dir: str | None = None,
) -> dict[str, Any]:
    """Task 2: Run Silver v2 Hybrid/ER, enforce ODCS quality gate, and export Silver Parquet."""
    t0 = time.perf_counter()
    s0 = _utc_now_iso()
    mode = bronze_payload["mode"]

    if mode == "dry_run":
        if not work_dir:
            raise RuntimeError("work_dir is required for dry_run Silver stage.")
        silver_dir = Path(work_dir) / "silver"
        raw_comps = [Competition.model_validate(item) for item in bronze_payload["raw_competitions"]]
        bronze_records = list(bronze_payload["bronze_records"])
        md_generator = DefaultMarkdownGenerator(options={"ignore_images": True, "body_width": 0})

        resolved_comps, er_report = resolve_competition_entities(
            raw_comps,
            source_label=bronze_payload["source_label"],
            drop_without_official_site=False,
        )
        # Enforce ODCS + Silver Parquet gate (fail-fast circuit breaker on CRITICAL violations)
        silver_paths = gold_star_schema.export_silver_parquet(
            resolved_comps,
            output_dir=silver_dir,
            enforce_contract=strict_gate,
        )
        delta_metrics: dict[str, Any] = {}
        try:
            from acdp.v2 import delta_storage

            delta_uri = str(Path(work_dir) / "silver_delta")
            dres = delta_storage.write_or_merge_competitions(delta_uri, resolved_comps)
            delta_metrics = {
                "delta_uri": delta_uri,
                "delta_version": dres["version"],
                "delta_inserted": dres["inserted"],
                "delta_updated": dres["updated"],
                "delta_unchanged": dres["unchanged"],
            }
        except RuntimeError:
            delta_metrics = {"delta_skipped": "deltalake_not_installed"}

        raw_by_ckey: dict[str, list[tuple[Competition, dict[str, Any]]]] = {}
        for orig_comp, b_info in zip(raw_comps, bronze_records, strict=True):
            raw_by_ckey.setdefault(orig_comp.competition_key, []).append((orig_comp, b_info))

        rag_docs: list[dict[str, Any]] = []
        lineage_seeds: dict[str, dict[str, Any]] = {}
        bronze_hashes_by_source_key: dict[str, str] = {}

        for comp in resolved_comps:
            ckey = comp.competition_key
            candidates = raw_by_ckey.get(ckey) or []
            if not candidates:
                canon_target = normalize_canonical_url(comp.url, comp.name)
                for orig_comp, b_info in zip(raw_comps, bronze_records, strict=True):
                    if normalize_canonical_url(orig_comp.url, orig_comp.name) == canon_target or orig_comp.name == comp.name:
                        candidates.append((orig_comp, b_info))
            if not candidates:
                candidates = [(comp, bronze_records[0])]

            winning_orig, win_bronze = candidates[0]
            canon_url = normalize_canonical_url(comp.url, comp.name)
            win_host = (urlparse(canon_url).netloc or win_bronze["host"]).lower().replace("www.", "")
            clean_md = html_to_clean_markdown([(comp.url, win_bronze["html"])], md_generator=md_generator)
            if not clean_md:
                clean_md = f"# {comp.name}\n\n{comp.summary}"

            year, month, day = DEFAULT_DRY_RUN_CRAWL_DATE.split("-")
            bronze_ts = Path(win_bronze["bronze_key"]).stem
            silver_md_key = f"silver/markdown/{win_host}/year={year}/month={month}/day={day}/{bronze_ts}.md"
            silver_json_key = f"silver/extractions/{win_host}/year={year}/month={month}/day={day}/{bronze_ts}.json"
            bronze_hashes_by_source_key[silver_md_key] = win_bronze["content_hash"]

            lineage_seeds[ckey] = {
                "competition_key": ckey,
                "competition_name": comp.name,
                "canonical_url": canon_url,
                "discovery_source_url": winning_orig.url,
                "bronze_key": win_bronze["bronze_key"],
                "bronze_content_hash": win_bronze["content_hash"],
                "silver_md_key": silver_md_key,
                "silver_json_key": silver_json_key,
            }
            rag_docs.append(
                {
                    "page_content": clean_md,
                    "metadata": {
                        "domain": win_host,
                        "competition_key": ckey,
                        "competition_name": comp.name,
                        "source_url": comp.url,
                        "canonical_url": canon_url,
                        "source_key": silver_md_key,
                        "bronze_key": win_bronze["bronze_key"],
                        "bronze_content_hash": win_bronze["content_hash"],
                        "crawl_date": DEFAULT_DRY_RUN_CRAWL_DATE,
                        "crawl_timestamp": int(bronze_ts),
                        "layer": "silver",
                        "gold_enriched": False,
                    },
                }
            )

        silver_hash = _sha256_json([c.model_dump(mode="json") for c in resolved_comps])
        silver_stage = StageExecutionRecord(
            stage_name="silver",
            status="COMPLETE",
            started_at_utc=s0,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=[DatasetArtifactRef.model_validate(x) for x in bronze_payload["bronze_stage"]["outputs"]],
            outputs=[
                DatasetArtifactRef(
                    namespace="local://silver",
                    name="silver_competitions",
                    uri=str(silver_dir / "competitions.parquet"),
                    sha256=silver_hash,
                    row_count=len(resolved_comps),
                    schema_version=SILVER_SCHEMA_SHA256[:12],
                )
            ],
            metrics={
                "mode": "dry_run",
                "input_raw": len(raw_comps),
                "resolved_entities": len(resolved_comps),
                "merged_duplicates": er_report.merged_duplicates_count,
                "silver_parquet_files": len(silver_paths),
                **delta_metrics,
            },
        )
        print(
            f">> [TASK 2: DRY-RUN] Silver resolved {len(raw_comps)} -> {len(resolved_comps)} entities "
            f"(ODCS gate passed, {len(silver_paths)} Parquets)."
        )
        return {
            "mode": "dry_run",
            "source_label": bronze_payload["source_label"],
            "silver_count": len(resolved_comps),
            "competitions": [c.model_dump(mode="json") for c in resolved_comps],
            "rag_docs": rag_docs,
            "lineage_seeds": lineage_seeds,
            "bronze_hashes_by_source_key": bronze_hashes_by_source_key,
            "silver_dir": str(silver_dir),
            "silver_delta_uri": delta_metrics.get("delta_uri"),
            "silver_delta_version": delta_metrics.get("delta_version"),
            "silver_stage": silver_stage.model_dump(mode="json"),
        }

    # Live R2 execution path
    print("\n>> [STEP 3/6 — SILVER HYBRID + ER + ODCS + DELTA MERGE] Starting Silver layer...")
    llm_summary: dict[str, Any] | None = None
    new_competition_keys: list[str] = []
    delta_metrics: dict[str, Any] = {}

    version = bronze_payload.get("resume_delta")
    if version is not None:
        from acdp.v2 import delta_storage

        delta_uri = delta_storage.default_silver_delta_uri()
        latest = delta_storage.get_delta_history(delta_uri, limit=1)[0]["version"]
        if latest != version:
            raise ValueError(f"Expected Delta v{version}, found v{latest}. Refusing stale export.")
        competitions = delta_storage.read_competitions_from_delta(delta_uri, version=version)
        if not competitions:
            raise ValueError("Cannot resume an empty Delta snapshot")
        if version == 0:
            new_competition_keys = [c.competition_key for c in competitions]
        else:
            diff = delta_storage.compare_delta_versions(delta_uri, version - 1, version)
            if diff["removed_keys"]:
                raise ValueError("Resume supports additive Delta commits only")
            new_competition_keys = sorted(set(diff["added_keys"]) | {c["competition_key"] for c in diff["changed"]})
        source_label = f"delta:{delta_uri}@{version}"
        delta_metrics = {"delta_uri": delta_uri, "delta_version": version, "resumed": True}
        print(f">> Resuming Delta v{version}: {len(competitions)} rows, {len(new_competition_keys)} changed")
        silver_uris = gold_star_schema.export_silver_parquet(
            competitions, output_dir=None, enforce_contract=strict_gate,
        )
    elif append_new:
        uploaded_keys = list(bronze_payload.get("uploaded_keys") or [])
        new_comps: list[Competition] = []
        if execute_llm and uploaded_keys:
            print(f">> [STEP 3/6] Extracting ONLY newly crawled Bronze key(s): {uploaded_keys}")
            llm_summary = silver_transform.run_silver_transform(
                run_llm=True,
                only_bronze_keys=uploaded_keys,
                strict_gate=strict_gate,
                run_id=run_id or None,
            )
            new_comps = [
                Competition.model_validate(item) for item in (llm_summary.get("extracted_competitions") or [])
            ]
        elif not uploaded_keys:
            print(">> [STEP 3/6] No new Bronze HTML uploaded; skipping LLM extraction.")

        from acdp.v2 import delta_storage

        delta_uri = delta_storage.default_silver_delta_uri()
        existing_comps: list[Competition] = []
        try:
            existing_comps = delta_storage.read_competitions_from_delta(delta_uri)
        except Exception as exc:  # noqa: BLE001 - Missing Delta table starts fresh
            print(f">> [STEP 3/6] Note: Existing Delta table unreadable ({exc}); starting from new batch.")

        if new_comps:
            if strict_gate:
                pre_rules = data_contracts.validate_silver_records_pydantic(new_comps)
                if any(r.status == "FAIL" for r in pre_rules):
                    pre_report = data_contracts._build_gate_report(
                        gate_name="Silver Append Pre-Merge ODCS Gate",
                        source_label=f"append:{delta_uri}",
                        reference_year=data_contracts.DEFAULT_REFERENCE_YEAR,
                        record_counts={"competitions": len(new_comps)},
                        rules=pre_rules,
                        elapsed_ms=sum(r.duration_ms for r in pre_rules),
                    )
                    if pre_report.circuit_breaker_tripped:
                        raise DataContractViolationError(pre_report)

            # Cross-batch 7-category ER across [existing_delta + new_comps]
            resolved_all, er_report = resolve_competition_entities(
                existing_comps + new_comps,
                source_label=f"append_dedup:{delta_uri}",
                drop_without_official_site=False,
            )
            print(
                f">> [STEP 3/6 — CROSS-BATCH DEDUP] input={er_report.input_count} -> output={er_report.output_count} "
                f"| merged={er_report.merged_duplicates_count} | categories={er_report.category_counts}"
            )

            existing_by_key = {c.competition_key: c for c in existing_comps}
            resolved_keys = {c.competition_key for c in resolved_all}
            removed_existing_keys = set(existing_by_key) - resolved_keys
            incoming_urls = {
                u
                for nc in new_comps
                for u in (nc.url, nc.source_url, *nc.merged_source_urls)
                if u
            }

            if removed_existing_keys:
                dres = delta_storage.write_or_merge_competitions(delta_uri, resolved_all, replace_all=True)
            else:
                changed_or_new = [
                    c
                    for c in resolved_all
                    if c.competition_key not in existing_by_key
                    or any(u in incoming_urls for u in (c.url, c.source_url, *c.merged_source_urls))
                ]
                dres = delta_storage.write_or_merge_competitions(
                    delta_uri,
                    changed_or_new or new_comps,
                    replace_all=False,
                )

            delta_metrics = {
                "delta_uri": delta_uri,
                "delta_version": dres["version"],
                "delta_inserted": dres["inserted"],
                "delta_updated": dres["updated"],
                "delta_unchanged": dres["unchanged"],
                "delta_total_rows": dres["total_rows"],
                "cross_batch_merged": er_report.merged_duplicates_count,
                "dedup_categories": er_report.category_counts,
            }
            new_competition_keys = [
                c.competition_key
                for c in resolved_all
                if c.competition_key not in existing_by_key
                or any(u in incoming_urls for u in (c.url, c.source_url, *c.merged_source_urls))
            ]
            competitions = resolved_all
            source_label = f"delta:{delta_uri}"
            print(
                f">> [STEP 3/6 — DELTA MERGE] {delta_uri} -> v{dres['version']} "
                f"(ins={dres['inserted']}, upd={dres['updated']}, unch={dres['unchanged']}, total={dres['total_rows']})"
            )
        else:
            print(">> [STEP 3/6] No new valid tech competition accepted; existing Delta table preserved unchanged.")
            if existing_comps:
                competitions = existing_comps
                source_label = f"delta:{delta_uri}"
            else:
                competitions, source_label = gold_star_schema.load_silver_competitions_from_r2(target_date=target_date)

        silver_uris = gold_star_schema.export_silver_parquet(
            competitions,
            output_dir=None,
            enforce_contract=strict_gate,
        )
    else:
        if execute_llm:
            llm_summary = silver_transform.run_silver_transform(
                run_llm=True,
                target_date=target_date,
                max_items=max_items,
                strict_gate=strict_gate,
                run_id=run_id or None,
            )

        competitions, source_label = gold_star_schema.load_silver_competitions_from_r2(target_date=target_date)
        if strict_gate:
            pre_rules = data_contracts.validate_silver_records_pydantic(competitions)
            if not competitions or any(r.status == "FAIL" for r in pre_rules):
                pre_report = data_contracts._build_gate_report(
                    gate_name="Silver Pre-Export ODCS Gate",
                    source_label=source_label,
                    reference_year=data_contracts.DEFAULT_REFERENCE_YEAR,
                    record_counts={"competitions": len(competitions)},
                    rules=pre_rules,
                    elapsed_ms=sum(r.duration_ms for r in pre_rules),
                )
                if not competitions or pre_report.circuit_breaker_tripped:
                    raise DataContractViolationError(pre_report)

        silver_uris = gold_star_schema.export_silver_parquet(
            competitions,
            output_dir=None,
            enforce_contract=strict_gate,
        )
        try:
            from acdp.v2 import delta_storage

            delta_uri = delta_storage.default_silver_delta_uri()
            dres = delta_storage.write_or_merge_competitions(delta_uri, competitions)
            delta_metrics = {
                "delta_uri": delta_uri,
                "delta_version": dres["version"],
                "delta_inserted": dres["inserted"],
                "delta_updated": dres["updated"],
                "delta_unchanged": dres["unchanged"],
            }
            print(
                f">> [TASK 2: DELTA SILVER] {delta_uri} -> v{dres['version']} "
                f"(ins={dres['inserted']}, upd={dres['updated']}, unch={dres['unchanged']})"
            )
        except RuntimeError:
            delta_metrics = {"delta_skipped": "deltalake_not_installed"}

    silver_hash = _sha256_json([c.model_dump(mode="json") for c in competitions])
    silver_stage = StageExecutionRecord(
        stage_name="silver",
        status="COMPLETE",
        started_at_utc=s0,
        finished_at_utc=_utc_now_iso(),
        duration_ms=round((time.perf_counter() - t0) * 1000, 3),
        inputs=[DatasetArtifactRef.model_validate(x) for x in bronze_payload["bronze_stage"]["outputs"]],
        outputs=[
            DatasetArtifactRef(
                namespace=f"r2://{settings.bucket_name}",
                name="silver_competitions",
                uri=str(silver_uris[0]) if silver_uris else f"s3://{settings.bucket_name}/silver/competitions.parquet",
                sha256=silver_hash,
                row_count=len(competitions),
                schema_version=SILVER_SCHEMA_SHA256[:12],
            )
        ],
        metrics={
            "mode": "live_r2",
            "append_new": append_new,
            "execute_llm": execute_llm,
            "silver_competitions": len(competitions),
            "new_competition_keys": new_competition_keys,
            "silver_parquet_uris": [str(u) for u in silver_uris],
            "llm_extracted": llm_summary.get("uploaded_json_count", 0) if llm_summary else 0,
            **delta_metrics,
        },
    )
    print(f">> [TASK 2: LIVE R2] Silver validated {len(competitions)} competitions & synced {len(silver_uris)} Parquets.")
    return {
        "mode": "live_r2",
        "source_label": source_label,
        "silver_count": len(competitions),
        "new_competition_keys": new_competition_keys,
        "competitions": [c.model_dump(mode="json") for c in competitions],
        "silver_uris": [str(u) for u in silver_uris],
        "silver_delta_uri": delta_metrics.get("delta_uri"),
        "silver_delta_version": delta_metrics.get("delta_version"),
        "silver_stage": silver_stage.model_dump(mode="json"),
    }


@task(name="3. Gold Star & DQ-05", retries=1, retry_delay_seconds=5)
def task_build_gold_and_validate(
    silver_payload: dict[str, Any],
    *,
    strict_gate: bool = True,
    run_id: str = "",
    work_dir: str | None = None,
) -> dict[str, Any]:
    """Task 3: Build Two-Tier Gold Star Schema (15 Parquets) and run TASK-DQ-05 integrity gate."""
    competitions = [Competition.model_validate(item) for item in silver_payload["competitions"]]
    mode = silver_payload["mode"]
    source_label = silver_payload["source_label"]

    t_gold = time.perf_counter()
    s_gold = _utc_now_iso()

    if mode == "dry_run":
        if not work_dir or not silver_payload.get("silver_dir"):
            raise RuntimeError("work_dir and silver_dir are required for dry_run Gold stage.")
        gold_dir = Path(work_dir) / "gold"
        silver_dir = Path(silver_payload["silver_dir"])
        gold_star_schema.build_gold_star_schema(
            db_path=None,
            competitions=competitions,
            source_batch_file=source_label,
            gold_dir=gold_dir,
            sync_r2=False,
            enforce_contract=strict_gate,
            run_id=run_id or None,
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
            for entity in sorted(gold_star_schema.GOLD_ENTITIES)
        ]
        gold_stage = StageExecutionRecord(
            stage_name="gold",
            status="COMPLETE",
            started_at_utc=s_gold,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t_gold) * 1000, 3),
            inputs=[DatasetArtifactRef.model_validate(x) for x in silver_payload["silver_stage"]["outputs"]],
            outputs=gold_outputs,
            metrics={
                "mode": "dry_run",
                "gold_tables": gold_snap["table_count"],
                "gold_snapshot_sha256": gold_snap["overall_sha256"],
            },
        )

        t_val = time.perf_counter()
        s_val = _utc_now_iso()
        dq05 = gold_validate.audit_local_parquet_dirs(
            silver_dir,
            gold_dir,
            source_label=source_label,
            mode="prefect_v2_dry_run",
            rtm_path=DEFAULT_RTM_PATH,
        )
        gold_uri = str(gold_dir)
    else:
        print(f"\n>> [STEP 4/6 — GOLD STAR SCHEMA & DQ-05] Rebuilding 15 Parquets from {len(competitions)} competitions...")
        gold_star_schema.build_gold_star_schema(
            db_path=None,
            competitions=competitions,
            source_batch_file=source_label,
            gold_dir=None,
            sync_r2=True,
            enforce_contract=strict_gate,
            run_id=run_id or None,
        )
        gold_snap = compute_gold_canonical_snapshot(r2_bucket=settings.bucket_name)
        gold_outputs = [
            DatasetArtifactRef(
                namespace=f"r2://{settings.bucket_name}/gold",
                name=entity,
                uri=f"s3://{settings.bucket_name}/gold/{entity}.parquet",
                sha256=gold_snap["tables"][entity]["sha256"],
                row_count=gold_snap["tables"][entity]["row_count"],
                schema_version=GOLD_SCHEMA_VERSION,
            )
            for entity in sorted(gold_star_schema.GOLD_ENTITIES)
        ]
        gold_stage = StageExecutionRecord(
            stage_name="gold",
            status="COMPLETE",
            started_at_utc=s_gold,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t_gold) * 1000, 3),
            inputs=[DatasetArtifactRef.model_validate(x) for x in silver_payload["silver_stage"]["outputs"]],
            outputs=gold_outputs,
            metrics={
                "mode": "live_r2",
                "gold_tables": gold_snap["table_count"],
                "gold_snapshot_sha256": gold_snap["overall_sha256"],
            },
        )

        t_val = time.perf_counter()
        s_val = _utc_now_iso()
        dq05 = gold_validate.audit_gold_on_r2(rtm_path=DEFAULT_RTM_PATH)
        gold_uri = f"s3://{settings.bucket_name}/gold/"

    dq05_summary = {
        "passed": dq05.passed,
        "checks_passed": dq05.checks_passed,
        "checks_total": dq05.checks_total,
        "business_questions_passed": dq05.business_questions_passed,
        "business_questions_total": dq05.business_questions_total,
        "legacy_views_verified": dq05.legacy_views_verified,
        "elapsed_ms": dq05.elapsed_ms,
    }
    gold_validate_stage = StageExecutionRecord(
        stage_name="gold_validate",
        status="COMPLETE" if dq05.passed else "FAIL",
        started_at_utc=s_val,
        finished_at_utc=_utc_now_iso(),
        duration_ms=round((time.perf_counter() - t_val) * 1000, 3),
        inputs=gold_outputs,
        outputs=[],
        metrics=dq05_summary,
    )
    if strict_gate and not dq05.passed:
        raise RuntimeError(
            f"TASK-DQ-05 Gold integrity gate failed: {dq05.checks_passed}/{dq05.checks_total} checks passed."
        )

    print(
        f">> [TASK 3: {mode.upper()}] Gold {gold_snap['table_count']} Parquets built | "
        f"DQ-05={dq05.checks_passed}/{dq05.checks_total} (BQs={dq05.business_questions_passed}/{dq05.business_questions_total})."
    )
    return {
        "mode": mode,
        "gold_uri": gold_uri,
        "gold_dir": gold_uri if mode == "dry_run" else None,
        "gold_tables": gold_snap["table_count"],
        "gold_snapshot_sha256": gold_snap["overall_sha256"],
        "gold_table_counts": {k: int(v["row_count"]) for k, v in gold_snap["tables"].items()},
        "gold_validation_summary": dq05_summary,
        "gold_stage": gold_stage.model_dump(mode="json"),
        "gold_validate_stage": gold_validate_stage.model_dump(mode="json"),
    }


@task(name="4. Qdrant RAG Ingest", retries=1, retry_delay_seconds=5)
def task_ingest_qdrant_v2(
    silver_payload: dict[str, Any],
    gold_payload: dict[str, Any],
    *,
    ingest_qdrant: bool = False,
    append_new: bool = False,
    target_date: str | None = None,
    max_items: int = 0,
) -> dict[str, Any]:
    """Task 4: Upsert Gold-enriched Silver Clean Markdown into Qdrant (or SKIPPED when disabled)."""
    t0 = time.perf_counter()
    s0 = _utc_now_iso()
    mode = silver_payload["mode"]
    default_embed_model = (
        "deterministic-sha256-offline-64d" if mode == "dry_run" else settings.get_embedding_model()
    )
    default_embed_dim = 64 if mode == "dry_run" else int(os.getenv("CLOUDFLARE_EMBEDDING_DIM", "1024"))

    if not ingest_qdrant:
        qdrant_stage = StageExecutionRecord(
            stage_name="qdrant",
            status="SKIPPED",
            started_at_utc=s0,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            metrics={"reason": "ingest_qdrant=False"},
        )
        return {
            "status": "SKIPPED",
            "qdrant_collection": None,
            "qdrant_snapshot_sha256": SKIPPED_QDRANT_SHA256,
            "point_count": 0,
            "chunks_upserted": 0,
            "point_ids_by_competition_key": {},
            "sk_by_competition_key": {},
            "embedding_model": default_embed_model,
            "embedding_dim": default_embed_dim,
            "qdrant_stage": qdrant_stage.model_dump(mode="json"),
        }

    if mode == "dry_run":
        gold_dir = Path(gold_payload["gold_dir"])
        gold_by_url, gold_by_domain, gold_by_ckey, sk_by_ckey = _load_gold_explorer_maps(gold_dir)
        docs = [
            Document(page_content=item["page_content"], metadata=dict(item["metadata"]))
            for item in silver_payload["rag_docs"]
        ]
        enriched_docs = [
            rag_ingest.enrich_document_with_gold_metadata(d, gold_by_url, gold_by_domain, gold_by_ckey=gold_by_ckey)
            for d in docs
        ]
        collection_name = "acdp_prefect_v2_dry_run"
        embeddings = DeterministicHashEmbeddings(dim=64)
        qdrant_client = QdrantClient(":memory:")
        lineage_context = {
            "prompt_sha256": EXTRACTION_PROMPT_SHA256,
            "llm_model": LLM_PROVIDER,
            "embedding_model": "deterministic-sha256-offline-64d",
            "silver_schema_sha256": SILVER_SCHEMA_SHA256,
            "gold_schema_version": GOLD_SCHEMA_VERSION,
            "bronze_hashes_by_source_key": silver_payload.get("bronze_hashes_by_source_key", {}),
        }
        res = rag_ingest.ingest_documents_idempotent(
            docs=enriched_docs,
            embeddings=embeddings,
            qdrant_client=qdrant_client,
            collection_name=collection_name,
            expected_dim=64,
            lineage_context=lineage_context,
            quiet=True,
        )
        qsnap = compute_qdrant_canonical_snapshot(qdrant_client, collection_name)
        qdrant_stage = StageExecutionRecord(
            stage_name="qdrant",
            status="COMPLETE",
            started_at_utc=s0,
            finished_at_utc=_utc_now_iso(),
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            inputs=[
                DatasetArtifactRef.model_validate(gold_payload["gold_stage"]["outputs"][0]),
                DatasetArtifactRef.model_validate(silver_payload["silver_stage"]["outputs"][0]),
            ],
            outputs=[
                DatasetArtifactRef(
                    namespace="qdrant://memory",
                    name=collection_name,
                    uri=f"qdrant://memory/{collection_name}",
                    sha256=qsnap["overall_sha256"],
                    row_count=qsnap["point_count"],
                )
            ],
            metrics={
                "mode": "dry_run",
                "chunks_upserted": res["total_chunks"],
                "point_count": qsnap["point_count"],
                "unique_id_count": qsnap["unique_id_count"],
            },
        )
        print(
            f">> [TASK 4: DRY-RUN] Qdrant in-memory indexed {qsnap['point_count']} points "
            f"across {len(res['completed_domains'])} domains."
        )
        return {
            "status": "COMPLETE",
            "qdrant_collection": collection_name,
            "qdrant_snapshot_sha256": qsnap["overall_sha256"],
            "point_count": int(qsnap["point_count"]),
            "chunks_upserted": int(res["total_chunks"]),
            "point_ids_by_competition_key": res["point_ids_by_competition_key"],
            "sk_by_competition_key": sk_by_ckey,
            "embedding_model": "deterministic-sha256-offline-64d",
            "embedding_dim": 64,
            "qdrant_stage": qdrant_stage.model_dump(mode="json"),
        }

    # Live R2 -> Qdrant Cloud ingestion
    if append_new:
        new_keys = [str(k).strip() for k in (silver_payload.get("new_competition_keys") or []) if str(k).strip()]
        if not new_keys:
            print("\n>> [STEP 5/6 — QDRANT RAG APPEND] No new competition keys; skipping Qdrant (existing points preserved).")
            qdrant_stage = StageExecutionRecord(
                stage_name="qdrant",
                status="SKIPPED",
                started_at_utc=s0,
                finished_at_utc=_utc_now_iso(),
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
                metrics={"reason": "no_new_competitions_to_append", "prune_orphans": False},
            )
            return {
                "status": "SKIPPED",
                "qdrant_collection": settings.get_qdrant_collection(),
                "qdrant_snapshot_sha256": SKIPPED_QDRANT_SHA256,
                "point_count": 0,
                "chunks_upserted": 0,
                "point_ids_by_competition_key": {},
                "sk_by_competition_key": {},
                "embedding_model": settings.get_embedding_model(),
                "embedding_dim": default_embed_dim,
                "qdrant_stage": qdrant_stage.model_dump(mode="json"),
            }
        print(f"\n>> [STEP 5/6 — QDRANT RAG APPEND] Upserting ONLY new key(s): {new_keys} (prune_orphans=False)...")
        res = rag_ingest.ingest(
            target_date=target_date,
            dry_run=False,
            max_docs=0,
            prune_orphans=False,
            only_competition_keys=set(new_keys),
        )
    else:
        print("\n>> [STEP 5/6 — QDRANT RAG INGEST] Full Qdrant sync (prune_orphans=True)...")
        res = rag_ingest.ingest(target_date=target_date, dry_run=False, max_docs=max_items, prune_orphans=True)
    collection_name = settings.get_qdrant_collection()
    snap_digest = _sha256_json(res)
    qdrant_stage = StageExecutionRecord(
        stage_name="qdrant",
        status="COMPLETE",
        started_at_utc=s0,
        finished_at_utc=_utc_now_iso(),
        duration_ms=round((time.perf_counter() - t0) * 1000, 3),
        inputs=[
            DatasetArtifactRef.model_validate(gold_payload["gold_stage"]["outputs"][0]),
            DatasetArtifactRef.model_validate(silver_payload["silver_stage"]["outputs"][0]),
        ],
        outputs=[
            DatasetArtifactRef(
                namespace="qdrant://cloud",
                name=collection_name,
                uri=f"{settings.get_qdrant_url().rstrip('/')}/collections/{collection_name}",
                sha256=snap_digest,
                row_count=int(res.get("total_chunks", 0)),
            )
        ],
        metrics={
            "mode": "live_r2",
            "docs_loaded": res.get("docs_loaded", 0),
            "total_chunks": res.get("total_chunks", 0),
            "completed_domains": res.get("completed_domains", []),
        },
    )
    print(f">> [TASK 4: LIVE R2] Qdrant collection '{collection_name}' upserted {res.get('total_chunks', 0)} chunks.")
    return {
        "status": "COMPLETE",
        "qdrant_collection": collection_name,
        "qdrant_snapshot_sha256": snap_digest,
        "point_count": int(res.get("total_chunks", 0)),
        "chunks_upserted": int(res.get("total_chunks", 0)),
        "point_ids_by_competition_key": {},
        "sk_by_competition_key": {},
        "embedding_model": settings.get_embedding_model(),
        "embedding_dim": default_embed_dim,
        "qdrant_stage": qdrant_stage.model_dump(mode="json"),
    }


@task(name="5. Emit Run Manifest", retries=1, retry_delay_seconds=2)
def task_emit_run_manifest(
    *,
    run_id: str,
    batch_id: str,
    mode: str,
    started_at_utc: str,
    t_flow_start: float,
    bronze_payload: dict[str, Any],
    silver_payload: dict[str, Any],
    gold_payload: dict[str, Any],
    qdrant_payload: dict[str, Any],
    dry_run: bool = False,
    manifest_out: Path | None = None,
) -> dict[str, Any]:
    """Task 5: Build Pydantic v2 PipelineRunManifest, upload to R2 manifests/, and save optional local JSON."""
    stages = [
        StageExecutionRecord.model_validate(bronze_payload["discovery_stage"]),
        StageExecutionRecord.model_validate(bronze_payload["bronze_stage"]),
        StageExecutionRecord.model_validate(silver_payload["silver_stage"]),
        StageExecutionRecord.model_validate(gold_payload["gold_stage"]),
        StageExecutionRecord.model_validate(gold_payload["gold_validate_stage"]),
        StageExecutionRecord.model_validate(qdrant_payload["qdrant_stage"]),
    ]

    comp_lineage: list[CompetitionLineageRecord] = []
    if dry_run and silver_payload.get("lineage_seeds"):
        sk_map = dict(qdrant_payload.get("sk_by_competition_key") or {})
        if not sk_map and gold_payload.get("gold_dir"):
            _, _, _, sk_map = _load_gold_explorer_maps(Path(gold_payload["gold_dir"]))
        points_map = dict(qdrant_payload.get("point_ids_by_competition_key") or {})
        for ckey, seed in sorted(
            silver_payload["lineage_seeds"].items(),
            key=lambda kv: sk_map.get(kv[0], 999999),
        ):
            comp_lineage.append(
                CompetitionLineageRecord(
                    **seed,
                    gold_competition_sk=max(int(sk_map.get(ckey, 1)), 1),
                    qdrant_point_ids=list(points_map.get(ckey, [])),
                    extraction_prompt_sha256=EXTRACTION_PROMPT_SHA256,
                    llm_model=LLM_PROVIDER,
                    embedding_model=qdrant_payload["embedding_model"],
                    silver_schema_sha256=SILVER_SCHEMA_SHA256,
                )
            )

    disc_metrics = stages[0].metrics
    row_counts = {
        "discovery_candidates": int(disc_metrics.get("canonical_urls") or disc_metrics.get("crawl_candidates") or 0),
        "bronze_objects_total": int(bronze_payload["bronze_count"]),
        "silver_competitions": int(silver_payload["silver_count"]),
        **{k: int(v) for k, v in gold_payload["gold_table_counts"].items()},
        "qdrant_points": int(qdrant_payload["point_count"]),
    }

    overall_ok = bool(gold_payload["gold_validation_summary"].get("passed", True))
    manifest = PipelineRunManifest(
        task_id="TASK-OPS-05",
        run_id=run_id,
        batch_id=batch_id,
        mode=mode,
        status="COMPLETE" if overall_ok else "FAIL",
        started_at_utc=started_at_utc,
        finished_at_utc=_utc_now_iso(),
        total_duration_ms=round((time.perf_counter() - t_flow_start) * 1000, 3),
        versions=CodeAndSchemaVersions(
            git_commit_sha=get_git_commit_sha(),
            pipeline_version="v2",
            silver_schema_sha256=SILVER_SCHEMA_SHA256,
            gold_schema_version=GOLD_SCHEMA_VERSION,
            contract_version=CONTRACT_VERSION,
            python_version=platform.python_version(),
        ),
        ai_provenance=AIProvenanceFacet(
            llm_model=LLM_PROVIDER,
            extraction_prompt_sha256=EXTRACTION_PROMPT_SHA256,
            embedding_model=qdrant_payload["embedding_model"],
            embedding_dim=int(qdrant_payload["embedding_dim"]),
        ),
        stages=stages,
        gold_validation_summary=gold_payload["gold_validation_summary"],
        gold_snapshot_sha256=gold_payload["gold_snapshot_sha256"],
        qdrant_snapshot_sha256=qdrant_payload["qdrant_snapshot_sha256"],
        row_counts=row_counts,
        competition_lineage=comp_lineage,
    )

    manifest_json = manifest.model_dump_json(indent=2)
    latest_key: str | None = None
    snapshot_key: str | None = None
    if not dry_run:
        print("\n>> [STEP 6/6 — RUN MANIFEST] Uploading PipelineRunManifest to Cloudflare R2...")
        if not settings.bucket_name:
            raise RuntimeError("BUCKET_NAME is required to upload Run Manifest to Cloudflare R2.")
        s3_client = settings.create_r2_client()
        latest_key, snapshot_key = _upload_manifest_to_r2(s3_client, settings.bucket_name, manifest)
        print(f">> [TASK 5: LIVE R2] Run Manifest uploaded -> s3://{settings.bucket_name}/{snapshot_key}")

    if manifest_out is not None:
        manifest_out.parent.mkdir(parents=True, exist_ok=True)
        manifest_out.write_text(manifest_json, encoding="utf-8")
        print(f">> [TASK 5] Run Manifest written locally -> {manifest_out}")

    return {
        "manifest": manifest.model_dump(mode="json"),
        "manifest_bytes": len(manifest_json.encode("utf-8")),
        "manifest_r2_latest_key": latest_key,
        "manifest_r2_snapshot_key": snapshot_key,
        "manifest_local_path": str(manifest_out) if manifest_out else None,
    }


@flow(name="ACDP Medallion Lakehouse Flow v2", log_prints=True)
def medallion_lakehouse_flow(
    *,
    resume_delta: int | None = None,
    run_discovery: bool = False,
    run_crawl: bool = False,
    execute_llm: bool = False,
    ingest_qdrant: bool = False,
    append_new: bool = False,
    allow_past: bool = False,
    explicit_urls: list[str] | None = None,
    discovery_max_queries: int | None = None,
    discovery_limit: int = 80,
    strict_gate: bool = True,
    target_date: str | None = None,
    max_items: int = 0,
    dry_run: bool = False,
    fixture_path: Path | None = None,
    manifest_out: Path | None = None,
    run_id: str | None = None,
    direct: bool = False,
) -> dict[str, Any]:
    """Orchestrate ACDP v2 from Discovery through the Run Manifest.

    V1 lineage:
        Evolves the R2-oriented v1 flow contributed by Duy into a five-task
        Prefect 3 DAG with release gates and reproducible dry-run support.
    """
    if resume_delta is not None:
        if resume_delta < 0 or any((dry_run, append_new, run_discovery, run_crawl, execute_llm,
                                    explicit_urls, max_items, fixture_path, not strict_gate)):
            raise ValueError("--resume-delta requires a nonnegative version and a strict live run without extraction")
    t_flow_start = time.perf_counter()
    started_at_utc = _utc_now_iso()
    active_run_id = run_id or f"acdp-v2-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    mode_label = "offline_dry_run" if dry_run else "r2_production"
    batch_id = (
        f"dryrun_{(fixture_path or DEFAULT_DQ04_FIXTURE).stem}"
        if dry_run
        else f"r2_{target_date or datetime.now(UTC).strftime('%Y-%m-%d')}"
    )
    print(f"Starting ACDP Medallion Lakehouse Flow v2 (run_id={active_run_id}, mode={mode_label})...")

    with contextlib.ExitStack() as stack:
        work_dir: str | None = None
        if dry_run:
            work_dir = stack.enter_context(tempfile.TemporaryDirectory(prefix="acdp_prefect_v2_"))

        # Task 1: Discovery & Bronze
        bronze_payload = _call_task(
            task_discovery_and_bronze,
            direct,
            resume_delta=resume_delta,
            run_discovery=run_discovery,
            run_crawl=run_crawl,
            append_new=append_new,
            allow_past=allow_past,
            explicit_urls=explicit_urls,
            discovery_max_queries=discovery_max_queries,
            discovery_limit=discovery_limit,
            target_date=target_date,
            max_items=max_items,
            dry_run=dry_run,
            fixture_path=fixture_path,
        )

        # Task 2: Silver Hybrid + Entity Resolution + ODCS Contract Gate (Fail-Fast)
        silver_payload = _call_task(
            task_silver_hybrid_and_odcs,
            direct,
            bronze_payload,
            execute_llm=execute_llm,
            append_new=append_new,
            strict_gate=strict_gate,
            target_date=target_date,
            max_items=max_items,
            run_id=active_run_id,
            work_dir=work_dir,
        )

        # Task 3: Two-Tier Gold Star Schema + TASK-DQ-05 Integrity Gate
        gold_payload = _call_task(
            task_build_gold_and_validate,
            direct,
            silver_payload,
            strict_gate=strict_gate,
            run_id=active_run_id,
            work_dir=work_dir,
        )

        # Task 4: Optional Dual-Layer Qdrant RAG Upsert
        qdrant_payload = _call_task(
            task_ingest_qdrant_v2,
            direct,
            silver_payload,
            gold_payload,
            ingest_qdrant=ingest_qdrant,
            append_new=append_new or resume_delta is not None,
            target_date=target_date,
            max_items=max_items,
        )

        # Task 5: Emit Unified Run Manifest
        manifest_payload = _call_task(
            task_emit_run_manifest,
            direct,
            run_id=active_run_id,
            batch_id=batch_id,
            mode=mode_label,
            started_at_utc=started_at_utc,
            t_flow_start=t_flow_start,
            bronze_payload=bronze_payload,
            silver_payload=silver_payload,
            gold_payload=gold_payload,
            qdrant_payload=qdrant_payload,
            dry_run=dry_run,
            manifest_out=manifest_out,
        )

    manifest_dict = manifest_payload["manifest"]
    print("ACDP Medallion Lakehouse Flow v2 completed successfully!")
    return {
        "status": manifest_dict["status"],
        "run_id": active_run_id,
        "mode": mode_label,
        "append_new": append_new,
        "new_competition_keys": list(silver_payload.get("new_competition_keys") or []),
        "bronze_objects": bronze_payload["bronze_count"],
        "silver_competitions": silver_payload["silver_count"],
        "gold_uri": gold_payload["gold_uri"],
        "gold_tables": gold_payload["gold_tables"],
        "gold_snapshot_sha256": gold_payload["gold_snapshot_sha256"],
        "dq05_passed": bool(gold_payload["gold_validation_summary"].get("passed", False)),
        "qdrant_collection": qdrant_payload["qdrant_collection"],
        "qdrant_snapshot_sha256": qdrant_payload["qdrant_snapshot_sha256"],
        "qdrant_points": qdrant_payload["point_count"],
        "manifest_r2_latest_key": manifest_payload["manifest_r2_latest_key"],
        "manifest_r2_snapshot_key": manifest_payload["manifest_r2_snapshot_key"],
        "manifest_local_path": manifest_payload["manifest_local_path"],
        "manifest_bytes": manifest_payload["manifest_bytes"],
        "total_duration_ms": manifest_dict["total_duration_ms"],
        "manifest": manifest_dict,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ACDP v2 Prefect 3 Medallion Lakehouse Pipeline")
    parser.add_argument("--resume-delta", type=int, help="Rebuild Silver/Gold from latest Delta version without crawl or LLM. Add --ingest-qdrant for changed keys.")
    parser.add_argument("--dry-run", action="store_true", help="Run full v2 DAG offline on fixture (0 R2/LLM/Qdrant Cloud calls)")
    parser.add_argument("--fixture", type=Path, default=None, help="Optional Silver fixture JSON path for --dry-run")
    parser.add_argument("--run-discovery", action="store_true", help="Execute 3-tier URL discovery in Task 1")
    parser.add_argument("--run-crawl", action="store_true", help="Execute Crawl4AI Bronze HTML crawl in Task 1")
    parser.add_argument("--execute-llm", action="store_true", help="Execute live LLM extraction in Task 2")
    parser.add_argument("--ingest-qdrant", action="store_true", help="Execute Task 4 Qdrant vector upsert")
    parser.add_argument(
        "--append-new",
        action="store_true",
        help="Single-command append mode: discover brand-new URL(s), crawl, extract, Delta MERGE, rebuild Gold from full Delta, and append Qdrant without pruning",
    )
    parser.add_argument(
        "--allow-past",
        action="store_true",
        help="Allow past-year (< current_year) competitions in --append-new discovery (disabled by default)",
    )
    parser.add_argument(
        "--urls",
        nargs="+",
        default=None,
        help="Optional explicit URL(s) to append (skips Discovery when paired with --append-new)",
    )
    parser.add_argument(
        "--discovery-max-queries",
        type=int,
        default=None,
        help="Override Tier 2 search query budget per run (defaults to settings.discovery_max_queries_per_run=18)",
    )
    parser.add_argument(
        "--discovery-limit",
        type=int,
        default=80,
        help="Maximum deduplicated candidates retained from Discovery (default: 80)",
    )
    parser.add_argument("--no-strict-gate", action="store_true", help="Disable fail-fast ODCS & DQ-05 circuit breakers")
    parser.add_argument("--date", type=str, default=None, help="Target date filter (YYYY-MM-DD)")
    parser.add_argument("--max-items", type=int, default=0, help="Optional item cap for crawl/LLM/Qdrant stages")
    parser.add_argument("--manifest-out", type=Path, default=None, help="Optional local path to write PipelineRunManifest JSON")
    parser.add_argument("--ephemeral", action="store_true", help="Force Prefect Ephemeral server mode")
    parser.add_argument("--direct", action="store_true", help="Execute underlying Python flow directly without Prefect server startup")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    append_new = bool(args.append_new)
    explicit_urls = list(args.urls) if args.urls else None
    run_discovery = (not bool(explicit_urls)) if append_new else args.run_discovery
    run_crawl = True if (append_new or explicit_urls) else args.run_crawl
    execute_llm = True if append_new else args.execute_llm
    ingest_qdrant = True if append_new else args.ingest_qdrant
    max_items = (args.max_items if args.max_items > 0 else 1) if (append_new and not explicit_urls) else args.max_items
    flow_kwargs = {
        "resume_delta": args.resume_delta,
        "run_discovery": run_discovery,
        "run_crawl": run_crawl,
        "execute_llm": execute_llm,
        "ingest_qdrant": ingest_qdrant,
        "append_new": append_new,
        "allow_past": bool(args.allow_past),
        "explicit_urls": explicit_urls,
        "discovery_max_queries": args.discovery_max_queries,
        "discovery_limit": args.discovery_limit,
        "strict_gate": not args.no_strict_gate,
        "target_date": args.date,
        "max_items": max_items,
        "dry_run": args.dry_run,
        "fixture_path": args.fixture,
        "manifest_out": args.manifest_out,
    }

    if args.direct:
        exec_mode = "direct_fn"
        result = medallion_lakehouse_flow.fn(**flow_kwargs, direct=True)
    else:
        configured_url = PREFECT_API_URL.value()
        use_ephemeral = args.ephemeral or not (configured_url and _is_prefect_api_reachable(str(configured_url)))
        if use_ephemeral:
            exec_mode = "prefect_ephemeral"
            with temporary_settings({PREFECT_API_URL: None, PREFECT_SERVER_ALLOW_EPHEMERAL_MODE: True}):
                result = medallion_lakehouse_flow(**flow_kwargs)
        else:
            exec_mode = "prefect_server"
            result = medallion_lakehouse_flow(**flow_kwargs)

    print("\n================ PREFECT v2 EXECUTION SUMMARY ================")
    print(f"Execution Mode  : {exec_mode} ({result['mode']})")
    if result.get("append_new"):
        print(
            f"Append Mode     : ON | newly_added={len(result.get('new_competition_keys') or [])} "
            f"| keys={result.get('new_competition_keys') or []}"
        )
    print(f"Run ID / Status : {result['run_id']} -> {result['status']}")
    print(f"Bronze / Silver : {result['bronze_objects']} bronze -> {result['silver_competitions']} silver competitions")
    print(f"Gold / DQ-05    : {result['gold_tables']} Parquets | DQ-05 Passed={result['dq05_passed']} | sha256={result['gold_snapshot_sha256'][:16]}...")
    print(f"Qdrant VectorDB : collection={result['qdrant_collection']} | points={result['qdrant_points']} | sha256={result['qdrant_snapshot_sha256'][:16]}...")
    print(f"Manifest Bytes  : {result['manifest_bytes']:,} B | Total Duration: {result['total_duration_ms']:.2f} ms")
    if result.get("append_new"):
        print("Tip             : Refresh Web cache immediately via /admin (POST /api/v1/admin/cache/refresh) or wait TTL 600s.")
    print("==============================================================")
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
