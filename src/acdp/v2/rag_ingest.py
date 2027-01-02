"""TASK-SLV-03 & TASK-GLD-02: Dual-Layer RAG Ingestion Pipeline (ACDP v2).

Implements Dual-Layer RAG (Silver Clean Text + Gold Mart Metadata):
1. Reads Clean Markdown strictly from Cloudflare R2 `silver/markdown/`.
2. Loads Gold OBT `gold/mart_competition_explorer.parquet` from R2 and enriches
   Qdrant payload metadata (`competition_key`, `domain_groups`, `domain_slugs`,
   `mode_canonical`, `is_free`, `total_prize_vnd`, `has_scholarship`,
   `registration_status`, `registration_deadline_raw`, `team_size_min`,
   `team_size_max`, `team_profile`) for Qdrant pre-filtering.
3. Runs SemanticChunker + Cloudflare Workers AI `@cf/baai/bge-m3` (1024 dims)
   and upserts deterministic UUIDv5 points into Qdrant Cloud.

Lineage:
- Nguyen Van Quang Duy (``@QuangDuyReal``) contributed the v1 Cloudflare
  BGE-M3 embedder, retry handling, semantic chunking, Qdrant collection setup,
  and ingestion flow in commits ``0d54ebe``, ``1a53690``, and ``9cce59a``.
- V2 replaces Bronze input with Silver Clean Markdown, enriches payloads with
  Gold metadata, and adds deterministic UUIDv5 idempotency. See
  ``docs/academic/PHAN_CONG_DONG_GOP_QUANG_DUY_V1_V2.md``.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import random
import re
import sys
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx
import pyarrow.parquet as pq
from dotenv import find_dotenv, load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    PointIdsList,
    VectorParams,
)

from acdp.config import settings
from acdp.v2.schemas import normalize_canonical_url

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

load_dotenv(find_dotenv(usecwd=True))

SILVER_MD_KEY_PATTERN = re.compile(
    r"^silver/markdown/([^/]+)/year=(\d{4})/month=(\d{2})/day=(\d{2})/(\d+)\.md$"
)
SILVER_JSON_KEY_PATTERN = re.compile(
    r"^silver/extractions/([^/]+)/year=(\d{4})/month=(\d{2})/day=(\d{2})/(\d+)\.json$"
)

EMBED_BATCH_SIZE = int(os.getenv("EMBED_BATCH_SIZE", "32"))
EMBED_MAX_BATCH_CHARS = int(os.getenv("EMBED_MAX_BATCH_CHARS", "24000"))
EMBED_PACE_DELAY = float(os.getenv("EMBED_PACE_DELAY", "0.15"))
EMBED_MAX_RETRIES = int(os.getenv("EMBED_MAX_RETRIES", "4"))


class EmbeddingRateLimitError(RuntimeError):
    """Report exhausted Cloudflare Workers AI rate-limit retries.

    V1 lineage:
        Retains the specialized retry error introduced in Duy's v1 RAG ingest.
    """


def _is_rate_limit_error(exc: Exception) -> bool:
    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
        return True
    msg = str(exc).upper()
    return "429" in msg or "RESOURCE_EXHAUSTED" in msg or "RATE LIMIT" in msg


class CloudflareWorkersAIEmbeddings(Embeddings):
    """Embed text with Cloudflare BGE-M3, batching, and HTTP 429 retry.

    V1 lineage:
        Extends Duy's v1 Cloudflare Workers AI embedding adapter with bounded
        batches and configuration-driven limits.
    """

    def __init__(
        self,
        account_id: str | None = None,
        api_token: str | None = None,
        model: str | None = None,
        batch_size: int = EMBED_BATCH_SIZE,
        max_batch_chars: int = EMBED_MAX_BATCH_CHARS,
        pace_delay: float = EMBED_PACE_DELAY,
        max_retries: int = EMBED_MAX_RETRIES,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.account_id = (account_id or settings.get_cloudflare_account_id() or "").strip()
        if not self.account_id and settings.aws_endpoint_url:
            self.account_id = urlparse(settings.aws_endpoint_url).netloc.split(".", 1)[0]
        self.api_token = (api_token or settings.cloudflare_api_token or os.getenv("CLOUDFLARE_API_TOKEN", "")).strip()
        self.model = model or settings.get_embedding_model()
        self.batch_size = batch_size
        self.max_batch_chars = max_batch_chars
        self.pace_delay = pace_delay
        self.max_retries = max_retries
        self.http_client = http_client or httpx.Client(timeout=60.0)

    @property
    def endpoint_url(self) -> str:
        return f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"

    def _embed_with_retry(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.account_id or not self.api_token:
            raise RuntimeError(
                "Thiếu CLOUDFLARE_API_TOKEN hoặc CLOUDFLARE_ACCOUNT_ID. Vui lòng kiểm tra file .env."
            )
        payload = {
            "text": [t if t and t.strip() else " " for t in texts],
            "truncate_inputs": True,
        }
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.http_client.post(self.endpoint_url, headers=headers, json=payload)
                if resp.status_code in (401, 403):
                    raise PermissionError(
                        f"Lỗi xác thực Cloudflare Workers AI (HTTP {resp.status_code}): {resp.text[:200]}"
                    )
                resp.raise_for_status()
                body = resp.json()
                if not body.get("success", False):
                    raise RuntimeError(f"Cloudflare Workers AI error: {body.get('errors')}")
                vectors = body["result"]["data"]
                if len(vectors) != len(texts):
                    raise RuntimeError(
                        f"Vector count mismatch: {len(vectors)} != {len(texts)}"
                    )
                return vectors
            except PermissionError:
                raise
            except (httpx.HTTPError, KeyError, ValueError, RuntimeError) as exc:
                is_429 = _is_rate_limit_error(exc)
                if attempt == self.max_retries:
                    if is_429:
                        raise EmbeddingRateLimitError(
                            f"Cloudflare Workers AI HTTP 429 after {self.max_retries} attempts: {exc}"
                        ) from exc
                    raise
                wait = (10 * (2 ** (attempt - 1))) + random.uniform(0.5, 2.0) if is_429 else 5 * attempt
                time.sleep(wait)
        raise RuntimeError("Failed to complete Cloudflare Workers AI embedding request.")

    def _iter_batches(self, texts: list[str]):
        batch: list[str] = []
        batch_chars = 0
        for text in texts:
            text_len = len(text)
            if batch and (len(batch) >= self.batch_size or batch_chars + text_len > self.max_batch_chars):
                yield batch
                batch = []
                batch_chars = 0
            batch.append(text)
            batch_chars += text_len
        if batch:
            yield batch

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for idx, batch in enumerate(self._iter_batches(texts)):
            if idx > 0 and self.pace_delay > 0:
                time.sleep(self.pace_delay)
            vectors.extend(self._embed_with_retry(batch))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed_with_retry([text])[0]


def list_latest_silver_markdown_snapshots(
    s3_client: Any,
    bucket_name: str,
    target_date: str | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """List latest Clean Markdown objects from R2 `silver/markdown/` for the target date."""
    items: list[dict[str, Any]] = []
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket_name, Prefix="silver/markdown/"):
        for obj in page.get("Contents", []):
            match = SILVER_MD_KEY_PATTERN.match(obj["Key"])
            if not match or obj.get("Size", 0) == 0:
                continue
            domain, year, month, day, ts = match.groups()
            items.append(
                {
                    "key": obj["Key"],
                    "domain": domain,
                    "date": f"{year}-{month}-{day}",
                    "timestamp": int(ts),
                }
            )

    if not items:
        raise RuntimeError(
            "Không tìm thấy Clean Markdown nào trong silver/markdown/. "
            "Hãy chạy `uv run python -m acdp.v2.silver_transform --extract` trước."
        )

    available_dates = sorted({it["date"] for it in items})
    if target_date:
        if target_date not in available_dates:
            raise ValueError(f"Ngày {target_date} không có trong silver/markdown/. Khả dụng: {available_dates}")
        chosen_date = target_date
    else:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        chosen_date = today if today in available_dates else available_dates[-1]

    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        if it["date"] == chosen_date:
            by_domain[it["domain"]].append(it)

    latest = [max(group, key=lambda x: x["timestamp"]) for group in by_domain.values()]
    return chosen_date, sorted(latest, key=lambda x: x["domain"])


def load_silver_extraction_index(
    s3_client: Any,
    bucket_name: str,
    target_date: str,
) -> dict[tuple[str, int], dict[str, Any]]:
    """Load Silver extraction metadata keyed by (domain, timestamp) for citation enrichment."""
    index: dict[tuple[str, int], dict[str, Any]] = {}
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket_name, Prefix="silver/extractions/"):
        for obj in page.get("Contents", []):
            match = SILVER_JSON_KEY_PATTERN.match(obj["Key"])
            if not match or obj.get("Size", 0) == 0:
                continue
            domain, year, month, day, ts = match.groups()
            if f"{year}-{month}-{day}" != target_date:
                continue
            try:
                body = s3_client.get_object(Bucket=bucket_name, Key=obj["Key"])["Body"]
                payload = json.loads(body.read().decode("utf-8", errors="replace"))
                comps = payload.get("competitions") or []
                first_comp = comps[0] if comps else {}
                meta = payload.get("_metadata") or {}
                index[(domain, int(ts))] = {
                    "competition_name": first_comp.get("name") or domain,
                    "canonical_url": first_comp.get("url") or meta.get("canonical_official_url") or "",
                    "category": first_comp.get("category") or [],
                    "mode": first_comp.get("mode") or "unknown",
                    "registration_status": first_comp.get("registration_status") or "unknown",
                }
            except (json.JSONDecodeError, KeyError, TypeError):
                continue
    return index


GOLD_EXPLORER_KEY = "gold/mart_competition_explorer.parquet"


def load_gold_explorer_metadata(
    s3_client: Any,
    bucket_name: str,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load Gold mart_competition_explorer.parquet from R2, indexed by canonical_url and domain."""
    by_url: dict[str, dict[str, Any]] = {}
    by_domain: dict[str, dict[str, Any]] = {}
    try:
        raw = s3_client.get_object(Bucket=bucket_name, Key=GOLD_EXPLORER_KEY)["Body"].read()
    except Exception as exc:
        print(f"[WARN] Gold mart_competition_explorer not available on R2 ({exc}); using Silver metadata only.")
        return by_url, by_domain

    table = pq.read_table(io.BytesIO(raw))
    for row in table.to_pylist():
        canon_raw = str(row.get("canonical_url") or "").strip()
        canon_url = normalize_canonical_url(canon_raw, row.get("name") or "")
        record = {
            "competition_key": str(row.get("competition_key") or ""),
            "competition_name": str(row.get("name") or ""),
            "canonical_url": canon_raw or canon_url,
            "normalized_url": canon_url,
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
        if canon_url:
            by_url[canon_url] = record
            host = urlparse(canon_url).netloc.lower()
            if host and host not in by_domain:
                by_domain[host] = record
    return by_url, by_domain


def enrich_document_with_gold_metadata(
    doc: Document,
    gold_by_url: dict[str, dict[str, Any]],
    gold_by_domain: dict[str, dict[str, Any]],
    gold_by_ckey: dict[str, dict[str, Any]] | None = None,
) -> Document:
    """Enrich a Silver Clean Markdown Document with Gold mart_competition_explorer payload fields."""
    ckey = str(doc.metadata.get("competition_key") or "").strip()
    raw_url = str(doc.metadata.get("canonical_url") or doc.metadata.get("source_url") or "")
    norm_url = normalize_canonical_url(raw_url, str(doc.metadata.get("competition_name") or "")) if raw_url else ""
    domain = str(doc.metadata.get("domain") or "").lower()

    gold_meta = (
        (gold_by_ckey or {}).get(ckey)
        or gold_by_url.get(norm_url)
        or gold_by_domain.get(domain)
    )
    if gold_meta:
        doc.metadata.update(
            {
                "competition_key": gold_meta["competition_key"],
                "competition_name": gold_meta["competition_name"] or doc.metadata.get("competition_name"),
                "canonical_url": gold_meta["canonical_url"] or doc.metadata.get("canonical_url"),
                "domain_groups": gold_meta["domain_groups"],
                "domain_slugs": gold_meta["domain_slugs"],
                "mode_canonical": gold_meta["mode_canonical"],
                "is_free": gold_meta["is_free"],
                "total_prize_vnd": gold_meta["total_prize_vnd"],
                "has_scholarship": gold_meta["has_scholarship"],
                "registration_status": gold_meta["registration_status"],
                "registration_deadline_raw": gold_meta["registration_deadline_raw"],
                "team_size_min": gold_meta["team_size_min"],
                "team_size_max": gold_meta["team_size_max"],
                "team_profile": gold_meta["team_profile"],
                "gold_enriched": True,
                "layer": "silver+gold",
            }
        )
    else:
        doc.metadata.setdefault("gold_enriched", False)
    return doc


def _build_gold_fallback_document(gold_rec: dict[str, Any]) -> Document:
    """Synthesize a clean Markdown Document from Gold mart metadata when no dedicated Silver MD file exists."""
    name = str(gold_rec.get("competition_name") or "")
    canon_url = str(gold_rec.get("canonical_url") or "")
    host = urlparse(canon_url).netloc.lower() or "acdp.vn"
    tagline = str(gold_rec.get("tagline") or "").strip()
    summary = str(gold_rec.get("summary") or "").strip()
    domains = ", ".join(gold_rec.get("domain_groups") or []) or "Chưa phân loại"
    orgs = ", ".join(gold_rec.get("organizers") or []) or "Đang cập nhật"
    prize_vnd = int(gold_rec.get("total_prize_vnd") or 0)
    deadline = str(gold_rec.get("registration_deadline_raw") or "Chưa công bố")
    status = str(gold_rec.get("registration_status") or "unknown")
    mode = str(gold_rec.get("mode_canonical") or "Unknown")
    team_profile = str(gold_rec.get("team_profile") or "Unspecified")
    challenge = str(gold_rec.get("challenge_overview") or "").strip()
    is_mock = "mô phỏng" in name.lower() or "mô phỏng" in tagline.lower()

    lines = [
        f"# {name}",
        tagline if tagline else "",
        "",
        f"- Trạng thái đăng ký: {status}",
        f"- Hạn đăng ký: {deadline}",
        f"- Hình thức: {mode} | Quy mô đội: {team_profile}",
        f"- Tổng giải thưởng: {prize_vnd:,} VND" if prize_vnd > 0 else "- Tổng giải thưởng: Hiện vật / Chứng nhận",
        f"- Lĩnh vực: {domains}",
        f"- Đơn vị tổ chức: {orgs}",
        f"- Nguồn tham khảo: {canon_url}",
    ]
    if summary:
        lines.extend(["", "## Tổng quan", summary])
    if challenge:
        lines.extend(["", "## Thể lệ & Nội dung", challenge[:3000]])

    source_key = f"gold/synthetic/{gold_rec.get('competition_key', host)}.md"
    return Document(
        page_content="\n".join(line for line in lines if line is not None).strip(),
        metadata={
            "domain": host,
            "competition_key": gold_rec.get("competition_key", ""),
            "competition_name": name,
            "source_url": canon_url,
            "canonical_url": canon_url,
            "source_key": source_key,
            "bronze_key": "",
            "crawl_date": datetime.now(UTC).strftime("%Y-%m-%d"),
            "crawl_timestamp": int(datetime.now(UTC).timestamp()),
            "domain_groups": gold_rec.get("domain_groups", []),
            "domain_slugs": gold_rec.get("domain_slugs", []),
            "mode_canonical": mode,
            "is_free": bool(gold_rec.get("is_free", False)),
            "total_prize_vnd": prize_vnd,
            "has_scholarship": bool(gold_rec.get("has_scholarship", False)),
            "registration_status": status,
            "registration_deadline_raw": gold_rec.get("registration_deadline_raw"),
            "team_size_min": gold_rec.get("team_size_min"),
            "team_size_max": gold_rec.get("team_size_max"),
            "team_profile": team_profile,
            "is_mock": is_mock,
            "layer": "silver+gold",
            "gold_enriched": True,
        },
    )


def _list_all_silver_markdown_latest(
    s3_client: Any,
    bucket_name: str,
    target_date: str | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """List latest Clean Markdown snapshot per (domain, canonical_url/source_key) across dates when target_date is None."""
    items: list[dict[str, Any]] = []
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket_name, Prefix="silver/markdown/"):
        for obj in page.get("Contents", []):
            match = SILVER_MD_KEY_PATTERN.match(obj["Key"])
            if not match or obj.get("Size", 0) == 0:
                continue
            domain, year, month, day, ts = match.groups()
            items.append(
                {
                    "key": obj["Key"],
                    "domain": domain,
                    "date": f"{year}-{month}-{day}",
                    "timestamp": int(ts),
                }
            )
    if not items:
        return "", []
    available_dates = sorted({it["date"] for it in items})
    if target_date:
        if target_date not in available_dates:
            raise ValueError(f"Ngày {target_date} không có trong silver/markdown/. Khả dụng: {available_dates}")
        chosen_date = target_date
        pool = [it for it in items if it["date"] == chosen_date]
    else:
        chosen_date = available_dates[-1]
        pool = items
    return chosen_date, sorted(pool, key=lambda x: (x["domain"], x["timestamp"]))


def load_competition_documents_from_silver(
    s3_client: Any,
    bucket_name: str,
    target_date: str | None = None,
) -> tuple[str, list[Document]]:
    """Load Clean Markdown Documents aligned 1-to-1 with active Gold mart_competition_explorer."""
    gold_by_url, gold_by_domain = load_gold_explorer_metadata(s3_client, bucket_name)
    # Also fetch tagline/summary/challenge_overview from Gold for derived mock/synthetic fallbacks
    gold_full_by_ckey: dict[str, dict[str, Any]] = {}
    if gold_by_url:
        try:
            raw = s3_client.get_object(Bucket=bucket_name, Key=GOLD_EXPLORER_KEY)["Body"].read()
            for row in pq.read_table(io.BytesIO(raw)).to_pylist():
                ckey = str(row.get("competition_key") or "")
                if ckey:
                    gold_full_by_ckey[ckey] = {
                        **row,
                        "competition_name": str(row.get("name") or ""),
                    }
        except Exception as exc:
            print(f"[WARN] Unable to load full Gold rows for fallback docs: {exc}")

    chosen_date, snapshots = _list_all_silver_markdown_latest(
        s3_client=s3_client,
        bucket_name=bucket_name,
        target_date=target_date,
    )
    if not snapshots and not gold_full_by_ckey:
        raise RuntimeError(
            "Không tìm thấy Clean Markdown nào trong silver/markdown/ và Gold cũng rỗng."
        )

    ext_index = load_silver_extraction_index(s3_client, bucket_name, chosen_date) if chosen_date else {}
    docs_by_ckey: dict[str, tuple[int, Document]] = {}
    unmatched_docs: list[Document] = []

    for snap in snapshots:
        resp = s3_client.get_object(Bucket=bucket_name, Key=snap["key"])
        content = resp["Body"].read().decode("utf-8", errors="replace").strip()
        if not content:
            continue
        obj_meta = resp.get("Metadata") or {}
        ext_meta = ext_index.get((snap["domain"], snap["timestamp"]), {})

        canonical_url = (
            ext_meta.get("canonical_url")
            or obj_meta.get("canonical_url")
            or obj_meta.get("source_url")
            or f"https://{snap['domain']}"
        )
        comp_name = ext_meta.get("competition_name") or snap["domain"]
        doc = Document(
            page_content=content,
            metadata={
                "domain": snap["domain"],
                "competition_name": comp_name,
                "source_url": canonical_url,
                "canonical_url": canonical_url,
                "source_key": snap["key"],
                "bronze_key": obj_meta.get("bronze_key", ""),
                "crawl_date": snap["date"],
                "crawl_timestamp": snap["timestamp"],
                "category": ext_meta.get("category", []),
                "mode": ext_meta.get("mode", "unknown"),
                "registration_status": ext_meta.get("registration_status", "unknown"),
                "layer": "silver",
                "gold_enriched": False,
            },
        )
        # Try strict URL/domain match against Gold; skip non-Gold (dropped) Silver files when Gold is populated
        enriched = enrich_document_with_gold_metadata(doc, gold_by_url, gold_by_domain)
        if gold_full_by_ckey:
            ckey = str(enriched.metadata.get("competition_key") or "").strip()
            if not ckey or ckey not in gold_full_by_ckey:
                continue
            prev = docs_by_ckey.get(ckey)
            if prev is None or snap["timestamp"] >= prev[0]:
                docs_by_ckey[ckey] = (snap["timestamp"], enriched)
        else:
            unmatched_docs.append(enriched)

    if gold_full_by_ckey:
        docs: list[Document] = [item[1] for item in docs_by_ckey.values()]
        for ckey, gold_rec in sorted(gold_full_by_ckey.items()):
            if ckey not in docs_by_ckey:
                docs.append(_build_gold_fallback_document(gold_rec))
        return chosen_date or datetime.now(UTC).strftime("%Y-%m-%d"), sorted(
            docs, key=lambda d: (str(d.metadata.get("domain") or ""), str(d.metadata.get("competition_key") or ""))
        )
    return chosen_date, unmatched_docs


class PercentileSemanticChunker:
    """Lightweight percentile semantic text splitter without deprecated langchain-experimental dependency."""

    def __init__(
        self,
        embeddings: Embeddings,
        breakpoint_percentile: float = 90.0,
        sentence_split_regex: str = r"(?<=[.?!])\s+|\n+",
        min_chunk_size: int = 200,
    ) -> None:
        self.embeddings = embeddings
        self.breakpoint_percentile = breakpoint_percentile
        self.sentence_split_regex = re.compile(sentence_split_regex)
        self.min_chunk_size = min_chunk_size

    @staticmethod
    def _cosine_distance(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b, strict=False))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 1.0
        similarity = max(-1.0, min(1.0, dot / (norm_a * norm_b)))
        return 1.0 - similarity

    @staticmethod
    def _percentile(sorted_values: list[float], pct: float) -> float:
        if not sorted_values:
            return 0.0
        if len(sorted_values) == 1:
            return sorted_values[0]
        rank = (pct / 100.0) * (len(sorted_values) - 1)
        low = int(math.floor(rank))
        high = int(math.ceil(rank))
        if low == high:
            return sorted_values[low]
        frac = rank - low
        return sorted_values[low] + frac * (sorted_values[high] - sorted_values[low])

    def split_documents(self, documents: list[Document]) -> list[Document]:
        chunks: list[Document] = []
        for doc in documents:
            sentences = [
                seg.strip()
                for seg in self.sentence_split_regex.split(doc.page_content or "")
                if seg and seg.strip()
            ]
            if not sentences:
                continue
            if len(sentences) == 1:
                chunks.append(Document(page_content=sentences[0], metadata=dict(doc.metadata)))
                continue

            vectors = self.embeddings.embed_documents(sentences)
            distances = [
                self._cosine_distance(vectors[i], vectors[i + 1])
                for i in range(len(sentences) - 1)
            ]
            threshold = self._percentile(sorted(distances), self.breakpoint_percentile)

            current: list[str] = [sentences[0]]
            for idx, sentence in enumerate(sentences[1:]):
                current_text = " ".join(current)
                if distances[idx] > threshold and len(current_text) >= self.min_chunk_size:
                    chunks.append(Document(page_content=current_text, metadata=dict(doc.metadata)))
                    current = [sentence]
                else:
                    current.append(sentence)

            if current:
                tail_text = " ".join(current)
                if len(tail_text) < self.min_chunk_size and chunks and chunks[-1].metadata == doc.metadata:
                    chunks[-1].page_content = f"{chunks[-1].page_content} {tail_text}"
                else:
                    chunks.append(Document(page_content=tail_text, metadata=dict(doc.metadata)))
        return chunks


def build_chunker(embeddings: Embeddings) -> PercentileSemanticChunker:
    """Build the v2 percentile semantic chunker.

    V1 lineage:
        Preserves the semantic-chunking stage from Duy's v1 Qdrant ingestion.
    """
    return PercentileSemanticChunker(
        embeddings=embeddings,
        breakpoint_percentile=90.0,
        sentence_split_regex=r"(?<=[.?!])\s+|\n+",
        min_chunk_size=200,
    )


def chunk_single_document(chunker: PercentileSemanticChunker, doc: Document) -> list[Document]:
    """Chunk one document and attach its citation header.

    V1 lineage:
        Retains Duy's source-label and URL citation prefix for every chunk.
    """
    parts = chunker.split_documents([doc])
    label = doc.metadata.get("competition_name") or doc.metadata["domain"]
    url = doc.metadata.get("canonical_url") or doc.metadata["source_url"]
    for idx, part in enumerate(parts):
        part.page_content = f"[Nguồn: {label} | URL: {url}]\n{part.page_content}"
        part.metadata["chunk_index"] = idx
    return parts


def _ensure_payload_indexes(qdrant_client: QdrantClient, collection_name: str) -> None:
    payload_indexes = (
        ("metadata.domain", PayloadSchemaType.KEYWORD),
        ("metadata.canonical_url", PayloadSchemaType.KEYWORD),
        ("metadata.competition_key", PayloadSchemaType.KEYWORD),
        ("metadata.domain_slugs", PayloadSchemaType.KEYWORD),
        ("metadata.mode_canonical", PayloadSchemaType.KEYWORD),
        ("metadata.registration_status", PayloadSchemaType.KEYWORD),
        ("metadata.is_free", PayloadSchemaType.BOOL),
    )
    if "Local" in type(getattr(qdrant_client, "_client", None)).__name__:
        return
    for field_name, schema_type in payload_indexes:
        try:
            qdrant_client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=schema_type,
            )
        except NotImplementedError:
            continue


def ensure_collection(
    qdrant_client: QdrantClient,
    embeddings: Embeddings | None,
    collection_name: str,
    expected_dim: int,
) -> None:
    """Ensure that the Qdrant collection matches the configured vector size.

    V1 lineage:
        Extends Duy's collection creation and dimension check with v2 payload
        indexes and explicit client injection.
    """
    if not qdrant_client.collection_exists(collection_name):
        if embeddings is None:
            raise RuntimeError(f"Collection '{collection_name}' does not exist and embeddings is None.")
        dim = len(embeddings.embed_query("dimension probe"))
        qdrant_client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )
    else:
        info = qdrant_client.get_collection(collection_name)
        vec_cfg = info.config.params.vectors
        existing_dim = vec_cfg.size if isinstance(vec_cfg, VectorParams) else None
        if existing_dim is not None and existing_dim != expected_dim:
            raise RuntimeError(
                f"Collection '{collection_name}' dim={existing_dim} != expected {expected_dim}."
            )

    _ensure_payload_indexes(qdrant_client, collection_name)


def ingest_documents_idempotent(
    docs: list[Document],
    embeddings: Embeddings,
    qdrant_client: QdrantClient,
    collection_name: str,
    expected_dim: int,
    *,
    lineage_context: dict[str, Any] | None = None,
    batch_size: int = EMBED_BATCH_SIZE,
    chunker: PercentileSemanticChunker | None = None,
    quiet: bool = False,
) -> dict[str, Any]:
    """Idempotently chunk, embed, delete-by-domain, and upsert UUIDv5 points into Qdrant."""
    ensure_collection(qdrant_client, embeddings, collection_name, expected_dim)
    active_chunker = chunker or build_chunker(embeddings)
    store = QdrantVectorStore(
        client=qdrant_client,
        collection_name=collection_name,
        embedding=embeddings,
    )

    ordered_docs = sorted(
        docs,
        key=lambda d: (str(d.metadata.get("domain") or ""), str(d.metadata.get("source_key") or "")),
    )

    total_chunks = 0
    completed_domains: list[str] = []
    point_ids_by_domain: dict[str, list[str]] = defaultdict(list)
    point_ids_by_competition_key: dict[str, list[str]] = defaultdict(list)
    all_point_ids: list[str] = []

    ctx = lineage_context or {}
    bronze_hash_map: dict[str, str] = dict(ctx.get("bronze_hashes_by_source_key") or {})
    static_lineage = {
        k: v
        for k, v in ctx.items()
        if k in {"prompt_sha256", "llm_model", "embedding_model", "silver_schema_sha256", "gold_schema_version"}
        and v is not None
    }

    for idx, src_doc in enumerate(ordered_docs, 1):
        doc = Document(page_content=src_doc.page_content, metadata=dict(src_doc.metadata))
        domain = str(doc.metadata["domain"])
        source_key = str(doc.metadata.get("source_key") or "")
        bronze_key = str(doc.metadata.get("bronze_key") or "")
        if static_lineage:
            doc.metadata.update(static_lineage)
        if not doc.metadata.get("bronze_content_hash"):
            bhash = bronze_hash_map.get(source_key) or bronze_hash_map.get(bronze_key)
            if bhash:
                doc.metadata["bronze_content_hash"] = bhash

        if not quiet:
            print(f">> [{idx}/{len(ordered_docs)}] Chunking & embedding from silver/markdown/: {domain} ...")
        parts = chunk_single_document(active_chunker, doc)
        ids = [
            str(uuid.uuid5(uuid.NAMESPACE_URL, f"{c.metadata['source_key']}#{c.metadata['chunk_index']}"))
            for c in parts
        ]
        comp_key = str(doc.metadata.get("competition_key") or "").strip()
        if comp_key:
            delete_filter = Filter(
                must=[FieldCondition(key="metadata.competition_key", match=MatchValue(value=comp_key))]
            )
        elif source_key:
            delete_filter = Filter(
                must=[FieldCondition(key="metadata.source_key", match=MatchValue(value=source_key))]
            )
        else:
            delete_filter = Filter(
                must=[FieldCondition(key="metadata.domain", match=MatchValue(value=domain))]
            )
        qdrant_client.delete(
            collection_name=collection_name,
            points_selector=delete_filter,
        )
        upsert_batch_size = max(1, min(batch_size, 16))
        for attempt in range(1, 4):
            try:
                store.add_documents(parts, ids=ids, batch_size=upsert_batch_size)
                break
            except Exception as exc:  # noqa: BLE001 - Retry transient Qdrant write/network timeouts
                if attempt >= 3:
                    raise
                if not quiet:
                    print(f">> [WARN] Qdrant upsert retry {attempt}/3 for {domain}: {exc}")
                time.sleep(3.0 * attempt)
        completed_domains.append(domain)
        total_chunks += len(parts)
        point_ids_by_domain[domain].extend(ids)
        if comp_key:
            point_ids_by_competition_key[comp_key].extend(ids)
        all_point_ids.extend(ids)

    return {
        "docs_loaded": len(ordered_docs),
        "completed_domains": completed_domains,
        "total_chunks": total_chunks,
        "point_ids_by_domain": dict(point_ids_by_domain),
        "point_ids_by_competition_key": dict(point_ids_by_competition_key),
        "all_point_ids": all_point_ids,
    }


def prune_orphan_qdrant_points(
    qdrant_client: QdrantClient,
    collection_name: str,
    valid_competition_keys: set[str],
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Delete any Qdrant point whose metadata.competition_key is missing or absent from Gold."""
    orphan_ids: list[Any] = []
    scanned = 0
    offset = None
    while True:
        batch, offset = qdrant_client.scroll(
            collection_name=collection_name,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for pt in batch:
            scanned += 1
            meta = (pt.payload or {}).get("metadata") or {}
            ckey = str(meta.get("competition_key") or "").strip()
            if not ckey or ckey not in valid_competition_keys:
                orphan_ids.append(pt.id)
        if offset is None:
            break

    if orphan_ids and not dry_run:
        qdrant_client.delete(
            collection_name=collection_name,
            points_selector=PointIdsList(points=orphan_ids),
        )
    return {
        "scanned_points": scanned,
        "deleted_orphan_points": len(orphan_ids),
        "remaining_points": scanned - len(orphan_ids),
        "dry_run": dry_run,
    }


def ingest(
    target_date: str | None = None,
    dry_run: bool = False,
    max_docs: int = 0,
    prune_orphans: bool = True,
    only_competition_keys: set[str] | list[str] | None = None,
) -> dict[str, Any]:
    """Ingest Clean Markdown from R2 into Qdrant Cloud.

    V1 lineage:
        Evolves Duy's v1 Bronze-to-Qdrant ingestion to the v2 Silver/Gold
        dual-layer input and idempotent UUIDv5 upsert path.
    """
    if not settings.bucket_name:
        raise RuntimeError("BUCKET_NAME is required in .env.")

    s3_client = settings.create_r2_client()
    chosen_date, docs = load_competition_documents_from_silver(
        s3_client=s3_client,
        bucket_name=settings.bucket_name,
        target_date=target_date,
    )
    if only_competition_keys is not None:
        target_keys = {str(k).strip() for k in only_competition_keys if str(k).strip()}
        docs = [d for d in docs if str(d.metadata.get("competition_key") or "").strip() in target_keys]
        prune_orphans = False
        print(
            f">> [APPEND MODE] Targeted Qdrant upsert for {len(docs)} new competition(s) "
            "(prune_orphans=False; existing chunks preserved)."
        )
    if max_docs > 0:
        docs = docs[:max_docs]

    collection_name = settings.get_qdrant_collection()
    embedding_dim = int(os.getenv("CLOUDFLARE_EMBEDDING_DIM", "1024"))
    print(
        f">> Silver RAG Ingest | Date: {chosen_date} | Docs: {len(docs)} "
        f"| Model: {settings.get_embedding_model()} ({embedding_dim}d) | Collection: {collection_name}"
    )

    if dry_run or not docs:
        for d in docs:
            print(
                f"  [DRY-RUN] {d.metadata['domain']} -> {d.metadata['canonical_url']} "
                f"({len(d.page_content):,} chars)"
            )
        return {"chosen_date": chosen_date, "docs_loaded": len(docs), "total_chunks": 0, "dry_run": dry_run}

    embeddings = CloudflareWorkersAIEmbeddings()
    qdrant_client = QdrantClient(
        url=settings.get_qdrant_url(),
        api_key=settings.get_qdrant_api_key(),
        timeout=60,
    )
    from acdp.v2.silver_transform import EXTRACTION_PROMPT_SHA256, LLM_PROVIDER, SILVER_SCHEMA_SHA256

    lineage_context = {
        "prompt_sha256": EXTRACTION_PROMPT_SHA256,
        "llm_model": LLM_PROVIDER,
        "embedding_model": settings.get_embedding_model(),
        "silver_schema_sha256": SILVER_SCHEMA_SHA256,
        "gold_schema_version": "spec-0003-v2",
    }
    try:
        res = ingest_documents_idempotent(
            docs=docs,
            embeddings=embeddings,
            qdrant_client=qdrant_client,
            collection_name=collection_name,
            expected_dim=embedding_dim,
            lineage_context=lineage_context,
            batch_size=EMBED_BATCH_SIZE,
        )
    except EmbeddingRateLimitError as exc:
        print(f"\n>> [429 STOP] {exc}")
        raise SystemExit(1) from exc

    prune_summary: dict[str, Any] = {}
    if prune_orphans and max_docs == 0:
        valid_keys = {str(d.metadata.get("competition_key") or "").strip() for d in docs if d.metadata.get("competition_key")}
        if valid_keys:
            prune_summary = prune_orphan_qdrant_points(
                qdrant_client=qdrant_client,
                collection_name=collection_name,
                valid_competition_keys=valid_keys,
                dry_run=False,
            )
            print(
                f">> [QDRANT PRUNE] scanned={prune_summary['scanned_points']} | "
                f"deleted_orphans={prune_summary['deleted_orphan_points']} | "
                f"remaining={prune_summary['remaining_points']}"
            )

    print(
        f">> Hoàn tất ingest {res['total_chunks']} chunk ({len(res['completed_domains'])} domain) "
        f"từ silver/markdown/ vào '{collection_name}'."
    )
    return {
        "chosen_date": chosen_date,
        "docs_loaded": res["docs_loaded"],
        "completed_domains": res["completed_domains"],
        "total_chunks": res["total_chunks"],
        "prune_summary": prune_summary,
        "dry_run": False,
    }


def sync_qdrant_gold_payloads(
    qdrant_client: QdrantClient | None = None,
    s3_client: Any | None = None,
    bucket_name: str | None = None,
    collection_name: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Synchronize Gold mart_competition_explorer metadata onto existing Qdrant points (0 embedding tokens).

    Also removes stale Bronze v1 points without Gold mapping and deduplicates multi-source http:// aliases
    so each Gold competition has one clean set of Silver+Gold chunks.
    """
    active_bucket = (bucket_name or settings.bucket_name).strip()
    if not active_bucket:
        raise RuntimeError("BUCKET_NAME is required to read gold/mart_competition_explorer.parquet.")

    s3 = s3_client or settings.create_r2_client()
    qc = qdrant_client or QdrantClient(
        url=settings.get_qdrant_url(),
        api_key=settings.get_qdrant_api_key(),
        timeout=30,
    )
    target_collection = collection_name or settings.get_qdrant_collection()
    embedding_dim = int(os.getenv("CLOUDFLARE_EMBEDDING_DIM", "1024"))
    ensure_collection(qc, None, target_collection, embedding_dim)

    gold_by_url, gold_by_domain = load_gold_explorer_metadata(s3, active_bucket)
    if not gold_by_url:
        raise RuntimeError("Gold mart_competition_explorer.parquet returned 0 competitions; aborting sync.")

    gold_by_name: dict[str, dict[str, Any]] = {
        rec["competition_name"].strip().lower(): rec
        for rec in gold_by_url.values()
        if rec.get("competition_name")
    }

    # Scroll all existing points in Qdrant
    all_points: list[Any] = []
    offset = None
    while True:
        batch, offset = qc.scroll(
            collection_name=target_collection,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        all_points.extend(batch)
        if offset is None:
            break

    stale_ids: list[Any] = []
    matched_groups: dict[str, dict[tuple[str, str], list[tuple[Any, dict[str, Any]]]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for pt in all_points:
        payload = pt.payload or {}
        meta = dict(payload.get("metadata") or {})
        raw_url = str(meta.get("canonical_url") or meta.get("source_url") or "").strip()
        norm_url = normalize_canonical_url(raw_url, str(meta.get("competition_name") or "")) if raw_url else ""
        domain = str(meta.get("domain") or "").strip().lower()
        domain_no_www = domain[4:] if domain.startswith("www.") else domain
        comp_name_key = str(meta.get("competition_name") or "").strip().lower()
        layer = meta.get("layer")

        gold_rec = (
            gold_by_url.get(norm_url)
            or gold_by_domain.get(domain_no_www)
            or gold_by_name.get(comp_name_key)
        )
        if not gold_rec or layer is None:
            stale_ids.append(pt.id)
            continue

        ckey = gold_rec["competition_key"]
        matched_groups[ckey][(domain, raw_url)].append((pt.id, meta))

    duplicate_ids: list[Any] = []
    updates_by_ckey: dict[str, tuple[dict[str, Any], list[Any]]] = {}

    for ckey, src_groups in matched_groups.items():
        first_id, first_meta = next(iter(next(iter(src_groups.values()))))
        raw_first = str(first_meta.get("canonical_url") or first_meta.get("source_url") or "")
        gold_rec = (
            gold_by_url.get(normalize_canonical_url(raw_first))
            or gold_by_domain.get(str(first_meta.get("domain") or "").lower().removeprefix("www."))
            or gold_by_name.get(str(first_meta.get("competition_name") or "").strip().lower())
        )
        assert gold_rec is not None
        canonical_host = urlparse(gold_rec["canonical_url"]).netloc.lower().removeprefix("www.")

        def _group_rank(
            item: tuple[tuple[str, str], list[tuple[Any, dict[str, Any]]]],
            target_host: str = canonical_host,
        ) -> tuple[int, int, int]:
            (grp_domain, grp_url), grp_pts = item
            grp_host = grp_domain.removeprefix("www.")
            is_https = 1 if grp_url.lower().startswith("https://") else 0
            host_match = 1 if grp_host == target_host else 0
            return (host_match, is_https, len(grp_pts))

        ranked = sorted(src_groups.items(), key=_group_rank, reverse=True)
        _, keep_pts = ranked[0]
        for _, dup_pts in ranked[1:]:
            duplicate_ids.extend(pid for pid, _ in dup_pts)

        gold_patch = {
            "competition_key": ckey,
            "competition_name": gold_rec["competition_name"],
            "canonical_url": gold_rec["canonical_url"],
            "source_url": gold_rec["canonical_url"],
            "domain": urlparse(gold_rec["canonical_url"]).netloc.lower() or first_meta.get("domain"),
            "domain_groups": gold_rec["domain_groups"],
            "domain_slugs": gold_rec["domain_slugs"],
            "mode_canonical": gold_rec["mode_canonical"],
            "is_free": gold_rec["is_free"],
            "total_prize_vnd": gold_rec["total_prize_vnd"],
            "has_scholarship": gold_rec["has_scholarship"],
            "registration_status": gold_rec["registration_status"],
            "registration_deadline_raw": gold_rec["registration_deadline_raw"],
            "team_size_min": gold_rec["team_size_min"],
            "team_size_max": gold_rec["team_size_max"],
            "team_profile": gold_rec["team_profile"],
            "gold_enriched": True,
            "layer": "silver+gold",
        }
        updates_by_ckey[ckey] = (gold_patch, [pid for pid, _ in keep_pts])

    delete_ids = stale_ids + duplicate_ids
    updated_count = sum(len(pids) for _, pids in updates_by_ckey.values())

    if not dry_run:
        if delete_ids:
            qc.delete(
                collection_name=target_collection,
                points_selector=PointIdsList(points=delete_ids),
            )
        for gold_patch, pids in updates_by_ckey.values():
            qc.set_payload(
                collection_name=target_collection,
                payload=gold_patch,
                points=pids,
                key="metadata",
            )

    summary = {
        "collection": target_collection,
        "dry_run": dry_run,
        "scanned_points": len(all_points),
        "gold_competitions_matched": len(matched_groups),
        "updated_points": updated_count,
        "deleted_stale_v1_points": len(stale_ids),
        "deleted_duplicate_points": len(duplicate_ids),
        "remaining_points": len(all_points) - len(delete_ids),
    }
    print(f">> Qdrant Gold Payload Sync Summary: {json.dumps(summary, ensure_ascii=False)}")
    return summary


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ACDP v2 Silver-to-Qdrant Vector Ingestion")
    parser.add_argument("--date", type=str, default=None, help="Target Silver date (YYYY-MM-DD)")
    parser.add_argument("--dry-run", action="store_true", help="Load Silver Markdown only without embedding/upsert")
    parser.add_argument("--max-docs", type=int, default=0, help="Optional cap on Silver documents to ingest")
    parser.add_argument(
        "--sync-gold-payloads",
        action="store_true",
        help="Sync Gold mart metadata onto existing Qdrant points and remove stale/duplicate points (0 embedding cost)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    if args.sync_gold_payloads:
        sync_qdrant_gold_payloads(dry_run=args.dry_run)
        return
    ingest(target_date=args.date, dry_run=args.dry_run, max_docs=args.max_docs)


if __name__ == "__main__":
    main()
