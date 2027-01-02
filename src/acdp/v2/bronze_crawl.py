"""TASK-BRZ-02: Bronze Layer Raw Rendered HTML Crawler (ACDP v2).

Implements the Bronze Purity decision from TASK-BRZ-01:
- Renders JS/SPA competition pages via Playwright + AdaptiveCrawler.
- Preserves 100% Raw Rendered HTML (result.html) including <head>, JSON-LD,
  og:* metadata, and Next.js state payloads.
- Packages multi-page AdaptiveCrawler results with `ACDP_PAGE_BOUNDARY` markers.
- Uploads directly to Cloudflare R2 `bronze/` as `.html` objects
  (`text/html; charset=utf-8`) with zero local disk persistence (DIR-021).

Lineage:
- The Crawl4AI/R2 crawler foundation was contributed by Nguyen Van Quang Duy
  (``@QuangDuyReal``) in v1 commits ``db48853``, ``b345123``, ``1a53690``, and
  ``9cce59a``.
- V2 retains selected helpers while adding raw HTML provenance, immutability,
  checksums, idempotency, and discovery integration. The symbol-level evidence
  is recorded in ``docs/academic/PHAN_CONG_DONG_GOP_QUANG_DUY_V1_V2.md``.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import html
import json
import os
import random
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import quote, urlparse

from botocore.exceptions import ClientError
from dotenv import find_dotenv, load_dotenv

from acdp.config import settings

if TYPE_CHECKING:
    from crawl4ai import AdaptiveCrawler, AsyncWebCrawler

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

load_dotenv(find_dotenv(usecwd=True))

PAGE_BOUNDARY_PATTERN = re.compile(r"<!--\s*ACDP_PAGE_BOUNDARY\s+url=\"[^\"]*\"\s*-->")
BRONZE_HTML_KEY_RE = re.compile(
    r"^bronze/([^/]+)/year=(\d{4})/month=(\d{2})/day=(\d{2})/(\d+)\.html$"
)
REQUIRED_PROVENANCE_KEYS: tuple[str, ...] = (
    "content_hash",
    "source_url",
    "crawled_at",
    "http_status",
    "source",
    "layer",
    "format",
    "page_count",
    "content_bytes",
    "crawl_mode",
)


@dataclass(frozen=True)
class BronzeUploadResult:
    """Structured outcome for an immutable, idempotent Bronze upload attempt."""

    status: Literal["uploaded", "skipped_empty", "skipped_unchanged"]
    bronze_key: str | None
    existing_key: str | None
    content_hash: str | None
    source_url: str
    crawled_at: str | None
    http_status: str
    content_bytes: int
    page_count: int
    immutable_conflict_retries: int = 0

DEFAULT_URLS: list[str] = [
    "https://codetour.org/",
    "https://www.vietnamaichallenge.com/",
    "https://datadna.onyxdata.co.uk/challenges/",
    "https://itconsultantchallenge.org/vi",
    "https://rmit-hackathon.com",
    "https://thucchien.ai/",
    "https://www.lotushack.org/",
    "https://dataforlife.vn/",
    "https://vietnamdatathon.com/",
    "https://www.datathon.site/",
    "https://httt.uit.edu.vn/aisc/",
    "https://www.rmithackaventure.com/",
    "https://www.vjaihackathon.com/",
    "https://qvic.vn/",
    "https://challenge.zalo.ai/",
    "https://event.navercorp.vn/event/naver-vietnam-ai-hackathon-2025/",
]


def _resolve_embedding_provider() -> str:
    raw = settings.get_embedding_model()
    return raw if raw.startswith("openai/") else f"openai/{raw}"


def _resolve_query_provider() -> str:
    raw = os.getenv("CRAWLER_QUERY_MODEL") or "gemini/gemini-3.5-flash-lite"
    if any(old in raw.lower() for old in ("qwen", "ollama")):
        raw = "gemini/gemini-3.5-flash-lite"
    return raw if "/" in raw else f"gemini/{raw}"


def _build_crawler_llm_candidates(
    primary_provider: str,
    primary_api_key: str,
) -> list[dict[str, str | None]]:
    """Build ordered fallback targets for AdaptiveCrawler query expansion (Gemini keys -> Groq -> OpenRouter :free)."""
    candidates: list[dict[str, str | None]] = []
    seen: set[tuple[str, str]] = set()

    def _add(label: str, provider: str, api_token: str, base_url: str | None = None) -> None:
        tok = (api_token or "").strip()
        if not tok:
            return
        sig = (provider, tok)
        if sig in seen:
            return
        seen.add(sig)
        candidates.append(
            {
                "label": label,
                "provider": provider,
                "api_token": tok,
                "base_url": base_url,
            }
        )

    gemini_keys = settings.get_gemini_api_keys()
    gemini_provider = primary_provider if primary_provider.startswith("gemini/") else f"gemini/{settings.get_chat_model()}"
    if gemini_keys:
        for idx, key in enumerate(gemini_keys, 1):
            _add(f"gemini[{idx}]({gemini_provider})", gemini_provider, key, None)
    elif primary_api_key and primary_provider.startswith("gemini/"):
        _add(f"gemini[1]({primary_provider})", primary_provider, primary_api_key, None)

    if primary_api_key and not primary_provider.startswith("gemini/"):
        _add(f"primary({primary_provider})", primary_provider, primary_api_key, None)

    if settings.llm_fallback_enabled:
        for tier in settings.get_llm_fallback_chain():
            prov = tier.get("provider", "")
            tok = tier.get("api_key", "")
            model = tier.get("model", "")
            if prov == "groq" and tok and model:
                _add(f"groq({model})", f"groq/{model}", tok, "https://api.groq.com/openai/v1")
            elif prov == "openrouter" and tok and model:
                _add(f"openrouter({model})", f"openrouter/{model}", tok, "https://openrouter.ai/api/v1")

    return candidates


def package_bronze_html(
    knowledge_base: Sequence[Any],
    fallback_url: str = "",
) -> tuple[str, int]:
    """Package rendered HTML pages from AdaptiveCrawler into a single Bronze payload.

    Each valid page is prefixed with `<!-- ACDP_PAGE_BOUNDARY url="..." -->` so
    downstream Silver processing (`2_instruction.py`) can split multi-page
    captures deterministically without re-opening Playwright.
    """
    sections: list[str] = []
    for record in knowledge_base:
        if getattr(record, "success", True) is False:
            continue
        raw_html = getattr(record, "html", None)
        if not isinstance(raw_html, str) or not raw_html.strip():
            continue
        page_url = str(getattr(record, "url", "") or fallback_url).strip()
        escaped_url = html.escape(page_url, quote=True)
        sections.append(
            f'<!-- ACDP_PAGE_BOUNDARY url="{escaped_url}" -->\n{raw_html.strip()}'
        )

    if not sections:
        return "", 0
    return "\n\n".join(sections), len(sections)


def compute_content_sha256(html_content: str) -> tuple[bytes, str, str]:
    """Encode text as strict UTF-8 bytes and return (bytes, hex_sha256, b64_sha256)."""
    utf8_bytes = html_content.encode("utf-8")
    digest = hashlib.sha256(utf8_bytes).digest()
    return utf8_bytes, digest.hex(), base64.b64encode(digest).decode("ascii")


def sanitize_s3_meta_value(value: str, max_len: int = 512) -> str:
    """Return an ASCII-safe S3 user-metadata header value within length bounds."""
    cleaned = value.strip()
    try:
        cleaned.encode("ascii")
        ascii_val = cleaned
    except UnicodeEncodeError:
        ascii_val = quote(cleaned, safe=":/?&=#%+-_.~")
    return ascii_val[:max_len]


def extract_primary_http_status(knowledge_base: Sequence[Any]) -> int | None:
    """Extract the first valid HTTP status code from Crawl4AI CrawlResult records."""
    for record in knowledge_base:
        if getattr(record, "success", True) is False:
            continue
        raw_html = getattr(record, "html", None)
        if not isinstance(raw_html, str) or not raw_html.strip():
            continue
        for attr in ("status_code", "redirected_status_code"):
            val = getattr(record, attr, None)
            if isinstance(val, int) and val > 0:
                return val
            if isinstance(val, str) and val.isdigit():
                return int(val)
    return None


def _normalize_url_for_compare(url: str) -> str:
    return url.strip().rstrip("/").lower()


def find_latest_bronze_snapshot(
    s3_client: Any,
    bucket_name: str,
    domain: str,
    source_url: str | None = None,
) -> dict[str, Any] | None:
    """Locate the latest immutable v2 `.html` Bronze snapshot for a domain/source_url."""
    prefix = f"bronze/{domain}/"
    candidates: list[tuple[int, str, dict[str, Any]]] = []
    continuation_token: str | None = None

    while True:
        list_kwargs: dict[str, Any] = {"Bucket": bucket_name, "Prefix": prefix}
        if continuation_token:
            list_kwargs["ContinuationToken"] = continuation_token
        resp = s3_client.list_objects_v2(**list_kwargs)
        if not isinstance(resp, dict):
            break
        contents = resp.get("Contents")
        if not isinstance(contents, list):
            break
        for obj in contents:
            if not isinstance(obj, dict):
                continue
            key = obj.get("Key", "")
            match = BRONZE_HTML_KEY_RE.match(key)
            if not match:
                continue
            ts = int(match.group(5))
            candidates.append((ts, key, obj))
        if not resp.get("IsTruncated"):
            break
        continuation_token = resp.get("NextContinuationToken")
        if not continuation_token:
            break

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    target_norm = _normalize_url_for_compare(source_url) if source_url else ""
    fallback_snapshot: dict[str, Any] | None = None

    for ts, key, obj in candidates[:20]:
        head = s3_client.head_object(Bucket=bucket_name, Key=key)
        meta = (head.get("Metadata") or {}) if isinstance(head, dict) else {}
        snap = {
            "key": key,
            "timestamp": ts,
            "metadata": meta,
            "etag": head.get("ETag") if isinstance(head, dict) else obj.get("ETag"),
            "size": obj.get("Size", 0),
        }
        if fallback_snapshot is None:
            fallback_snapshot = snap
        meta_url = str(meta.get("source_url") or "")
        if not target_norm or not meta_url:
            return snap
        if _normalize_url_for_compare(meta_url) == target_norm:
            return snap

    return fallback_snapshot


def upload_to_bronze_with_result(
    html_content: str,
    dm_name: str,
    page_count: int | None = None,
    *,
    http_status: int | str | None = None,
    crawl_mode: str = "adaptive",
    crawled_at: datetime | None = None,
    skip_if_unchanged: bool = True,
    enforce_immutable: bool = True,
    extra_metadata: dict[str, str] | None = None,
    s3_client: Any | None = None,
) -> BronzeUploadResult:
    """Upload Raw Rendered HTML to R2 Bronze with provenance, immutability, and idempotency."""
    domain = urlparse(dm_name).netloc or dm_name
    resolved_http_status = str(http_status) if http_status is not None else "unknown"

    if not html_content or not html_content.strip():
        print(
            f"[SKIP] {domain}: Nội dung HTML rỗng sau crawl (anti-bot hoặc lỗi fetch). Bỏ qua upload Bronze."
        )
        return BronzeUploadResult(
            status="skipped_empty",
            bronze_key=None,
            existing_key=None,
            content_hash=None,
            source_url=dm_name,
            crawled_at=None,
            http_status=resolved_http_status,
            content_bytes=0,
            page_count=0,
        )

    now = (crawled_at or datetime.now(UTC)).astimezone(UTC)
    crawled_at_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    utf8_bytes, sha256_hex, sha256_b64 = compute_content_sha256(html_content)
    resolved_pages = (
        page_count
        if page_count is not None
        else max(1, len(PAGE_BOUNDARY_PATTERN.findall(html_content)))
    )

    client = s3_client or settings.create_r2_client()
    if skip_if_unchanged:
        latest = find_latest_bronze_snapshot(
            client,
            settings.bucket_name,
            domain,
            source_url=dm_name,
        )
        if latest and (latest.get("metadata") or {}).get("content_hash") == sha256_hex:
            print(
                f"[IDEMPOTENT-SKIP] {domain}: Nội dung không đổi (sha256={sha256_hex[:12]}...), "
                f"giữ nguyên snapshot {latest['key']}."
            )
            return BronzeUploadResult(
                status="skipped_unchanged",
                bronze_key=None,
                existing_key=latest["key"],
                content_hash=sha256_hex,
                source_url=dm_name,
                crawled_at=crawled_at_iso,
                http_status=resolved_http_status,
                content_bytes=len(utf8_bytes),
                page_count=resolved_pages,
            )

    metadata = {
        "source": sanitize_s3_meta_value(domain),
        "source_url": sanitize_s3_meta_value(dm_name),
        "layer": "bronze",
        "format": "raw_html",
        "page_count": str(resolved_pages),
        "content_hash": sha256_hex,
        "content_bytes": str(len(utf8_bytes)),
        "crawled_at": crawled_at_iso,
        "http_status": sanitize_s3_meta_value(resolved_http_status, max_len=32),
        "crawl_mode": sanitize_s3_meta_value(crawl_mode, max_len=64),
    }
    if extra_metadata:
        for mk, mv in extra_metadata.items():
            if mk not in REQUIRED_PROVENANCE_KEYS and mv:
                metadata[mk] = sanitize_s3_meta_value(str(mv))

    base_ts = int(now.timestamp())
    conflict_retries = 0
    for attempt in range(4):
        ts = base_ts + attempt
        bronze_key = (
            f"bronze/{domain}"
            f"/year={now.year}/month={now.strftime('%m')}/day={now.strftime('%d')}/"
            f"{ts}.html"
        )
        put_kwargs: dict[str, Any] = {
            "Bucket": settings.bucket_name,
            "Key": bronze_key,
            "Body": utf8_bytes,
            "ContentType": "text/html; charset=utf-8",
            "Metadata": metadata,
            "ChecksumAlgorithm": "SHA256",
            "ChecksumSHA256": sha256_b64,
        }
        if enforce_immutable:
            put_kwargs["IfNoneMatch"] = "*"

        try:
            client.put_object(**put_kwargs)
        except ClientError as exc:
            err = exc.response.get("Error", {}) if isinstance(exc.response, dict) else {}
            code = str(err.get("Code", ""))
            http_code = (
                exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
                if isinstance(exc.response, dict)
                else None
            )
            if code in {"PreconditionFailed", "412", "ConditionalRequestConflict"} or http_code == 412:
                if attempt < 3:
                    conflict_retries += 1
                    continue
                raise
            if code in {"NotImplemented", "InvalidArgument"} and "ChecksumAlgorithm" in put_kwargs:
                put_kwargs.pop("ChecksumAlgorithm", None)
                put_kwargs.pop("ChecksumSHA256", None)
                client.put_object(**put_kwargs)
            else:
                raise

        print(
            f"Upload {domain} raw HTML to bronze layer successfully! "
            f"({len(html_content):,} chars, {resolved_pages} page(s), sha256={sha256_hex[:12]} -> {bronze_key})"
        )
        return BronzeUploadResult(
            status="uploaded",
            bronze_key=bronze_key,
            existing_key=None,
            content_hash=sha256_hex,
            source_url=dm_name,
            crawled_at=crawled_at_iso,
            http_status=resolved_http_status,
            content_bytes=len(utf8_bytes),
            page_count=resolved_pages,
            immutable_conflict_retries=conflict_retries,
        )

    raise RuntimeError(f"Exhausted immutable key retries for {domain}")


def upload_to_bronze(
    html_content: str,
    dm_name: str,
    page_count: int | None = None,
    **kwargs: Any,
) -> str | None:
    """Return the uploaded R2 key, or ``None`` when an object is skipped.

    V1 lineage:
        Extends Duy's ``src/acdp/1_crawl_to_bronze.py::upload_to_bronze`` with
        raw HTML provenance, immutable writes, and idempotency metadata.
    """
    return upload_to_bronze_with_result(
        html_content,
        dm_name,
        page_count=page_count,
        **kwargs,
    ).bronze_key


def _extract_query_list(raw_content: str) -> list[str]:
    """Normalize LLM JSON output for query expansion (supports list or dict).

    V1 lineage:
        Retains the query-expansion parser contributed by Duy in the v1 crawler.
    """
    cleaned = raw_content.strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    parsed = json.loads(cleaned)
    if isinstance(parsed, list):
        return [str(q).strip() for q in parsed if str(q).strip()]
    if isinstance(parsed, dict):
        if "queries" in parsed and isinstance(parsed["queries"], list):
            return [str(q).strip() for q in parsed["queries"] if str(q).strip()]
        for val in parsed.values():
            if isinstance(val, list):
                return [str(q).strip() for q in val if str(q).strip()]
    return []


def _attach_crawler_patches(
    adaptive: AdaptiveCrawler,
    query_provider: str,
    gemini_api_key: str,
) -> None:
    """Attach SPA rendering wait config and resilient query-expansion fallback.

    V1 lineage:
        Evolves Duy's v1 adaptive-crawler patch with explicit providers and
        production fallback handling.
    """
    from crawl4ai import CrawlerRunConfig
    from crawl4ai.adaptive_crawler import EmbeddingStrategy, LinkPreviewConfig
    from crawl4ai.utils import perform_completion_with_backoff

    async def _patched_crawl_with_preview(url_inner: str, query_inner: str):
        config_with_delay = CrawlerRunConfig(
            delay_before_return_html=5.0,
            page_timeout=35000,
            wait_until="domcontentloaded",
            link_preview_config=LinkPreviewConfig(
                include_internal=True,
                include_external=False,
                query=query_inner,
                concurrency=5,
                timeout=adaptive.config.link_preview_timeout,
                max_links=50,
                verbose=False,
            ),
            score_links=True,
        )
        try:
            result = await adaptive.crawler.arun(url=url_inner, config=config_with_delay)
            if hasattr(result, "_results") and result._results:
                result = result._results[0]
            if hasattr(result, "links") and result.links:
                result.links["internal"] = [
                    link for link in result.links["internal"] if link.get("head_data")
                ]
            return result
        except Exception as exc:  # noqa: BLE001 - Isolate per-link crawl failure
            print(f"[WARN] Error crawling {url_inner}: {exc}")
            return None

    adaptive._crawl_with_preview = _patched_crawl_with_preview

    if isinstance(adaptive.strategy, EmbeddingStrategy):
        strategy = adaptive.strategy

        async def _resilient_map_query_semantic_space(query: str, n_synthetic: int = 10):
            n_total = max(3, int(n_synthetic * 1.3))
            prompt = (
                f"Generate {n_total} variations of this query that explore different aspects: '{query}'. "
                "Return ONLY a JSON object with a single key 'queries' containing an array of strings, "
                'e.g. {"queries": ["variation 1", "variation 2"]}.'
            )
            llm_cfg = strategy._get_query_llm_config_dict() or {}
            provider = llm_cfg.get("provider", query_provider)
            api_token = llm_cfg.get("api_token", gemini_api_key)
            base_url = llm_cfg.get("base_url")

            other_queries: list[str] = []
            candidates = _build_crawler_llm_candidates(provider, api_token)
            if not candidates:
                candidates = [{"label": provider, "provider": provider, "api_token": api_token, "base_url": base_url}]

            for cand in candidates:
                cand_label = str(cand["label"] or cand["provider"])
                cand_provider = str(cand["provider"])
                cand_token = str(cand["api_token"] or "")
                cand_base_url = cand.get("base_url")
                try:
                    response = perform_completion_with_backoff(
                        provider=cand_provider,
                        prompt_with_variables=prompt,
                        api_token=cand_token,
                        json_response=True,
                        base_url=cand_base_url,
                        base_delay=1.5,
                        max_attempts=2,
                        exponential_factor=2,
                    )
                    content = response.choices[0].message.content
                    parsed = _extract_query_list(content)
                    if parsed:
                        other_queries = parsed
                        if cand is not candidates[0]:
                            print(f"[OK] Query expansion succeeded via fallback {cand_label}")
                        break
                except Exception as exc:  # noqa: BLE001 - Rotate to next Gemini key or fallback provider
                    print(f"[WARN] Query expansion failed on {cand_label} ({exc}); trying next fallback...")

            if len(other_queries) < 3:
                other_queries = [query] * 3

            random.shuffle(other_queries)
            n_validation = max(2, int(len(other_queries) * 0.2))
            val_queries = other_queries[-n_validation:]
            train_queries = [query] + (other_queries[:-n_validation] or [query])

            train_embeddings = await strategy._get_embeddings(train_queries)
            strategy._validation_queries = val_queries
            return train_embeddings, train_queries

        strategy.map_query_semantic_space = _resilient_map_query_semantic_space


async def _single_page_fallback(crawler: AsyncWebCrawler, url: str) -> tuple[str, int, int | None]:
    """Fallback to single-page Playwright fetch if AdaptiveCrawler fails or yields 0 pages."""
    from crawl4ai import CrawlerRunConfig

    fallback_cfg = CrawlerRunConfig(
        delay_before_return_html=5.0,
        page_timeout=35000,
        wait_until="domcontentloaded",
    )
    single_res = await crawler.arun(url=url, config=fallback_cfg)
    if hasattr(single_res, "_results") and single_res._results:
        single_res = single_res._results[0]
    packaged_html, count = package_bronze_html([single_res], fallback_url=url)
    http_status = extract_primary_http_status([single_res])
    return packaged_html, count, http_status


def _load_urls_from_r2_discovery() -> list[str]:
    """Load candidate URLs from R2 `bronze/_discovery/latest_manifest.json`."""
    s3_client = settings.create_r2_client()
    obj = s3_client.get_object(
        Bucket=settings.bucket_name,
        Key="bronze/_discovery/latest_manifest.json",
    )
    manifest = json.loads(obj["Body"].read().decode("utf-8"))
    candidates = manifest.get("candidates") or []
    urls: list[str] = []
    for c in candidates:
        if not isinstance(c, dict):
            continue
        if c.get("needs_crawl") is False:
            continue
        target = c.get("canonical_url") or c.get("raw_url") or c.get("url")
        if isinstance(target, str) and target.strip():
            urls.append(target.strip())
    return urls


def _merge_unique_urls(*url_lists: list[str]) -> list[str]:
    """Merge URL lists preserving order and deduplicating by normalized URL."""
    seen: set[str] = set()
    merged: list[str] = []
    for group in url_lists:
        for u in group:
            norm = u.strip().rstrip("/")
            if norm and norm not in seen:
                seen.add(norm)
                merged.append(u.strip())
    return merged


def _upload_benchmark_report(report: dict[str, Any]) -> str:
    """Upload Bronze crawl benchmark telemetry JSON to Cloudflare R2."""
    now = datetime.now(UTC)
    ts = int(now.timestamp())
    key = f"bronze/_benchmarks/crawl_bronze_{ts}.json"
    s3_client = settings.create_r2_client()
    s3_client.put_object(
        Bucket=settings.bucket_name,
        Key=key,
        Body=json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"),
        ContentType="application/json; charset=utf-8",
        Metadata={"layer": "bronze", "type": "benchmark"},
    )
    return key


async def crawl_urls_to_bronze(urls: list[str], *, follow_source2: bool = False) -> list[str]:
    """Crawl given URLs, upload Raw Rendered HTML to R2 Bronze, and record benchmark metrics."""
    import time

    from crawl4ai import AdaptiveConfig, AdaptiveCrawler, AsyncWebCrawler, BrowserConfig, LLMConfig

    account_id = settings.get_cloudflare_account_id()
    cf_token = settings.cloudflare_api_token or os.getenv("CLOUDFLARE_API_TOKEN", "")
    gemini_keys = settings.get_gemini_api_keys()
    primary_provider = _resolve_query_provider()
    primary_api_key = gemini_keys[0] if gemini_keys else ""

    if not primary_api_key:
        for tier in settings.get_llm_fallback_chain():
            if tier.get("api_key"):
                primary_provider = tier["litellm_model"]
                primary_api_key = tier["api_key"]
                break

    if not account_id or not cf_token:
        raise RuntimeError(
            "Thiếu CLOUDFLARE_API_TOKEN hoặc CLOUDFLARE_ACCOUNT_ID (không trích được từ AWS_ENDPOINT_URL). "
            "Vui lòng kiểm tra file .env."
        )
    if not primary_api_key:
        raise RuntimeError("Thiếu GEMINI_API_KEY / GROQ_API_KEY / OPENROUTER_API_KEY trong file .env.")
    if not settings.aws_endpoint_url or not settings.aws_access_key_id or not settings.aws_secret_access_key:
        raise RuntimeError(
            "Thiếu thông tin kết nối Cloudflare R2 (AWS_ENDPOINT_URL / AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY) trong .env."
        )

    embedding_provider = _resolve_embedding_provider()
    query_provider = primary_provider
    gemini_key = primary_api_key
    cloudflare_ai_base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
    crawler_candidates = _build_crawler_llm_candidates(query_provider, primary_api_key)

    print(f">> Crawler Embedding: {embedding_provider} (Cloudflare Workers AI)")
    print(f">> Crawler Query LLM: {query_provider} ({len(crawler_candidates)} fallback target(s) armed)")
    print(f">> Target R2 Bucket: s3://{settings.bucket_name}/bronze/")
    print(f">> Total URLs queued: {len(urls)}")

    browser_config = BrowserConfig(java_script_enabled=True, headless=True)
    uploaded_keys: list[str] = []
    per_url_metrics: list[dict[str, Any]] = []
    batch_start = time.perf_counter()

    async with AsyncWebCrawler(config=browser_config) as crawler:
        config = AdaptiveConfig(
            strategy="embedding",
            embedding_model=None,
            embedding_llm_config=LLMConfig(
                provider=embedding_provider,
                api_token=cf_token,
                base_url=cloudflare_ai_base_url,
            ),
            query_llm_config=LLMConfig(
                provider=query_provider,
                api_token=gemini_key,
            ),
            confidence_threshold=0.6,
            min_gain_threshold=0.1,
            n_query_variations=10,
            embedding_coverage_radius=0.2,
            embedding_k_exp=1.2,
            embedding_min_relative_improvement=0.1,
            embedding_validation_min_score=0.3,
            embedding_min_confidence_threshold=0.1,
            embedding_overlap_threshold=0.4,
            embedding_quality_min_confidence=0,
            embedding_quality_max_confidence=1,
        )

        # Queue supports optional 1-hop Source 2 follow discovered inside Source 1 HTML
        crawl_queue: list[tuple[str, str | None]] = [(u, None) for u in urls]
        queued_norms: set[str] = {_normalize_url_for_compare(u) for u in urls}
        source2_discovered: list[dict[str, str]] = []
        idx = 0

        while idx < len(crawl_queue):
            url, parent_source1_url = crawl_queue[idx]
            idx += 1
            hop_label = " [hop2<-source1]" if parent_source1_url else ""
            print(f"\n>> [{idx}/{len(crawl_queue)}] Crawling Raw HTML{hop_label}: {url}")
            url_start = time.perf_counter()
            domain = urlparse(url).netloc or url
            html_content = ""
            page_count = 0
            http_status: int | None = None
            crawl_mode = "adaptive"
            error_msg = ""

            try:
                adaptive = AdaptiveCrawler(crawler, config)
                _attach_crawler_patches(adaptive, query_provider, gemini_key)
                result = await adaptive.digest(
                    start_url=url,
                    query="upcoming competition including description, policy/regulation, prize, timeline/registry deadline, and challenge",
                )
                adaptive.print_stats()
                html_content, page_count = package_bronze_html(
                    result.knowledge_base, fallback_url=url
                )
                http_status = extract_primary_http_status(result.knowledge_base)
            except Exception as exc:  # noqa: BLE001 - Fall back to single-page fetch on AdaptiveCrawler failure
                error_msg = str(exc)
                print(f"[WARN] AdaptiveCrawler lỗi tại {url}: {exc}. Chuyển sang fallback 1 trang...")

            if not html_content:
                crawl_mode = "fallback_single_page"
                try:
                    html_content, page_count, http_status = await _single_page_fallback(crawler, url)
                except Exception as fallback_exc:  # noqa: BLE001
                    elapsed_s = round(time.perf_counter() - url_start, 2)
                    err_detail = f"{error_msg} | fallback: {fallback_exc}" if error_msg else str(fallback_exc)
                    print(f"[ERROR] Fallback crawl thất bại tại {url}: {fallback_exc}")
                    per_url_metrics.append(
                        {
                            "url": url,
                            "domain": domain,
                            "status": "error",
                            "mode": crawl_mode,
                            "elapsed_s": elapsed_s,
                            "page_count": 0,
                            "raw_html_chars": 0,
                            "raw_html_bytes": 0,
                            "http_status": http_status,
                            "content_hash": None,
                            "crawled_at": None,
                            "r2_key": None,
                            "source1_url": parent_source1_url,
                            "error": err_detail[:300],
                        }
                    )
                    continue

            extra_meta = {"source1_url": parent_source1_url} if parent_source1_url else None
            upload_res = upload_to_bronze_with_result(
                html_content,
                url,
                page_count=page_count,
                http_status=http_status,
                crawl_mode=crawl_mode,
                extra_metadata=extra_meta,
            )
            uploaded_key = upload_res.bronze_key
            elapsed_s = round(time.perf_counter() - url_start, 2)
            raw_bytes = upload_res.content_bytes
            if upload_res.status == "uploaded" and uploaded_key:
                uploaded_keys.append(uploaded_key)
                status = f"ok_{crawl_mode}"
            elif upload_res.status == "skipped_unchanged":
                status = "skipped_unchanged"
            else:
                status = "skipped_empty"

            # Hop limit = 1: only follow verified Source 2 URLs extracted from Source 1 HTML
            if follow_source2 and parent_source1_url is None and html_content:
                try:
                    from acdp.v2.silver_transform import extract_verified_source2_url

                    s2_url = extract_verified_source2_url(html_content, url)
                    if s2_url and _normalize_url_for_compare(s2_url) not in queued_norms:
                        queued_norms.add(_normalize_url_for_compare(s2_url))
                        crawl_queue.append((s2_url, url))
                        source2_discovered.append({"source1_url": url, "source2_url": s2_url})
                        print(f"[SOURCE2-FOLLOW] Queued verified Source 2 from Source 1: {url} -> {s2_url}")
                except Exception as s2_exc:  # noqa: BLE001 - Non-fatal optional discovery
                    print(f"[WARN] Source 2 extraction failed for {url}: {s2_exc}")

            per_url_metrics.append(
                {
                    "url": url,
                    "domain": domain,
                    "status": status,
                    "mode": crawl_mode,
                    "elapsed_s": elapsed_s,
                    "page_count": page_count,
                    "raw_html_chars": len(html_content),
                    "raw_html_bytes": raw_bytes,
                    "http_status": upload_res.http_status,
                    "content_hash": upload_res.content_hash,
                    "crawled_at": upload_res.crawled_at,
                    "r2_key": uploaded_key or upload_res.existing_key,
                    "source1_url": parent_source1_url,
                    "error": error_msg[:300] if error_msg else None,
                }
            )

    total_elapsed_s = round(time.perf_counter() - batch_start, 2)
    succeeded = [m for m in per_url_metrics if m["status"].startswith("ok_")]
    unchanged = [m for m in per_url_metrics if m["status"] == "skipped_unchanged"]
    total_bytes = sum(m["raw_html_bytes"] for m in succeeded)
    total_pages = sum(m["page_count"] for m in succeeded)

    summary = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "total_urls": len(crawl_queue),
        "initial_urls": len(urls),
        "source2_followed": len(source2_discovered),
        "source2_pairs": source2_discovered,
        "succeeded_urls": len(succeeded),
        "unchanged_idempotent_urls": len(unchanged),
        "adaptive_succeeded": sum(1 for m in succeeded if m["mode"] == "adaptive"),
        "fallback_succeeded": sum(1 for m in succeeded if m["mode"] == "fallback_single_page"),
        "failed_or_skipped": len(crawl_queue) - len(succeeded) - len(unchanged),
        "total_pages_captured": total_pages,
        "total_raw_html_bytes": total_bytes,
        "total_raw_html_mb": round(total_bytes / (1024 * 1024), 3),
        "total_elapsed_s": total_elapsed_s,
        "avg_elapsed_per_url_s": round(total_elapsed_s / len(crawl_queue), 2) if crawl_queue else 0.0,
        "avg_bytes_per_succeeded_url": round(total_bytes / len(succeeded)) if succeeded else 0,
        "results": per_url_metrics,
    }
    bench_key = _upload_benchmark_report(summary)
    print("\n================ BRONZE CRAWL BENCHMARK ================")
    print(f"Total URLs      : {summary['total_urls']} (OK: {summary['succeeded_urls']} | Adaptive: {summary['adaptive_succeeded']} | Fallback: {summary['fallback_succeeded']} | Fail/Skip: {summary['failed_or_skipped']})")
    print(f"Total Pages     : {summary['total_pages_captured']}")
    print(f"Total Raw HTML  : {summary['total_raw_html_bytes']:,} B ({summary['total_raw_html_mb']} MB)")
    print(f"Total Time      : {summary['total_elapsed_s']}s (Avg: {summary['avg_elapsed_per_url_s']}s / URL)")
    print(f"Benchmark JSON  : s3://{settings.bucket_name}/{bench_key}")
    print("========================================================")

    return uploaded_keys


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ACDP v2 Bronze Crawler (Raw Rendered HTML -> Cloudflare R2)"
    )
    parser.add_argument(
        "--url",
        action="append",
        dest="urls",
        help="Target URL to crawl (repeatable). Defaults to curated competition list.",
    )
    parser.add_argument(
        "--from-discovery",
        action="store_true",
        help="Load URLs from R2 bronze/_discovery/latest_manifest.json",
    )
    parser.add_argument(
        "--all-sources",
        action="store_true",
        help="Merge curated DEFAULT_URLS with R2 discovery manifest (deduplicated).",
    )
    parser.add_argument(
        "--max-urls",
        type=int,
        default=0,
        help="Optional cap on number of URLs to crawl (0 = all).",
    )
    parser.add_argument(
        "--follow-source2",
        action="store_true",
        help="Follow verified Source 2 official competition URLs discovered inside Source 1 HTML (1-hop max).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    if args.urls:
        urls = args.urls
    elif args.all_sources:
        discovery_urls = _load_urls_from_r2_discovery()
        urls = _merge_unique_urls(DEFAULT_URLS, discovery_urls)
    elif args.from_discovery:
        urls = _load_urls_from_r2_discovery()
    else:
        urls = list(DEFAULT_URLS)

    if args.max_urls > 0:
        urls = urls[: args.max_urls]

    asyncio.run(crawl_urls_to_bronze(urls, follow_source2=args.follow_source2))


if __name__ == "__main__":
    main()
