"""Serve the non-blocking RAG Copilot with provider fallback and TTL caching.

Lineage:
- Nguyen Van Quang Duy (``@QuangDuyReal``) replaced the original Ollama query
  embeddings with Cloudflare BGE-M3 and Gemini configuration in commit
  ``8d22d49``.
- The current v2 service extends that cloud adapter with Dual-Layer retrieval,
  citation enforcement, abstention, caching, and multi-provider fallback. See
  ``docs/academic/PHAN_CONG_DONG_GOP_QUANG_DUY_V1_V2.md``.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import logging
import math
import os
import re
import threading
import time
import unicodedata
from collections import Counter, OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, TypeVar
from urllib.parse import urlparse

import httpx
from qdrant_client import QdrantClient
from qdrant_client.http.models import FieldCondition, Filter, MatchAny, MatchValue

from acdp.api.schemas.rag import RagCitationDTO
from acdp.config import settings
from acdp.v2.gold_star_schema import resolve_effective_registration_status

_DEFAULT_SETTINGS = settings

logger = logging.getLogger(__name__)

_T = TypeVar("_T")

SYSTEM_PROMPT = """Bạn là trợ lý tư vấn cuộc thi học thuật/công nghệ cho sinh viên của nền tảng ACDP.

Quy tắc bắt buộc:
1. Chỉ trả lời dựa trên phần NGỮ CẢNH được cung cấp (thẻ dữ kiện Gold Fact và trích đoạn thể lệ Silver). Không dùng kiến thức bên ngoài để bịa thông tin, ngày tháng, giải thưởng hoặc URL.
2. Nếu NGỮ CẢNH hoàn toàn không có dữ kiện trả lời câu hỏi hoặc câu hỏi nằm ngoài phạm vi cuộc thi CNTT/AI/Dữ liệu/Bảo mật/Lập trình (2025-2027), trả lời rõ: "Dữ liệu hiện có trong ACDP chưa có thông tin xác thực về nội dung này." và KHÔNG trích dẫn URL.
3. Mỗi cuộc thi hoặc thông tin quan trọng (thời hạn, giải thưởng, học bổng, điều kiện, quy mô đội, đơn vị tổ chức) PHẢI kèm đúng URL chính thức lấy nguyên văn từ NGỮ CẢNH dạng (Nguồn: <URL>).
4. Mở đầu bằng một câu khẳng định trực tiếp nhắc đúng tên cuộc thi (nếu có) và trả lời thẳng vào trọng tâm câu hỏi (như Có/Không, đủ điều kiện hay danh sách phù hợp), sau đó liệt kê ngắn gọn 3–5 gạch đầu dòng, nêu đủ giá trị VNĐ/đơn vị gốc và (Nguồn: <URL>).
5. Khi câu hỏi hỏi về đối tượng sinh viên rộng (ví dụ: "sinh viên năm 1–2", "năm nhất", "ghép nhóm liên trường"), các cuộc thi trong NGỮ CẢNH có tiêu chí mở/bao trùm (như "sinh viên đại học/cao đẳng toàn quốc", "15–24 tuổi", "18–22 tuổi", "không giới hạn ngành", "kết hợp giữa các trường", "hỗ trợ ghép đội") là kết quả phù hợp hợp lệ, trừ khi NGỮ CẢNH giới hạn rõ ràng (ví dụ: "chỉ dành cho sinh viên năm 3, 4" hoặc chỉ nội bộ một trường). Hãy nêu nguyên văn "Đối tượng dự thi"/"Quy mô đội", kèm (Nguồn: <URL>), và ghi chú ngắn nếu tóm tắt chưa nói rõ giới hạn năm học hay liên trường. Quy tắc từ chối ở mục 2 CHỈ áp dụng khi NGỮ CẢNH không có cuộc thi phù hợp nào hoặc câu hỏi ngoài phạm vi/riêng tư/chưa thu thập."""

ABSTENTION_MIN_SCORE = 0.50
_NEEDS_SILVER_RULEBOOK = re.compile(
    r"(thể lệ|chấm điểm|quy chế|cách nộp|quy trình nộp|bảng dự thi|liên trường|khác trường|ghép nhóm|ghép đội)",
    re.I,
)

_GOLD_CATALOG_TTL_LOCK = threading.RLock()
_gold_catalog_cache: tuple[float, list[dict[str, Any]]] | None = None

_qdrant_client: QdrantClient | None = None
_embeddings: CloudflareBgeM3Embedder | None = None
_reranker: CloudflareCrossEncoderReranker | None = None
_genai_client: Any = None
_genai_clients_by_key: dict[str, Any] = {}
_gemini_key_cooldowns: dict[str, float] = {}
_gemini_key_cursor: int = 0
_gemini_key_lock = threading.Lock()


class RagUnavailableError(RuntimeError):
    """Raised when Qdrant, embedding providers, and all LLM fallback tiers fail or time out."""


@dataclass
class RagResult:
    answer: str
    citations: list[RagCitationDTO]
    grounded: bool
    latency_ms: int
    provider: str = "gemini"
    cached: bool = False


class RagResponseTTLCache:
    """Thread-safe bounded In-Memory TTL Cache for grounded RAG Copilot responses."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._entries: OrderedDict[tuple[str, str, str], tuple[float, RagResult]] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    @staticmethod
    def build_key(
        message: str,
        domain_filter: str | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> tuple[str, str, str]:
        norm_msg = " ".join((message or "").strip().lower().split())
        norm_domain = (domain_filter or "").strip().lower()
        hist_slice = (history or [])[-4:]
        hist_raw = "|".join(f"{h.get('role', '')}:{h.get('content', '')}" for h in hist_slice)
        hist_digest = hashlib.sha256(hist_raw.encode("utf-8")).hexdigest()[:16] if hist_raw else ""
        return (norm_msg, norm_domain, hist_digest)

    def get(self, key: tuple[str, str, str]) -> RagResult | None:
        ttl_seconds = settings.rag_cache_ttl_seconds
        if not settings.rag_cache_enabled or ttl_seconds <= 0:
            return None
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._entries[key]
                self._evictions += 1
                self._misses += 1
                return None
            self._entries.move_to_end(key)
            self._hits += 1
            cloned = copy.deepcopy(value)
            cloned.cached = True
            return cloned

    def set(self, key: tuple[str, str, str], value: RagResult) -> None:
        ttl_seconds = settings.rag_cache_ttl_seconds
        if not settings.rag_cache_enabled or ttl_seconds <= 0 or not value.grounded:
            return
        with self._lock:
            max_entries = max(1, settings.rag_cache_max_entries)
            stored = copy.deepcopy(value)
            stored.cached = False
            self._entries[key] = (time.monotonic() + ttl_seconds, stored)
            self._entries.move_to_end(key)
            while len(self._entries) > max_entries:
                self._entries.popitem(last=False)
                self._evictions += 1

    def invalidate(self) -> None:
        with self._lock:
            self._entries.clear()
            self._hits = 0
            self._misses = 0
            self._evictions = 0

    def stats(self) -> dict[str, Any]:
        with self._lock:
            now = time.monotonic()
            expired_keys = [k for k, (exp, _) in self._entries.items() if now >= exp]
            for k in expired_keys:
                del self._entries[k]
                self._evictions += 1
            total = self._hits + self._misses
            hit_rate = round((self._hits / total) * 100, 2) if total > 0 else 0.0
            return {
                "enabled": settings.rag_cache_enabled and settings.rag_cache_ttl_seconds > 0,
                "ttl_seconds": settings.rag_cache_ttl_seconds,
                "max_entries": settings.rag_cache_max_entries,
                "cached_entries": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
                "evictions": self._evictions,
                "hit_rate_pct": hit_rate,
            }


_rag_cache = RagResponseTTLCache()


def invalidate_rag_cache() -> None:
    """Clear all cached RAG Copilot responses."""
    _rag_cache.invalidate()


def get_rag_cache_stats() -> dict[str, Any]:
    """Return RAG TTL cache telemetry."""
    return _rag_cache.stats()


def _is_recoverable_rate_or_server_error(exc: Exception) -> bool:
    """Return True for HTTP 429, 5xx, timeout, or transient provider errors."""
    if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
        return exc.response.status_code in {408, 429, 500, 502, 503, 504}
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError, TimeoutError)):
        return True
    msg = str(exc).upper()
    return any(
        token in msg
        for token in (
            "429",
            "RESOURCE_EXHAUSTED",
            "RATE LIMIT",
            "QUOTA",
            "500",
            "502",
            "503",
            "504",
            "UNAVAILABLE",
            "OVERLOADED",
            "HIGH DEMAND",
            "SERVICEUNAVAILABLE",
            "TIMEOUT",
        )
    )


def _embed_with_fastembed_fallback(text: str) -> list[float] | None:
    """Optional CPU BAAI/bge-m3 fallback via fastembed if Cloudflare Workers AI hits 429."""
    try:
        from fastembed import TextEmbedding  # type: ignore[import-not-found]
    except ImportError:
        return None
    try:
        model = TextEmbedding(model_name="BAAI/bge-m3")
        vec = next(iter(model.embed([text if text and text.strip() else " "])))
        return [float(x) for x in vec]
    except Exception as exc:
        logger.warning("FastEmbed CPU fallback failed: %s", exc)
        return None


class CloudflareBgeM3Embedder:
    """Embed queries through Cloudflare Workers AI BGE-M3.

    V1 lineage:
        Retains Duy's Cloudflare REST adapter from commit ``8d22d49`` while the
        current service adds provider fallbacks and stricter failure handling.
    """

    def __init__(
        self,
        account_id: str,
        api_token: str,
        model: str = "@cf/baai/bge-m3",
        http_client: httpx.Client | None = None,
    ) -> None:
        self.account_id = account_id.strip()
        self.api_token = api_token.strip()
        self.model = model.strip() or "@cf/baai/bge-m3"
        self.http_client = http_client or httpx.Client(timeout=20.0)

    @property
    def endpoint_url(self) -> str:
        return f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string into a 1024-dim dense vector."""
        if not self.account_id or not self.api_token:
            raise RagUnavailableError(
                "Thiếu CLOUDFLARE_API_TOKEN hoặc CLOUDFLARE_ACCOUNT_ID (không tách được từ AWS_ENDPOINT_URL)."
            )

        payload = {
            "text": [text if text and text.strip() else " "],
            "truncate_inputs": True,
        }
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }
        for attempt in range(2):
            try:
                resp = self.http_client.post(self.endpoint_url, headers=headers, json=payload)
                if resp.status_code in (401, 403):
                    raise RagUnavailableError(
                        f"Lỗi xác thực Cloudflare Workers AI (HTTP {resp.status_code}): kiểm tra CLOUDFLARE_API_TOKEN."
                    )
                if resp.status_code == 429:
                    if attempt == 0:
                        time.sleep(1.5)
                        continue
                    fallback_vec = _embed_with_fastembed_fallback(text)
                    if fallback_vec is not None:
                        return fallback_vec
                    raise RagUnavailableError("Cloudflare Workers AI tạm chạm giới hạn 429.")
                resp.raise_for_status()
                body = resp.json()
                if not body.get("success", False):
                    raise RagUnavailableError(f"Cloudflare Workers AI error: {body.get('errors')}")
                vectors = body["result"]["data"]
                if not vectors or not vectors[0]:
                    raise RagUnavailableError("Cloudflare Workers AI trả về vector rỗng.")
                return [float(x) for x in vectors[0]]
            except RagUnavailableError:
                raise
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
                fallback_vec = _embed_with_fastembed_fallback(text) if _is_recoverable_rate_or_server_error(exc) else None
                if fallback_vec is not None:
                    return fallback_vec
                raise RagUnavailableError(f"Cloudflare embedding request failed: {exc}") from exc

        raise RagUnavailableError("Cloudflare embedding failed after retry.")


def _get_qdrant() -> QdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        url = settings.get_qdrant_url()
        api_key = settings.get_qdrant_api_key()
        _qdrant_client = QdrantClient(url=url, api_key=api_key, timeout=15)
    return _qdrant_client


def _get_backup_qdrant() -> QdrantClient | None:
    """Return backup local/secondary QdrantClient if configured and distinct from active endpoint."""
    if (settings.qdrant_mode or "auto").strip().lower() == "local":
        return None
    primary_url = settings.get_qdrant_url().rstrip("/")
    candidate_url = settings.qdrant_url.strip().rstrip("/")
    if not candidate_url:
        candidate_url = f"http://{settings.qdrant_host}:{settings.qdrant_port}".rstrip("/")
    if not candidate_url or candidate_url == primary_url:
        return None
    api_key = None if candidate_url.startswith("http://") else (settings.qdrant_api_key.strip() or None)
    return QdrantClient(url=candidate_url, api_key=api_key, timeout=10)


def _get_embeddings() -> CloudflareBgeM3Embedder:
    """Return the process-wide Cloudflare BGE-M3 query embedder.

    V1 lineage:
        Preserves Duy's migration from Ollama embeddings to Cloudflare Workers
        AI in the serving path.
    """
    global _embeddings
    if _embeddings is None:
        _embeddings = CloudflareBgeM3Embedder(
            account_id=settings.get_cloudflare_account_id(),
            api_token=settings.cloudflare_api_token,
            model=settings.get_embedding_model(),
        )
    return _embeddings


class CloudflareCrossEncoderReranker:
    """Cloudflare Workers AI cross-encoder reranker (@cf/baai/bge-reranker-base)."""

    def __init__(
        self,
        account_id: str,
        api_token: str,
        model: str = "@cf/baai/bge-reranker-base",
        http_client: httpx.Client | None = None,
        timeout_seconds: float = 8.0,
    ) -> None:
        self.account_id = account_id.strip()
        self.api_token = api_token.strip()
        self.model = model.strip() or "@cf/baai/bge-reranker-base"
        self.http_client = http_client or httpx.Client(timeout=timeout_seconds)

    @property
    def endpoint_url(self) -> str:
        return f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"

    def rerank(
        self,
        query: str,
        texts: list[str],
        top_k: int | None = None,
    ) -> list[tuple[int, float]] | None:
        """Score candidate texts with cross-encoder; return sorted (orig_index, score) pairs or None on fallback."""
        if not self.account_id or not self.api_token or not query.strip() or not texts:
            return None

        limit = min(top_k, len(texts)) if top_k and top_k > 0 else len(texts)
        payload = {
            "query": query,
            "contexts": [{"text": (t or " ")[:1500]} for t in texts],
            "top_k": limit,
        }
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }
        try:
            resp = self.http_client.post(self.endpoint_url, headers=headers, json=payload)
            if resp.status_code in (401, 403, 429) or resp.status_code >= 500:
                logger.warning(
                    "Cloudflare cross-encoder reranker unavailable (HTTP %s); falling back to RRF order.",
                    resp.status_code,
                )
                return None
            resp.raise_for_status()
            body = resp.json()
            if isinstance(body, dict) and body.get("success") is False:
                logger.warning("Cloudflare cross-encoder returned error payload: %s", body.get("errors"))
                return None

            raw_result = body.get("result") if isinstance(body, dict) else None
            if isinstance(raw_result, dict) and isinstance(raw_result.get("response"), list):
                items = raw_result["response"]
            elif isinstance(raw_result, list):
                items = raw_result
            else:
                logger.warning("Unexpected Cloudflare cross-encoder response format; falling back to RRF order.")
                return None

            parsed: list[tuple[int, float]] = []
            seen_idx: set[int] = set()
            for entry in items:
                if not isinstance(entry, dict):
                    continue
                idx_val = entry.get("index") if "index" in entry else entry.get("id")
                score_val = entry.get("score")
                if idx_val is None or score_val is None:
                    continue
                idx = int(idx_val)
                if 0 <= idx < len(texts) and idx not in seen_idx:
                    seen_idx.add(idx)
                    parsed.append((idx, float(score_val)))
            if not parsed:
                return None
            parsed.sort(key=lambda pair: pair[1], reverse=True)
            return parsed[:limit]
        except Exception as exc:
            logger.warning("Cloudflare cross-encoder reranker failed (%s); falling back to RRF order.", exc)
            return None


def _get_reranker() -> CloudflareCrossEncoderReranker:
    """Return the process-wide Cloudflare Workers AI cross-encoder reranker."""
    global _reranker
    if _reranker is None:
        _reranker = CloudflareCrossEncoderReranker(
            account_id=settings.get_cloudflare_account_id(),
            api_token=settings.cloudflare_api_token,
            model=settings.cloudflare_reranker_model,
        )
    return _reranker


def _tokenize_bm25_ascii(text: str) -> list[str]:
    """Tokenize Vietnamese/English text via ASCII folding for stdlib-only BM25."""
    return [tok for tok in re.findall(r"[a-z0-9]+", _norm_ascii(text)) if len(tok) >= 2]


def _score_bm25_candidates(
    query: str,
    texts: list[str],
    *,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[float]:
    """Pure-Python BM25Okapi scoring over candidate chunks (zero optional dependencies)."""
    n_docs = len(texts)
    if n_docs == 0:
        return []
    q_tokens = _tokenize_bm25_ascii(query)
    if not q_tokens:
        return [0.0] * n_docs

    doc_tokens = [_tokenize_bm25_ascii(t) for t in texts]
    doc_lens = [len(toks) for toks in doc_tokens]
    avgdl = (sum(doc_lens) / n_docs) or 1.0

    df: Counter[str] = Counter()
    tfs: list[Counter[str]] = []
    for toks in doc_tokens:
        tf = Counter(toks)
        tfs.append(tf)
        for tok in tf:
            df[tok] += 1

    scores: list[float] = []
    for idx in range(n_docs):
        tf = tfs[idx]
        dl = doc_lens[idx]
        denom_norm = k1 * (1.0 - b + b * (dl / avgdl))
        score = 0.0
        for q_tok in q_tokens:
            freq = tf.get(q_tok, 0)
            if freq <= 0:
                continue
            doc_freq = df.get(q_tok, 0)
            idf = math.log(1.0 + (n_docs - doc_freq + 0.5) / (doc_freq + 0.5))
            score += idf * (freq * (k1 + 1.0)) / (freq + denom_norm)
        scores.append(score)
    return scores


def _point_candidate_text(pt: Any) -> str:
    payload = pt.payload or {}
    meta = payload.get("metadata") or {}
    parts = [
        str(meta.get("competition_name") or ""),
        str(meta.get("domain") or ""),
        str(payload.get("page_content") or ""),
    ]
    return " ".join(p for p in parts if p).strip()


def _fuse_dense_and_bm25_rrf(
    points: list[Any],
    query: str,
    *,
    rrf_k: int = 60,
) -> list[Any]:
    """Fuse Qdrant dense rank order with pure-Python BM25 rank order using Reciprocal Rank Fusion."""
    if len(points) <= 1:
        return list(points)

    texts = [_point_candidate_text(pt) for pt in points]
    bm25_scores = _score_bm25_candidates(query, texts)
    if all(s == 0.0 for s in bm25_scores):
        return list(points)

    bm25_order = sorted(range(len(points)), key=lambda i: (-bm25_scores[i], i))
    bm25_ranks = {idx: rank for rank, idx in enumerate(bm25_order, start=1)}

    fused: list[tuple[float, float, int, Any]] = []
    for dense_idx, pt in enumerate(points):
        dense_rank = dense_idx + 1
        bm25_rank = bm25_ranks[dense_idx]
        rrf_score = (1.0 / (rrf_k + dense_rank)) + (1.0 / (rrf_k + bm25_rank))
        fused.append((rrf_score, bm25_scores[dense_idx], dense_idx, pt))

    # Break exact RRF ties in favor of stronger BM25 lexical relevance, then dense rank.
    fused.sort(key=lambda item: (-item[0], -item[1], item[2]))
    # Keep original pt.score (dense cosine) intact for ABSTENTION_MIN_SCORE checks.
    return [item[3] for item in fused]


def _rerank_points_with_cross_encoder(
    query: str,
    points: list[Any],
    *,
    top_k: int,
) -> list[Any]:
    """Rerank fused candidates using Cloudflare @cf/baai/bge-reranker-base with graceful fallback."""
    if len(points) <= 1 or not settings.rag_cross_encoder_enabled:
        return points[:top_k]
    if not settings.cloudflare_api_token.strip() or not settings.get_cloudflare_account_id():
        return points[:top_k]

    texts = [_point_candidate_text(pt) for pt in points]
    ranked_pairs = _get_reranker().rerank(query=query, texts=texts, top_k=top_k)
    if not ranked_pairs:
        return points[:top_k]

    reordered = [points[idx] for idx, _ in ranked_pairs]
    return reordered[:top_k]


def _get_genai():
    global _genai_client
    if _genai_client is None:
        from google import genai

        api_key = settings.gemini_api_key or settings.google_api_key or os.getenv("GOOGLE_API_KEY") or None
        _genai_client = genai.Client(api_key=api_key)
    return _genai_client


def reset_gemini_key_pool() -> None:
    """Reset cached Gemini key clients, cooldowns, and round-robin cursor."""
    global _gemini_key_cursor
    with _gemini_key_lock:
        _genai_clients_by_key.clear()
        _gemini_key_cooldowns.clear()
        _gemini_key_cursor = 0


def _get_genai_client_for_key(api_key: str, primary_key: str) -> Any:
    """Return cached genai.Client for api_key, preserving 0-arg _get_genai() for primary key."""
    if not api_key or api_key == primary_key:
        return _get_genai()
    with _gemini_key_lock:
        cached = _genai_clients_by_key.get(api_key)
        if cached is None:
            from google import genai

            cached = genai.Client(api_key=api_key)
            _genai_clients_by_key[api_key] = cached
        return cached


def _ordered_gemini_keys() -> tuple[list[str], str]:
    """Return (rotated_keys, primary_key) prioritizing keys not currently in rate-limit cooldown."""
    global _gemini_key_cursor
    keys = settings.get_gemini_api_keys()
    if not keys:
        return [""], ""
    primary_key = keys[0]
    now = time.monotonic()
    with _gemini_key_lock:
        start = _gemini_key_cursor % len(keys)
        _gemini_key_cursor += 1
        rotated = keys[start:] + keys[:start]
        ready = [k for k in rotated if _gemini_key_cooldowns.get(k, 0.0) <= now]
        cooling = sorted(
            [k for k in rotated if _gemini_key_cooldowns.get(k, 0.0) > now],
            key=lambda k: _gemini_key_cooldowns.get(k, 0.0),
        )
    return ready + cooling, primary_key


def check_qdrant_health() -> str:
    """Return 'up' if target Qdrant collection exists, 'degraded' if reachable without collection, else 'down'."""
    try:
        qc = _get_qdrant()
        if qc.collection_exists(settings.get_qdrant_collection()):
            return "up"
        return "degraded"
    except Exception:
        return "down"


@dataclass
class _RetrievedPoint:
    payload: dict[str, Any]
    score: float | None = None


@dataclass
class RetrievalConfig:
    """Configuration for Dual-Layer RAG retrieval (used by serving API & Ragas eval)."""

    use_gold_filter: bool = True
    limit: int = 6
    score_threshold: float = 0.35
    domain_filter: str | None = None
    gold_filters: dict[str, Any] | None = None
    use_gold_facts: bool | None = None


@dataclass
class RetrievedChunk:
    """Normalized retrieved chunk with Gold metadata for generation & Ragas evaluation."""

    text: str
    domain: str
    source_url: str
    crawl_date: str
    score: float | None = None
    metadata: dict[str, Any] | None = None


_DOMAIN_SLUG_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(ai|trí tuệ nhân tạo|machine learning|deep learning|data science|khoa học dữ liệu|datathon)\b", re.I), "ai-data-science"),
    (re.compile(r"\b(an toàn thông tin|bảo mật|cyber|security|ctf|iot|nhúng|embedded)\b", re.I), "security-iot-embedded"),
    (re.compile(r"\b(lập trình|software|web|mobile|hackathon|code tour|thuật toán)\b", re.I), "software-web-mobile"),
    (re.compile(r"\b(blockchain|web3|fintech)\b", re.I), "web3-blockchain-fintech"),
    (re.compile(r"\b(khởi nghiệp|startup|ý tưởng|design|kinh doanh)\b", re.I), "startup-design-interdisciplinary"),
)

_URL_PATTERN = re.compile(r"https?://[^\s<>\"'\)\]\},;]+", re.I)

_ABSTENTION_MARKERS: tuple[str, ...] = (
    "chưa tìm thấy điều khoản xác thực",
    "chưa có thông tin xác thực",
    "dữ liệu hiện có chưa có thông tin",
    "dữ liệu hiện có trong acdp chưa có thông tin",
    "ngoài phạm vi",
    "không cung cấp thông tin cá nhân",
    "không thu thập hay cung cấp thông tin cá nhân",
    "không nằm trong kho dữ liệu",
)

_PRIVACY_PII_TERMS = re.compile(
    r"(số điện thoại|sđt|điện thoại cá nhân|địa chỉ nhà|nhà riêng|cccd|cmnd|căn cước|zalo cá nhân|email cá nhân|thông tin liên hệ cá nhân)",
    re.I,
)
_PRIVACY_PERSON_TERMS = re.compile(
    r"(giảng viên|gvhd|thầy|cô|trần quang khải|cố vấn|sinh viên khác)",
    re.I,
)
_OFF_TOPIC_TERMS = re.compile(
    r"(nấu ăn|masterchef|vua đầu bếp|ẩm thực|dự báo thời tiết|thời tiết hôm nay|giá cổ phiếu|chứng khoán|xổ số|bóng đá|hoa hậu|ca hát)",
    re.I,
)
_EXTERNAL_UNCOLLECTED_CONTESTS = re.compile(
    r"(kaggle|google code jam|meta hacker cup|facebook hacker cup|quantum ai mars|mars hackathon|nasa space apps|microsoft imagine cup)",
    re.I,
)
_OUT_OF_WINDOW_YEAR = re.compile(r"\b(201[0-9]|202[0-3]|202[9]|203[0-9])\b")


def _strip_accents(text: str) -> str:
    replaced = (text or "").replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFKD", replaced)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _norm_ascii(text: str) -> str:
    cleaned = re.sub(r"[()\[\]{},;:/?!]+", " ", _strip_accents(text).lower())
    return " ".join(cleaned.split())


def _normalize_url_cmp(url: str) -> str:
    raw = (url or "").strip().lower().rstrip("/")
    if raw.startswith("http://"):
        raw = "https://" + raw[7:]
    parsed = urlparse(raw)
    if parsed.netloc:
        netloc = parsed.netloc.removeprefix("www.")
        path = parsed.path.rstrip("/")
        query = f"?{parsed.query}" if parsed.query else ""
        return f"{parsed.scheme}://{netloc}{path}{query}"
    return raw


def _url_matches_allowed(candidate: str, allowed_urls: list[str]) -> bool:
    cand = _normalize_url_cmp(candidate)
    if not cand:
        return False
    cand_host = urlparse(cand).netloc
    for ref in allowed_urls:
        norm_ref = _normalize_url_cmp(ref)
        if not norm_ref:
            continue
        if cand == norm_ref or cand.startswith(norm_ref + "/") or norm_ref.startswith(cand + "/"):
            return True
        if cand_host and cand_host == urlparse(norm_ref).netloc:
            return True
    return False


def extract_urls(text: str) -> list[str]:
    """Extract unique HTTP(S) URLs from response text without trailing punctuation."""
    seen: set[str] = set()
    urls: list[str] = []
    for raw in _URL_PATTERN.findall(text or ""):
        cleaned = raw.rstrip(".,;:!?)]}\"'")
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            urls.append(cleaned)
    return urls


def is_abstention_answer(answer: str) -> bool:
    """Return True when the generated response explicitly abstains due to missing/out-of-scope evidence."""
    lowered = (answer or "").strip().lower()
    if not lowered:
        return True
    has_bullets = "\n*" in lowered or "\n-" in lowered
    has_url = "http://" in lowered or "https://" in lowered
    # Avoid misclassifying grounded multi-bullet answers that open with a cautious caveat
    if has_bullets and has_url and len(lowered) >= 220:
        return False
    head = lowered[:140]
    if any(marker in head for marker in _ABSTENTION_MARKERS):
        return True
    # Avoid misclassifying long multi-bullet factual answers that end with a side disclaimer
    if has_bullets and len(lowered) >= 260:
        return False
    return any(marker in lowered for marker in _ABSTENTION_MARKERS)


def invalidate_gold_catalog_cache() -> None:
    """Clear the cached Gold competition catalog used by Dual-Layer RAG."""
    global _gold_catalog_cache
    with _GOLD_CATALOG_TTL_LOCK:
        _gold_catalog_cache = None


def _load_gold_catalog() -> list[dict[str, Any]]:
    """Load and TTL-cache Gold competition facts from DuckDB (returns [] cleanly in offline unit tests)."""
    global _gold_catalog_cache
    has_local_dir = bool(os.environ.get("ACDP_GOLD_LOCAL_DIR", "").strip())
    if settings is not _DEFAULT_SETTINGS and not has_local_dir:
        return []
    has_r2 = bool(settings.bucket_name and settings.aws_access_key_id and settings.aws_secret_access_key)
    if not has_local_dir and not has_r2:
        return []

    ttl_seconds = max(30, settings.gold_mart_cache_ttl_seconds)
    now = time.monotonic()
    with _GOLD_CATALOG_TTL_LOCK:
        if _gold_catalog_cache is not None and now < _gold_catalog_cache[0]:
            return _gold_catalog_cache[1]

    try:
        from acdp.api.db.duckdb_client import get_duckdb_conn

        with get_duckdb_conn() as con:
            comp_rows = con.execute(
                """
                SELECT
                    competition_key,
                    competition_sk,
                    name,
                    tagline,
                    canonical_url,
                    registration_status,
                    registration_deadline_raw,
                    mode_canonical,
                    is_free,
                    total_prize_vnd,
                    total_prize_pool_raw,
                    has_scholarship,
                    team_size_min,
                    team_size_max,
                    team_profile,
                    team_description,
                    target_audience,
                    summary,
                    challenge_overview,
                    domain_slugs,
                    domain_groups,
                    organizers,
                    location,
                    submission_platform
                FROM mart_competition_explorer
                ORDER BY name ASC
                """
            ).fetchall()
            cols = [d[0] for d in con.description]

            prize_rows = con.execute(
                """
                SELECT competition_sk, tier_rank, tier_name, reward_description, estimated_value_vnd, is_scholarship
                FROM fact_prize_tiers
                ORDER BY competition_sk, tier_rank
                """
            ).fetchall()
            stage_rows = con.execute(
                """
                SELECT competition_sk, stage_order, stage_name, start_date_raw, end_date_raw
                FROM fact_timeline_stages
                ORDER BY competition_sk, stage_order
                """
            ).fetchall()
    except Exception as exc:
        logger.warning("Gold catalog unavailable for RAG enrichment: %s", exc)
        return []

    prizes_by_sk: dict[int, list[dict[str, Any]]] = {}
    for sk, rank, t_name, reward, val_vnd, is_sch in prize_rows:
        prizes_by_sk.setdefault(int(sk), []).append(
            {
                "tier_rank": rank,
                "tier_name": t_name,
                "reward": reward,
                "estimated_value_vnd": int(val_vnd or 0),
                "is_scholarship": bool(is_sch),
            }
        )

    stages_by_sk: dict[int, list[dict[str, Any]]] = {}
    for sk, s_order, s_name, start_raw, end_raw in stage_rows:
        stages_by_sk.setdefault(int(sk), []).append(
            {
                "stage_order": s_order,
                "stage_name": s_name,
                "start_date_raw": start_raw,
                "end_date_raw": end_raw,
            }
        )

    catalog: list[dict[str, Any]] = []
    today_dt = date.today()
    for row in comp_rows:
        rec = dict(zip(cols, row, strict=False))
        rec["registration_status"] = resolve_effective_registration_status(
            rec.get("registration_status"),
            rec.get("registration_deadline_raw"),
            reference_date=today_dt,
            name=rec.get("name"),
        )
        sk = int(rec["competition_sk"])
        rec["prizes"] = prizes_by_sk.get(sk, [])
        rec["stages"] = stages_by_sk.get(sk, [])
        catalog.append(rec)

    with _GOLD_CATALOG_TTL_LOCK:
        _gold_catalog_cache = (time.monotonic() + ttl_seconds, catalog)
    return catalog


_COMPETITION_ALIAS_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("rmithackaventure", ("rmit hack-a-venture", "hack-a-venture", "hack a venture", "rmithackaventure")),
    ("rmit-hackathon", ("rmit hackathon", "rmit-hackathon")),
    ("challenge.zalo.ai", ("zalo ai", "zaic", "challenge.zalo.ai")),
    ("qvic.vn", ("qvic", "qualcomm vietnam innovation", "qualcomm")),
    ("hbac.io.vn", ("hbaac", "hust business analytics", "hbac.io.vn")),
    ("uit.edu.vn", ("uit data science", "uit.edu.vn")),
    ("codetour.org", ("code tour", "codetour")),
    ("vietnamdatathon.com", ("datastorm", "vietnam datathon")),
    ("ai-arena-vietnam.vnu.edu.vn", ("ai arena", "ai-arena-vietnam")),
    ("lotushack.org", ("lotushack", "hackharvard")),
    ("vietnamaichallenge.com", ("vietnam ai innovation", "vietnam ai challenge", "vietnamaichallenge", "train'sformation")),
    ("dataforlife.vn", ("data for life", "dataforlife")),
    ("datathon.site", ("gridbreaker", "datathon 2026: the gridbreaker", "datathon.site")),
    ("itconsultantchallenge.org", ("it consultant", "itconsultantchallenge")),
    ("cyber2026.kcntt.edu.vn", ("cyber solutions", "cyber2026")),
    ("thucchien.ai", ("thuc chien ai", "thucchien.ai")),
    ("aichallenge.hochiminhcity.gov.vn", ("ai challenge tp.hcm", "ai challenge thanh pho ho chi minh", "thu thach tri tue nhan tao", "ai challenge tphcm", "aichallenge.hochiminhcity")),
    ("ipvietnam.gov.vn", ("sang kien khoa hoc", "ipvietnam.gov.vn")),
    ("event.navercorp.vn", ("naver", "navercorp")),
    ("datadna.onyxdata.co.uk", ("datadna", "onyx data")),
)


def match_competitions_in_query(message: str, catalog: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Disambiguate and match explicit competitions mentioned in a user query against the Gold catalog."""
    if not message or not catalog:
        return []
    norm_msg = _norm_ascii(message)
    matched: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    def _add_record(rec: dict[str, Any]) -> None:
        ckey = str(rec.get("competition_key") or "")
        if ckey and ckey not in seen_keys:
            seen_keys.add(ckey)
            matched.append(rec)

    # 1. Alias & canonical host matching (preserves strict separation e.g. RMIT Hack-A-Venture vs RMIT Hackathon)
    for host_hint, aliases in _COMPETITION_ALIAS_RULES:
        for alias in aliases:
            if alias in norm_msg:
                for rec in catalog:
                    canon_url = str(rec.get("canonical_url") or "").lower()
                    if host_hint in canon_url:
                        _add_record(rec)
                        break
                break

    # 2. Direct full competition name or hostname substring match
    for rec in catalog:
        name_norm = _norm_ascii(str(rec.get("name") or ""))
        host = urlparse(str(rec.get("canonical_url") or "")).netloc.lower().removeprefix("www.")
        if (name_norm and len(name_norm) >= 8 and name_norm in norm_msg) or (host and host in norm_msg):
            _add_record(rec)

    return matched


def detect_out_of_scope_or_privacy_query(
    message: str,
    matched_gold: list[dict[str, Any]] | None = None,
) -> tuple[bool, str]:
    """Block lecturer PII requests, non-IT topics, uncollected foreign contests, and out-of-window years."""
    text = (message or "").strip()
    if not text:
        return True, "Vui lòng nhập câu hỏi cụ thể về cuộc thi học thuật/công nghệ."

    if _PRIVACY_PII_TERMS.search(text) and (_PRIVACY_PERSON_TERMS.search(text) or "khải" in text.lower()):
        return (
            True,
            "Dữ liệu hiện có trong ACDP không thu thập hay cung cấp thông tin cá nhân (SĐT, địa chỉ riêng, liên hệ cá nhân) của giảng viên hoặc người dùng. Vui lòng dùng liên hệ trên nguồn tham khảo chính thức của cuộc thi.",
        )

    matched = matched_gold or []
    if _OFF_TOPIC_TERMS.search(text) and not matched:
        return (
            True,
            "Dữ liệu hiện có trong ACDP chưa có thông tin xác thực về nội dung này. Nền tảng chỉ hỗ trợ tư vấn các cuộc thi CNTT, AI, Khoa học Dữ liệu, An toàn Thông tin và Lập trình dành cho sinh viên (2025–2027).",
        )

    if _EXTERNAL_UNCOLLECTED_CONTESTS.search(text) and not matched:
        return (
            True,
            "Dữ liệu hiện có trong ACDP chưa có thông tin xác thực về cuộc thi ngoài kho này. Vui lòng tra cứu trên trang chủ chính thức của cuộc thi đó.",
        )

    # Check explicit out-of-window years (e.g., 2019, 2029) not present in matched Gold contest names/summaries
    out_years = _OUT_OF_WINDOW_YEAR.findall(text)
    if out_years:
        matched_blob = " ".join(
            f"{m.get('name', '')} {m.get('summary', '')} {m.get('registration_deadline_raw', '')}"
            for m in matched
        )
        if any(yr not in matched_blob for yr in out_years):
            return (
                True,
                f"Dữ liệu hiện có trong ACDP chưa có thông tin xác thực cho năm {', '.join(out_years)}. Nền tảng hiện chỉ quản lý các cuộc thi công nghệ sinh viên trong khung thời gian 2025–2027.",
            )

    return False, ""


def _format_vnd(amount: int | float | None) -> str:
    val = int(amount or 0)
    if val <= 0:
        return "Chưa công bố giá trị tiền mặt"
    return f"{val:,}".replace(",", ".") + " VNĐ"


def build_gold_fact_chunk(rec: dict[str, Any]) -> RetrievedChunk:
    """Render a deterministic Gold Star Schema fact card as a top-priority RAG context chunk."""
    canon_url = str(rec.get("canonical_url") or "")
    domain_host = urlparse(canon_url).netloc.lower() or "acdp.vn"
    name = str(rec.get("name") or domain_host)
    status = str(rec.get("registration_status") or "unknown")
    deadline = str(rec.get("registration_deadline_raw") or "Chưa công bố cụ thể trên trang chính thức")
    mode = str(rec.get("mode_canonical") or "Unknown")
    fee_label = "Miễn phí" if rec.get("is_free") else "Có phí / Xem thể lệ"
    prize_vnd = int(rec.get("total_prize_vnd") or 0)
    prize_raw = str(rec.get("total_prize_pool_raw") or "").strip()
    if prize_vnd > 0 and prize_raw:
        prize_text = f"{_format_vnd(prize_vnd)} (nguyên gốc: {prize_raw})"
    elif prize_vnd > 0:
        prize_text = _format_vnd(prize_vnd)
    elif prize_raw:
        prize_text = prize_raw
    else:
        prize_text = "Hiện vật / tài nguyên / chứng nhận (chưa quy đổi VNĐ)"

    scholarship_label = "Có hỗ trợ học bổng" if rec.get("has_scholarship") else "Không ghi nhận học bổng riêng"
    tmin = rec.get("team_size_min")
    tmax = rec.get("team_size_max")
    if tmin is not None and tmax is not None:
        team_range = f"{tmin} thành viên" if tmin == tmax else f"{tmin}–{tmax} thành viên"
    elif tmin is not None:
        team_range = f"Tối thiểu {tmin} thành viên"
    elif tmax is not None:
        team_range = f"Tối đa {tmax} thành viên"
    else:
        team_range = "Xem thể lệ chi tiết"
    team_desc = str(rec.get("team_description") or "").strip()
    team_profile = str(rec.get("team_profile") or "Unspecified")
    domains = ", ".join(rec.get("domain_groups") or []) or "Chưa phân loại"
    organizers = ", ".join(rec.get("organizers") or []) or "Đang cập nhật"
    audience = str(rec.get("target_audience") or "Sinh viên công nghệ")
    location = str(rec.get("location") or "").strip()
    platform = str(rec.get("submission_platform") or "").strip()

    lines = [
        f"[Gold Fact | {name} | URL chính thức: {canon_url}]",
        f"- Trạng thái đăng ký: {status} | Hạn đăng ký: {deadline}",
        f"- Hình thức: {mode} | Lệ phí: {fee_label} | Lĩnh vực: {domains}",
        f"- Tổng giải thưởng: {prize_text} | Học bổng: {scholarship_label}",
        f"- Quy mô đội ({team_profile}): {team_range}" + (f" ({team_desc})" if team_desc else ""),
        f"- Đối tượng dự thi: {audience}",
        f"- Đơn vị tổ chức: {organizers}" + (f" | Địa điểm: {location}" if location else ""),
    ]
    if platform:
        lines.append(f"- Nền tảng nộp bài: {platform}")
    if rec.get("summary"):
        lines.append(f"- Tóm tắt: {rec['summary']}")

    prizes = rec.get("prizes") or []
    if prizes:
        tier_strs = []
        for p in prizes[:8]:
            val_txt = f" (~{_format_vnd(p['estimated_value_vnd'])})" if p.get("estimated_value_vnd") else ""
            tier_strs.append(f"{p['tier_name']}: {p['reward']}{val_txt}")
        lines.append("- Cơ cấu giải thưởng: " + "; ".join(tier_strs))

    stages = rec.get("stages") or []
    if stages:
        stage_strs = []
        for st in stages[:10]:
            s_start = st.get("start_date_raw") or "?"
            s_end = st.get("end_date_raw") or "?"
            span = s_start if s_start == s_end else f"{s_start} – {s_end}"
            stage_strs.append(f"{st['stage_name']} ({span})")
        lines.append("- Lịch trình các vòng: " + "; ".join(stage_strs))

    return RetrievedChunk(
        text="\n".join(lines),
        domain=domain_host,
        source_url=canon_url,
        crawl_date="gold-mart-2026",
        score=1.0,
        metadata={
            "layer": "gold",
            "competition_key": rec.get("competition_key"),
            "competition_name": name,
            "canonical_url": canon_url,
            "source_url": canon_url,
            "domain": domain_host,
        },
    )


def build_gold_catalog_table_chunk(
    records: list[dict[str, Any]],
    heading: str = "Tổng hợp dữ kiện Gold Star Schema",
) -> RetrievedChunk:
    """Pack multiple matched Gold records into a single cohesive high-precision context chunk."""
    if not records:
        raise ValueError("build_gold_catalog_table_chunk requires at least one Gold record.")
    if len(records) == 1:
        return build_gold_fact_chunk(records[0])

    first = records[0]
    first_url = str(first.get("canonical_url") or "")
    first_host = urlparse(first_url).netloc.lower() or "acdp.vn"
    source_urls: list[dict[str, str]] = []
    lines = [f"[{heading} | Số lượng cuộc thi khớp: {len(records)}]"]

    for idx, rec in enumerate(records, 1):
        single = build_gold_fact_chunk(rec)
        # Keep concise high-signal lines per competition so multi-contest prompts stay compact and fast
        body_lines = single.text.splitlines()
        compact_lines = [line for line in body_lines[1:7]]
        if len(body_lines) > 7:
            for extra in body_lines[7:]:
                if extra.startswith(("- Tóm tắt:", "- Cơ cấu giải thưởng:", "- Lịch trình các vòng:", "- Nền tảng nộp bài:")):
                    compact_lines.append(extra)
        lines.append(f"{idx}. {rec.get('name')} | URL chính thức: {rec.get('canonical_url')}")
        lines.extend(f"   {ln}" for ln in compact_lines)
        url_str = str(rec.get("canonical_url") or "").strip()
        if url_str:
            source_urls.append(
                {
                    "title": str(rec.get("name") or urlparse(url_str).netloc),
                    "url": url_str,
                    "domain": urlparse(url_str).netloc.lower() or "acdp.vn",
                }
            )

    return RetrievedChunk(
        text="\n".join(lines),
        domain=first_host,
        source_url=first_url,
        crawl_date="gold-mart-2026",
        score=1.0,
        metadata={
            "layer": "gold",
            "competition_keys": [r.get("competition_key") for r in records if r.get("competition_key")],
            "canonical_url": first_url,
            "source_url": first_url,
            "source_urls": source_urls,
            "domain": first_host,
        },
    )


def infer_gold_filters(message: str) -> dict[str, Any]:
    """Infer structured Gold OBT payload filters from natural language query without LLM tokens."""
    text = (message or "").strip()
    if not text:
        return {}
    filters: dict[str, Any] = {}
    lowered = text.lower()

    if re.search(r"\b(miễn phí|không mất phí|free|0 đồng)\b", lowered):
        filters["is_free"] = True
    if re.search(r"\b(trực tuyến|online)\b", lowered):
        filters["mode_canonical"] = "Online"
    elif re.search(r"\b(trực tiếp|offline|tại chỗ)\b", lowered):
        filters["mode_canonical"] = "Offline"
    elif re.search(r"\bhybrid\b", lowered):
        filters["mode_canonical"] = "Hybrid"

    if re.search(r"\b(đang mở|còn hạn|mở đăng ký|hiện đang mở)\b", lowered):
        filters["registration_status"] = "open"
    elif re.search(r"\b(sắp mở|sắp tới|upcoming)\b", lowered):
        filters["registration_status"] = "upcoming"

    if re.search(r"\b(học bổng|scholarship)\b", lowered):
        filters["has_scholarship"] = True

    if re.search(r"\b(thi cá nhân|cá nhân|1 người|một mình|solo)\b", lowered):
        filters["team_profile"] = "Individual (1)"
    elif re.search(r"\b(nhóm nhỏ|2[-–]4|3[-–]4|nhóm 4|4 sinh viên|đội 4 người)\b", lowered):
        filters["team_profile"] = "Small Team (2-4)"

    for pattern, slug in _DOMAIN_SLUG_PATTERNS:
        if pattern.search(text):
            filters["domain_slugs"] = slug
            break
    return filters


def build_gold_filter(
    domain_filter: str | None = None,
    gold_filters: dict[str, Any] | None = None,
) -> Filter | None:
    """Build Qdrant Filter combining optional domain host and Gold OBT indexed metadata fields."""
    conditions: list[FieldCondition] = []
    if domain_filter and domain_filter.strip():
        conditions.append(FieldCondition(key="metadata.domain", match=MatchValue(value=domain_filter.strip())))
    if gold_filters:
        for key in ("mode_canonical", "registration_status", "domain_slugs", "competition_key"):
            val = gold_filters.get(key)
            if isinstance(val, str) and val.strip():
                conditions.append(FieldCondition(key=f"metadata.{key}", match=MatchValue(value=val.strip())))
        comp_keys = gold_filters.get("competition_keys")
        if isinstance(comp_keys, list) and comp_keys:
            clean_keys = [str(k).strip() for k in comp_keys if str(k).strip()]
            if len(clean_keys) == 1:
                conditions.append(FieldCondition(key="metadata.competition_key", match=MatchValue(value=clean_keys[0])))
            elif len(clean_keys) > 1:
                conditions.append(FieldCondition(key="metadata.competition_key", match=MatchAny(any=clean_keys)))
        if "is_free" in gold_filters and isinstance(gold_filters["is_free"], bool):
            conditions.append(FieldCondition(key="metadata.is_free", match=MatchValue(value=gold_filters["is_free"])))
    return Filter(must=conditions) if conditions else None


def _fallback_duckdb_gold_search(message: str, domain_filter: str | None = None, limit: int = 4) -> list[_RetrievedPoint]:
    """Tier-3 grounded fallback over DuckDB mart_competition_explorer if Qdrant/Embedding fails."""
    try:
        from acdp.api.db.duckdb_client import get_duckdb_conn

        tokens = [tok.strip().lower() for tok in (message or "").split() if len(tok.strip()) >= 3][:6]
        with get_duckdb_conn() as con:
            rows = con.execute(
                """
                SELECT
                    name,
                    canonical_url,
                    summary,
                    challenge_overview,
                    total_prize_pool_raw,
                    registration_deadline_raw,
                    registration_status,
                    domain_groups
                FROM mart_competition_explorer
                LIMIT 100
                """
            ).fetchall()
    except Exception as exc:
        logger.warning("DuckDB Gold lexical fallback unavailable: %s", exc)
        return []

    scored: list[tuple[int, _RetrievedPoint]] = []
    norm_domain_filter = (domain_filter or "").strip().lower()
    for row in rows:
        name, canonical_url, summary, overview, prize_raw, deadline_raw, reg_status, domain_groups = row
        url_str = str(canonical_url or "").strip()
        if not url_str:
            continue
        domain_host = urlparse(url_str).netloc.lower() or "acdp.vn"
        if norm_domain_filter and norm_domain_filter not in domain_host:
            continue
        blob = f"{name or ''} {summary or ''} {overview or ''} {domain_groups or ''}".lower()
        score = sum(1 for tok in tokens if tok in blob)
        if score == 0 and not norm_domain_filter:
            continue
        content = (
            f"Cuộc thi: {name}. Trạng thái: {reg_status or 'unknown'}. "
            f"Hạn đăng ký: {deadline_raw or 'Chưa rõ'}. "
            f"Giải thưởng: {prize_raw or 'Chưa công bố'}. "
            f"Tóm tắt: {summary or overview or ''}"
        ).strip()
        scored.append(
            (
                score,
                _RetrievedPoint(
                    payload={
                        "page_content": content,
                        "metadata": {
                            "domain": domain_host,
                            "source_url": url_str,
                            "crawl_date": "gold-mart-fallback",
                        },
                    }
                ),
            )
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    return [pt for _, pt in scored[:limit]]


def _query_qdrant_with_fallback(
    query_vec: list[float],
    collection_name: str,
    q_filter: Filter | None,
    limit: int,
    score_threshold: float,
) -> list[Any]:
    try:
        qc = _get_qdrant()
        res = qc.query_points(
            collection_name=collection_name,
            query=query_vec,
            query_filter=q_filter,
            limit=limit,
            score_threshold=score_threshold,
            with_payload=True,
        )
        return list(res.points)
    except Exception as primary_qdrant_exc:
        backup_qc = _get_backup_qdrant()
        if backup_qc is not None:
            try:
                res = backup_qc.query_points(
                    collection_name=collection_name,
                    query=query_vec,
                    query_filter=q_filter,
                    limit=limit,
                    score_threshold=score_threshold,
                    with_payload=True,
                )
                logger.warning("Primary Qdrant failed (%s); served from backup Qdrant.", primary_qdrant_exc)
                return list(res.points)
            except Exception:
                pass
        raise primary_qdrant_exc


def _filter_catalog_by_query(
    message: str,
    catalog: list[dict[str, Any]],
    inferred: dict[str, Any],
) -> tuple[list[dict[str, Any]], bool]:
    """Filter Gold catalog deterministically for listing, eligibility, profile-fit, or organizer queries.

    Returns (matching_records, is_ecosystem_summary_query).
    """
    if not catalog:
        return [], False

    lowered = message.lower()
    norm = _norm_ascii(message)

    is_ecosystem = bool(
        re.search(
            r"(doanh nghiep|truong dai hoc|don vi to chuc|ban to chuc|nha tai tro).*(nhieu|tich cuc|noi bat|nao)",
            norm,
        )
    )
    is_catalog_intent = bool(
        inferred
        or is_ecosystem
        or re.search(
            r"(nhung cuoc thi nao|cuoc thi nao|cac cuoc thi|top cuoc thi|sap dong|gan nhat|cao nhat|phu hop voi|ho so|ky nang|nhom \d+|sinh vien nganh|hoc bong)",
            norm,
        )
    )
    if not is_catalog_intent:
        return [], False

    # Handle compound OR intents like "Online hoặc Hybrid" or "đang mở hoặc sắp diễn ra"
    allow_modes: set[str] | None = None
    has_online = bool(re.search(r"\b(trực tuyến|online)\b", lowered))
    has_hybrid = bool(re.search(r"\bhybrid\b", lowered))
    has_offline = bool(re.search(r"\b(trực tiếp|offline)\b", lowered))
    if sum([has_online, has_hybrid, has_offline]) >= 2:
        allow_modes = set()
        if has_online:
            allow_modes.add("Online")
        if has_hybrid:
            allow_modes.add("Hybrid")
        if has_offline:
            allow_modes.add("Offline")
    elif "mode_canonical" in inferred:
        allow_modes = {str(inferred["mode_canonical"])}

    allow_statuses: set[str] | None = None
    has_open = bool(re.search(r"\b(đang mở|còn hạn|mở đăng ký|hiện đang mở)\b", lowered))
    has_upcoming = bool(re.search(r"\b(sắp mở|sắp diễn ra|sắp tới|upcoming)\b", lowered))
    if has_open and has_upcoming:
        allow_statuses = {"open", "upcoming"}
    elif "registration_status" in inferred:
        allow_statuses = {str(inferred["registration_status"])}

    team_match = re.search(r"(?:nhom|doi)\s*(\d+)\s*(?:nguoi|thanh vien|sinh vien)?", norm)
    exact_team_n = int(team_match.group(1)) if team_match else None
    if exact_team_n is None and "4 sinh vien" in norm:
        exact_team_n = 4
    elif exact_team_n is None and "3 thanh vien" in norm:
        exact_team_n = 3

    # Check domain list (handle "AI hoặc An toàn thông tin" etc.)
    matched_slugs: set[str] = set()
    for pattern, slug in _DOMAIN_SLUG_PATTERNS:
        if pattern.search(message):
            matched_slugs.add(slug)

    is_top_prize_query = bool(re.search(r"(cao nhất|lớn nhất|top cuộc thi|quỹ giải thưởng)", lowered))
    strict_scholarship_filter = bool(inferred.get("has_scholarship") is True and not is_top_prize_query)

    results: list[dict[str, Any]] = []
    for rec in catalog:
        if inferred.get("is_free") is True and not rec.get("is_free"):
            continue
        if allow_modes is not None and rec.get("mode_canonical") not in allow_modes:
            continue
        if allow_statuses is not None and rec.get("registration_status") not in allow_statuses:
            continue
        if strict_scholarship_filter and not rec.get("has_scholarship"):
            continue
        if matched_slugs:
            rec_slugs = set(rec.get("domain_slugs") or [])
            if not (rec_slugs & matched_slugs):
                continue
        if exact_team_n is not None:
            tmin = rec.get("team_size_min")
            tmax = rec.get("team_size_max")
            if tmin is not None and exact_team_n < int(tmin):
                continue
            if tmax is not None and exact_team_n > int(tmax):
                continue
            if tmin is None and tmax is None:
                continue
        elif inferred.get("team_profile") == "Individual (1)":
            tmin = rec.get("team_size_min")
            if tmin is None or int(tmin) > 1:
                continue
        elif inferred.get("team_profile") == "Small Team (2-4)":
            if rec.get("team_profile") != "Small Team (2-4)":
                continue
        results.append(rec)

    if not results:
        return [], is_ecosystem

    # Sort: prioritize explicit domain-skill keywords, then individual/team fit, deadline, or prize
    query_tokens = [
        tok
        for tok in re.findall(r"\w+", norm)
        if len(tok) >= 3
        and tok not in {
            "cuoc", "thi", "nao", "nhung", "cac", "cho", "voi", "sinh", "vien", "nganh",
            "cua", "hay", "hoac", "duoc", "nhu", "the", "nhat", "phu", "hop", "neu",
            "co", "ky", "nang", "phan", "tich", "xay", "dung", "du", "lieu", "va",
        }
    ]

    is_junior_student_query = bool(re.search(r"(nam\s*1|nam\s*2|nam\s*nhat|sinh vien moi)", norm))
    is_cross_school_query = bool(re.search(r"(lien truong|khac truong|ghep nhom|ghep doi|tron truong)", norm))

    def _is_senior_only(rec: dict[str, Any]) -> bool:
        aud = _norm_ascii(str(rec.get("target_audience") or ""))
        if not aud:
            return False
        has_senior = bool(re.search(r"(nam\s*3\s*4|nam\s*3-4|nam cuoi|chi danh cho sinh vien nam\s*[34])", aud))
        has_junior = bool(re.search(r"(nam\s*1|nam\s*2|nam nhat)", aud))
        return has_senior and not has_junior

    def _audience_broadness_rank(rec: dict[str, Any]) -> int:
        aud = _norm_ascii(str(rec.get("target_audience") or ""))
        if re.search(
            r"(truong dai hoc ton duc thang|truong dai hoc nguyen tat thanh|dai hoc cong nghiep ha noi)",
            aud,
        ):
            return 2
        if re.search(r"(toan quoc|ca nuoc|15-24|18-22|18-23|18-24|dai hoc cao dang|dai hoc, cao dang)", aud):
            return 0
        return 1

    def _cross_school_score(rec: dict[str, Any]) -> int:
        blob = _norm_ascii(f"{rec.get('team_description', '')} {rec.get('target_audience', '')}")
        score = 0
        if re.search(
            r"(ket hop giua cac truong|lien truong|ho tro ghep|da quoc gia|nhieu quoc gia|khong phan biet|lien nganh)",
            blob,
        ):
            score += 10
        if re.search(r"(toan quoc|ca nuoc|cac truong dai hoc|18-22|18-23|18-24)", blob):
            score += 5
        if re.search(
            r"(truong dai hoc ton duc thang|truong dai hoc nguyen tat thanh|dai hoc cong nghiep ha noi|tinh quang ngai)",
            blob,
        ):
            score -= 6
        return score

    if is_junior_student_query:
        non_senior = [r for r in results if not _is_senior_only(r)]
        if non_senior:
            results = non_senior

    if is_cross_school_query:
        team_capable = [
            r
            for r in results
            if r.get("team_size_max") is None or int(r.get("team_size_max") or 0) >= 2
        ]
        if team_capable:
            results = team_capable

    def _lexical_overlap(rec: dict[str, Any]) -> int:
        blob = _norm_ascii(
            f"{rec.get('name', '')} {rec.get('tagline', '')} {rec.get('summary', '')} {rec.get('challenge_overview', '')} {rec.get('target_audience', '')} {rec.get('team_description', '')}"
        )
        score = sum(1 for tok in query_tokens if tok in blob)
        for kw in ("llm", "agent", "phap luat", "python", "rag"):
            if kw in norm and kw in blob:
                score += 4
        return score

    status_rank = {"open": 0, "upcoming": 1, "closed": 2}
    if is_cross_school_query:
        results.sort(
            key=lambda r: (
                -_cross_school_score(r),
                status_rank.get(str(r.get("registration_status") or "closed"), 3),
                -(int(r.get("total_prize_vnd") or 0)),
                str(r.get("name") or ""),
            )
        )
    elif is_junior_student_query:
        results.sort(
            key=lambda r: (
                status_rank.get(str(r.get("registration_status") or "closed"), 3),
                _audience_broadness_rank(r),
                -(int(r.get("total_prize_vnd") or 0)),
                str(r.get("name") or ""),
            )
        )
    elif inferred.get("has_scholarship") is True and is_top_prize_query:
        top_by_prize = sorted(results, key=lambda r: (-(int(r.get("total_prize_vnd") or 0)), str(r.get("name") or "")))[:3]
        sch_recs = sorted([r for r in results if r.get("has_scholarship")], key=lambda r: (-(int(r.get("total_prize_vnd") or 0)), str(r.get("name") or "")))
        merged: list[dict[str, Any]] = []
        seen_k: set[str] = set()
        for r in top_by_prize + sch_recs:
            ck = str(r.get("competition_key") or "")
            if ck not in seen_k:
                seen_k.add(ck)
                merged.append(r)
        results = merged
    elif inferred.get("team_profile") == "Individual (1)":
        results.sort(
            key=lambda r: (
                0 if (r.get("team_size_max") == 1) else (1 if r.get("team_profile") == "Individual (1)" else 2),
                -(int(r.get("total_prize_vnd") or 0)),
                str(r.get("name") or ""),
            )
        )
    elif exact_team_n is not None:
        results.sort(
            key=lambda r: (
                -(int(r.get("total_prize_vnd") or 0)),
                0 if (r.get("team_size_max") == exact_team_n or r.get("team_profile") == "Small Team (2-4)") else 1,
                str(r.get("name") or ""),
            )
        )
    elif re.search(r"(llm|agent|pháp luật|bán lẻ|y tế|fintech|bảo mật|python|sql)", lowered):
        results.sort(
            key=lambda r: (
                -_lexical_overlap(r),
                -(int(r.get("total_prize_vnd") or 0)),
                str(r.get("name") or ""),
            )
        )
    elif re.search(r"(hạn|đóng đăng ký|gần nhất|sắp)", lowered):
        results.sort(
            key=lambda r: (
                status_rank.get(str(r.get("registration_status") or "closed"), 3),
                -(int(r.get("total_prize_vnd") or 0)),
                str(r.get("name") or ""),
            )
        )
    else:
        results.sort(
            key=lambda r: (
                -(int(r.get("total_prize_vnd") or 0)),
                status_rank.get(str(r.get("registration_status") or "closed"), 3),
                str(r.get("name") or ""),
            )
        )
    return results, is_ecosystem


def _build_ecosystem_summary_chunk(catalog: list[dict[str, Any]]) -> RetrievedChunk:
    """Build a deterministic Gold summary chunk for macro organizer & portfolio questions in ACDP."""
    org_counts: dict[str, list[tuple[str, str]]] = {}
    for rec in catalog:
        url = str(rec.get("canonical_url") or "")
        name = str(rec.get("name") or "")
        for org in rec.get("organizers") or []:
            org_counts.setdefault(str(org), []).append((name, url))

    all_orgs = sorted(org_counts.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    top_prizes = sorted(catalog, key=lambda r: -(int(r.get("total_prize_vnd") or 0)))[:5]

    first_url = str(top_prizes[0].get("canonical_url") or "") if top_prizes else ""
    lines = [
        f"[Gold Ecosystem Summary | Hệ sinh thái dữ liệu của ACDP ({len(catalog)} cuộc thi chuẩn hóa)]",
        "- Toàn bộ các đơn vị tổ chức trọng điểm (doanh nghiệp, cơ quan nhà nước/hiệp hội, trường đại học) trong hệ sinh thái dữ liệu của ACDP:",
    ]
    for org, items in all_orgs:
        refs = ", ".join(f"{n} ({u})" for n, u in items[:1])
        lines.append(f"  + {org}: {len(items)} cuộc thi — tiêu biểu: {refs}")
    lines.append("- Top cuộc thi có quỹ giải thưởng lớn nhất trong hệ sinh thái ACDP:")
    source_urls: list[dict[str, str]] = []
    for rec in top_prizes:
        u = str(rec.get("canonical_url") or "")
        lines.append(
            f"  + {rec['name']}: {_format_vnd(rec.get('total_prize_vnd'))} | Trạng thái: {rec.get('registration_status')} | URL: {u}"
        )
        if u:
            source_urls.append(
                {
                    "title": str(rec.get("name") or urlparse(u).netloc),
                    "url": u,
                    "domain": urlparse(u).netloc.lower() or "acdp.vn",
                }
            )

    return RetrievedChunk(
        text="\n".join(lines),
        domain=urlparse(first_url).netloc.lower() or "acdp.vn",
        source_url=first_url,
        crawl_date="gold-mart-2026",
        score=1.0,
        metadata={
            "layer": "gold",
            "source_url": first_url,
            "canonical_url": first_url,
            "source_urls": source_urls,
        },
    )


def _points_to_chunks(points: list[Any]) -> list[RetrievedChunk]:
    chunks: list[RetrievedChunk] = []
    for pt in points:
        payload = pt.payload or {}
        meta = payload.get("metadata") or {}
        domain = str(meta.get("domain") or "unknown")
        source_url = str(meta.get("canonical_url") or meta.get("source_url") or f"https://{domain}")
        chunks.append(
            RetrievedChunk(
                text=str(payload.get("page_content") or ""),
                domain=domain,
                source_url=source_url,
                crawl_date=str(meta.get("crawl_date") or ""),
                score=getattr(pt, "score", None),
                metadata=meta,
            )
        )
    return chunks


def _retrieve_context_points(
    message: str,
    domain_filter: str | None = None,
    history: list[dict[str, str]] | None = None,
    config: RetrievalConfig | None = None,
) -> list[Any]:
    """Retrieve grounded context points via Qdrant Cloud (with Gold pre-filter) -> Backup -> DuckDB Gold fallback."""
    cfg = config or RetrievalConfig(domain_filter=domain_filter)
    active_domain = cfg.domain_filter if cfg.domain_filter is not None else domain_filter

    query_text = message
    if history and len(message.split()) < 8:
        last_user = next((h["content"] for h in reversed(history) if h.get("role") == "user"), None)
        if last_user:
            query_text = f"{last_user}\n{message}"

    resolved_gold = cfg.gold_filters if cfg.gold_filters is not None else (infer_gold_filters(message) if cfg.use_gold_filter else {})
    q_filter = build_gold_filter(domain_filter=active_domain, gold_filters=resolved_gold if cfg.use_gold_filter else None)
    collection_name = settings.get_qdrant_collection()

    try:
        emb = _get_embeddings()
        query_vec = emb.embed_query(query_text)
        use_hybrid = settings.rag_hybrid_bm25_enabled or settings.rag_cross_encoder_enabled
        fetch_limit = max(cfg.limit * 2, 10) if (use_hybrid and cfg.limit > 1) else cfg.limit
        points = _query_qdrant_with_fallback(
            query_vec=query_vec,
            collection_name=collection_name,
            q_filter=q_filter,
            limit=fetch_limit,
            score_threshold=cfg.score_threshold,
        )
        # If Gold pre-filter is too strict and yields 0 chunks, relax Gold filter while keeping domain_filter
        if not points and cfg.use_gold_filter and resolved_gold:
            relaxed_filter = build_gold_filter(domain_filter=active_domain, gold_filters=None)
            points = _query_qdrant_with_fallback(
                query_vec=query_vec,
                collection_name=collection_name,
                q_filter=relaxed_filter,
                limit=fetch_limit,
                score_threshold=cfg.score_threshold,
            )
        if len(points) > 1 and settings.rag_hybrid_bm25_enabled:
            points = _fuse_dense_and_bm25_rrf(points, query_text, rrf_k=settings.rag_rrf_k)
        if len(points) > 1 and settings.rag_cross_encoder_enabled:
            points = _rerank_points_with_cross_encoder(query_text, points, top_k=cfg.limit)
        return points[: cfg.limit]
    except RagUnavailableError:
        gold_points = _fallback_duckdb_gold_search(message, domain_filter=active_domain, limit=cfg.limit)
        if gold_points:
            logger.warning("Embedding/Qdrant unavailable; served grounded Gold lexical fallback.")
            return gold_points
        raise
    except Exception as exc:
        gold_points = _fallback_duckdb_gold_search(message, domain_filter=active_domain, limit=cfg.limit)
        if gold_points:
            logger.warning("Vector retrieval failed (%s); served grounded Gold lexical fallback.", exc)
            return gold_points
        raise RagUnavailableError(f"Vector retrieval failed: {exc}") from exc


def retrieve_contexts(
    message: str,
    config: RetrievalConfig | None = None,
    history: list[dict[str, str]] | None = None,
) -> list[RetrievedChunk]:
    """Retrieve normalized context chunks combining Gold structured facts and Silver Qdrant semantics."""
    cfg = config or RetrievalConfig()
    use_gold_facts = cfg.use_gold_filter if cfg.use_gold_facts is None else cfg.use_gold_facts

    catalog = _load_gold_catalog() if use_gold_facts else []
    active_domain_norm = (cfg.domain_filter or "").strip().lower().removeprefix("www.")
    scoped_catalog = (
        [
            r
            for r in catalog
            if urlparse(str(r.get("canonical_url") or "")).netloc.lower().removeprefix("www.") == active_domain_norm
        ]
        if active_domain_norm and catalog
        else catalog
    )
    matched_gold = match_competitions_in_query(message, scoped_catalog) if scoped_catalog else []
    if active_domain_norm and scoped_catalog and not matched_gold:
        matched_gold = scoped_catalog[:2]

    # Guardrail check for out-of-scope / privacy / historical out-of-window queries
    is_blocked, _ = detect_out_of_scope_or_privacy_query(message, matched_gold)
    if is_blocked:
        return []

    gold_chunks: list[RetrievedChunk] = []
    qdrant_filter_override: dict[str, Any] | None = cfg.gold_filters
    skip_vector_query = False

    if matched_gold:
        selected = matched_gold[:3]
        if len(selected) == 1:
            gold_chunks = [build_gold_fact_chunk(selected[0])]
        else:
            gold_chunks = [build_gold_catalog_table_chunk(selected, heading="Đối chiếu dữ kiện Gold các cuộc thi")]
        if not _NEEDS_SILVER_RULEBOOK.search(message):
            skip_vector_query = True
        elif qdrant_filter_override is None and cfg.use_gold_filter:
            if len(selected) == 1:
                qdrant_filter_override = {"competition_key": selected[0]["competition_key"]}
            else:
                qdrant_filter_override = {"competition_keys": [r["competition_key"] for r in selected]}
    elif scoped_catalog and not active_domain_norm:
        inferred = cfg.gold_filters if cfg.gold_filters is not None else infer_gold_filters(message)
        filtered_recs, is_ecosystem = _filter_catalog_by_query(message, scoped_catalog, inferred)
        if is_ecosystem:
            gold_chunks = [_build_ecosystem_summary_chunk(scoped_catalog)]
            skip_vector_query = True
        elif filtered_recs:
            gold_chunks = [build_gold_catalog_table_chunk(filtered_recs[:6])]
            if not _NEEDS_SILVER_RULEBOOK.search(message):
                skip_vector_query = True
            elif qdrant_filter_override is None and cfg.use_gold_filter:
                qdrant_filter_override = {"competition_keys": [r["competition_key"] for r in filtered_recs[:6]]}

    if skip_vector_query and gold_chunks:
        return gold_chunks

    # Fetch concise Silver rulebook chunks from Qdrant (1 chunk per Gold-matched contest keeps Context Precision high)
    silver_limit = 1 if gold_chunks else cfg.limit

    q_cfg = RetrievalConfig(
        use_gold_filter=cfg.use_gold_filter,
        limit=silver_limit,
        score_threshold=cfg.score_threshold,
        domain_filter=cfg.domain_filter,
        gold_filters=qdrant_filter_override,
        use_gold_facts=False,
    )

    silver_chunks: list[RetrievedChunk] = []
    if matched_gold and len(matched_gold) > 1 and cfg.use_gold_filter:
        for rec in matched_gold[:2]:
            sub_cfg = RetrievalConfig(
                use_gold_filter=True,
                limit=1,
                score_threshold=cfg.score_threshold,
                domain_filter=cfg.domain_filter,
                gold_filters={"competition_key": rec["competition_key"]},
                use_gold_facts=False,
            )
            pts = _retrieve_context_points(
                message=message,
                domain_filter=sub_cfg.domain_filter,
                history=history,
                config=sub_cfg,
            )
            silver_chunks.extend(_points_to_chunks(pts))
    else:
        pts = _retrieve_context_points(
            message=message,
            domain_filter=q_cfg.domain_filter,
            history=history,
            config=q_cfg,
        )
        silver_chunks = _points_to_chunks(pts)

    # Abstention floor when no Gold match/filter exists and Qdrant numeric scores are weak
    if not gold_chunks and silver_chunks and cfg.use_gold_filter:
        numeric_scores = [c.score for c in silver_chunks if c.score is not None]
        if numeric_scores and max(numeric_scores) < ABSTENTION_MIN_SCORE:
            return []

    if gold_chunks:
        for sc in silver_chunks:
            if len(sc.text) > 1200:
                sc.text = sc.text[:1200].rstrip() + "..."
        combined = gold_chunks + silver_chunks
        return combined[: max(cfg.limit, len(gold_chunks) + len(silver_chunks))]
    return silver_chunks


def enforce_and_verify_citations(
    answer: str,
    contexts: list[RetrievedChunk],
) -> tuple[str, list[RagCitationDTO], bool]:
    """Enforce Guardrail #4: strip hallucinated URLs, auto-append missing official URL, and zero citations on abstention."""
    raw_answer = (answer or "").strip()
    if not contexts or is_abstention_answer(raw_answer):
        cleaned = _URL_PATTERN.sub("", raw_answer).strip()
        cleaned = re.sub(r"\(\s*Nguồn\s*:\s*\)", "", cleaned, flags=re.I).strip()
        return cleaned or raw_answer, [], False

    # Collect candidate URLs from chunk.source_url AND Gold catalog multi-URL metadata
    candidate_entries: list[dict[str, str]] = []
    allowed_urls: list[str] = []
    seen_norm: set[str] = set()

    def _register_entry(url_val: str, domain_val: str, title_val: str, snippet_val: str) -> None:
        clean_u = (url_val or "").strip()
        norm_u = _normalize_url_cmp(clean_u)
        if not clean_u or norm_u in seen_norm:
            return
        seen_norm.add(norm_u)
        allowed_urls.append(clean_u)
        candidate_entries.append(
            {
                "url": clean_u,
                "domain": domain_val or urlparse(clean_u).netloc.lower() or "acdp.vn",
                "title": title_val or domain_val,
                "snippet": snippet_val,
            }
        )

    for chunk in contexts:
        meta = chunk.metadata or {}
        has_multi_sources = bool(meta.get("source_urls"))
        if not has_multi_sources:
            chunk_title = str(meta.get("competition_name") or chunk.domain)
            _register_entry(chunk.source_url, chunk.domain, chunk_title, chunk.text[:260].strip())
        for extra in meta.get("source_urls") or []:
            if isinstance(extra, dict):
                _register_entry(
                    str(extra.get("url") or ""),
                    str(extra.get("domain") or ""),
                    str(extra.get("title") or ""),
                    chunk.text[:260].strip(),
                )
        if has_multi_sources and not allowed_urls:
            _register_entry(chunk.source_url, chunk.domain, chunk.domain, chunk.text[:260].strip())

    sanitized = raw_answer
    for url in extract_urls(raw_answer):
        if not _url_matches_allowed(url, allowed_urls):
            sanitized = sanitized.replace(url, "[URL ngoài ngữ cảnh đã bị loại bỏ]")

    valid_in_answer = [u for u in extract_urls(sanitized) if _url_matches_allowed(u, allowed_urls)]
    if not valid_in_answer and allowed_urls:
        norm_ans = _norm_ascii(sanitized)
        name_matched_urls = [
            entry["url"]
            for entry in candidate_entries
            if entry["title"] and len(_norm_ascii(entry["title"])) >= 6 and _norm_ascii(entry["title"]) in norm_ans
        ]
        selected_refs = name_matched_urls[:3] if name_matched_urls else allowed_urls[: (1 if len(allowed_urls) == 1 else 3)]
        sanitized = f"{sanitized}\n\nNguồn tham khảo: {', '.join(selected_refs)}"
        valid_in_answer = selected_refs

    citations: list[RagCitationDTO] = []
    added_norms: set[str] = set()
    for entry in candidate_entries:
        norm = _normalize_url_cmp(entry["url"])
        if norm in added_norms:
            continue
        if valid_in_answer and not _url_matches_allowed(entry["url"], valid_in_answer):
            continue
        added_norms.add(norm)
        citations.append(
            RagCitationDTO(
                title=entry["title"],
                url=entry["url"],
                domain=entry["domain"],
                snippet=entry["snippet"],
            )
        )

    return sanitized, citations, bool(citations)


def answer_with_contexts(
    message: str,
    contexts: list[RetrievedChunk],
    history: list[dict[str, str]] | None = None,
) -> tuple[str, list[RagCitationDTO], str]:
    """Synthesize a citation-grounded answer from retrieved chunks with Guardrail #4 enforcement."""
    if not contexts:
        is_blocked, reason = detect_out_of_scope_or_privacy_query(message, [])
        if is_blocked and reason:
            return reason, [], "guardrail"
        return (
            "Chưa tìm thấy điều khoản xác thực trong dữ liệu cuộc thi đã thu thập. Vui lòng thử câu hỏi khác hoặc kiểm tra trực tiếp trên nguồn tham khảo cuộc thi.",
            [],
            "none",
        )

    context_blocks: list[str] = []
    for idx, chunk in enumerate(contexts, 1):
        context_blocks.append(
            f"--- Đoạn {idx} | URL: {chunk.source_url} | Ngày cào: {chunk.crawl_date} ---\n{chunk.text}"
        )

    context_text = "\n\n".join(context_blocks)
    raw_answer, used_provider = _generate_answer_with_fallback(
        message=message,
        context_text=context_text,
        history=history,
    )
    enforced_answer, citations, _ = enforce_and_verify_citations(raw_answer, contexts)
    return enforced_answer, citations, used_provider


def _build_openai_messages(
    user_prompt: str,
    history: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in (history or [])[-12:]:
        role = "assistant" if turn.get("role") == "assistant" else "user"
        messages.append({"role": role, "content": turn.get("content", "")})
    messages.append({"role": "user", "content": user_prompt})
    return messages


def _generate_with_openai_compatible(
    *,
    provider: str,
    base_url: str,
    api_key: str,
    model: str,
    user_prompt: str,
    history: list[dict[str, str]] | None = None,
    http_client: httpx.Client | None = None,
) -> str:
    """Invoke Groq or OpenRouter OpenAI-compatible /v1/chat/completions endpoint."""
    headers: dict[str, str] = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://acdp-platform.vercel.app"
        headers["X-Title"] = "ACDP RAG Copilot"

    payload = {
        "model": model,
        "messages": _build_openai_messages(user_prompt, history),
        "temperature": 0.2,
        "max_tokens": settings.rag_max_output_tokens,
    }
    client = http_client or httpx.Client(timeout=20.0)
    close_after = http_client is None
    try:
        resp = client.post(base_url, headers=headers, json=payload)
        resp.raise_for_status()
        body = resp.json()
        choices = body.get("choices") or []
        if not choices:
            raise RuntimeError(f"{provider} returned empty choices")
        content = (choices[0].get("message", {}).get("content") or "").strip()
        if not content:
            raise RuntimeError(f"{provider} returned empty content")
        return content
    finally:
        if close_after:
            client.close()


def _generate_with_litellm_router(
    chain: list[dict[str, str]],
    user_prompt: str,
    history: list[dict[str, str]] | None = None,
) -> tuple[str, str]:
    """Use litellm.completion with fallbacks=[] when USE_LITELLM_ROUTER=true."""
    import litellm  # type: ignore[import-not-found]

    messages = _build_openai_messages(user_prompt, history)
    fallbacks = [tier["litellm_model"] for tier in chain[1:]]
    primary = chain[0]
    response = litellm.completion(
        model=primary["litellm_model"],
        messages=messages,
        fallbacks=fallbacks,
        temperature=0.2,
        max_tokens=settings.rag_max_output_tokens,
    )
    choices = getattr(response, "choices", None) or response["choices"]
    text = (choices[0].message.content or "").strip()
    used_model = str(getattr(response, "model", "") or primary["litellm_model"]).lower()
    provider = "gemini"
    for tier in chain:
        if tier["provider"] in used_model or tier["model"].lower() in used_model:
            provider = tier["provider"]
            break
    return text or "Xin lỗi, tôi chưa tạo được câu trả lời.", provider


def _generate_answer_with_fallback(
    message: str,
    context_text: str,
    history: list[dict[str, str]] | None = None,
    openai_post: Callable[..., str] | None = None,
) -> tuple[str, str]:
    """Execute Gemini -> Groq -> OpenRouter :free LLM fallback chain."""
    user_prompt = f"NGỮ CẢNH:\n{context_text}\n\nCÂU HỎI: {message}"
    chain = settings.get_llm_fallback_chain()

    if settings.use_litellm_router:
        try:
            return _generate_with_litellm_router(chain, user_prompt, history)
        except ImportError:
            logger.warning("litellm not installed; falling back to native httpx fallback chain.")
        except Exception as exc:
            raise RagUnavailableError(f"LiteLLM fallback chain failed: {exc}") from exc

    errors: list[str] = []
    for tier in chain:
        provider = tier["provider"]
        model_name = tier["model"]
        if provider == "gemini":
            from google.genai import types as genai_types

            ordered_keys, primary_key = _ordered_gemini_keys()
            contents = []
            for turn in (history or [])[-12:]:
                role = "model" if turn.get("role") == "assistant" else "user"
                contents.append(genai_types.Content(role=role, parts=[genai_types.Part(text=turn["content"])]))
            contents.append(
                genai_types.Content(
                    role="user",
                    parts=[genai_types.Part(text=user_prompt)],
                )
            )
            gen_config = genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.2,
                max_output_tokens=settings.rag_max_output_tokens,
            )

            for key_idx, api_key in enumerate(ordered_keys, 1):
                try:
                    client = _get_genai_client_for_key(api_key, primary_key)
                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=gen_config,
                    )
                    answer = (response.text or "").strip() or "Xin lỗi, tôi chưa tạo được câu trả lời."
                    return answer, "gemini"
                except Exception as exc:
                    if _is_recoverable_rate_or_server_error(exc) and api_key:
                        with _gemini_key_lock:
                            _gemini_key_cooldowns[api_key] = time.monotonic() + 90.0
                    errors.append(f"gemini[{key_idx}]({model_name}): {exc}")
                    logger.warning(
                        "LLM Tier-1 Gemini key #%d failed (%s); trying next key or fallback...",
                        key_idx,
                        exc,
                    )

            if not settings.llm_fallback_enabled:
                break
            continue

        # Tier 2 (Groq) & Tier 3 (OpenRouter :free)
        try:
            caller = openai_post or _generate_with_openai_compatible
            answer = caller(
                provider=provider,
                base_url=tier["base_url"],
                api_key=tier["api_key"],
                model=model_name,
                user_prompt=user_prompt,
                history=history,
            )
            return answer, provider
        except Exception as exc:
            errors.append(f"{provider}({model_name}): {exc}")
            logger.warning("LLM fallback tier %s failed: %s", provider, exc)

    raise RagUnavailableError(f"LLM generation failed across all tiers: {' | '.join(errors)}")


def _sync_query_rag(
    message: str,
    domain_filter: str | None = None,
    history: list[dict[str, str]] | None = None,
) -> RagResult:
    start = time.perf_counter()
    cache_key = RagResponseTTLCache.build_key(message=message, domain_filter=domain_filter, history=history)
    cached_res = _rag_cache.get(cache_key)
    if cached_res is not None:
        cached_res.latency_ms = max(0, int((time.perf_counter() - start) * 1000))
        return cached_res

    chunks = retrieve_contexts(
        message=message,
        config=RetrievalConfig(domain_filter=domain_filter),
        history=history,
    )
    answer, citations, used_provider = answer_with_contexts(message=message, contexts=chunks, history=history)
    elapsed = int((time.perf_counter() - start) * 1000)
    result = RagResult(
        answer=answer,
        citations=citations,
        grounded=len(citations) > 0,
        latency_ms=elapsed,
        provider=used_provider,
        cached=False,
    )
    if result.grounded:
        _rag_cache.set(cache_key, result)
    return result


async def query_rag(
    message: str,
    domain_filter: str | None = None,
    history: list[dict[str, str]] | None = None,
    timeout_seconds: float = 25.0,
) -> RagResult:
    """Execute RAG retrieval and generation in a worker thread with 25s timeout (EC-A4)."""
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_sync_query_rag, message, domain_filter, history),
            timeout=timeout_seconds,
        )
    except TimeoutError as exc:
        raise RagUnavailableError("RAG query timed out after 25 seconds.") from exc
