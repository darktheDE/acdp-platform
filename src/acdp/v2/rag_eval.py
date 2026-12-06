"""NT-012 / EXP-0001: Dual-Layer RAG (v2) Evaluation Harness using Ragas.

Compares three retrieval architectures on the same chunk corpus and generator:
  - System A: Naive Dense Vector Search (Qdrant @cf/baai/bge-m3, no Gold pre-filtering)
  - System B: Lexical BM25 (rank_bm25 over Qdrant Silver chunks)
  - System C: ACDP v2 Dual-Layer RAG (Qdrant @cf/baai/bge-m3 + Gold OBT Metadata Pre-Filtering)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import statistics
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from qdrant_client import QdrantClient

try:
    from ragas.llms import BaseRagasLLM
except ImportError:  # pragma: no cover - optional eval extra

    class BaseRagasLLM:  # type: ignore[no-redef]
        """Fallback stub when optional ragas dependency is not installed."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass


from acdp.api.services.rag_service import (  # noqa: E402
    RetrievalConfig,
    RetrievedChunk,
    answer_with_contexts,
    retrieve_contexts,
)
from acdp.config import settings  # noqa: E402
from acdp.v2.experiment_store import ensure_experiment_file  # noqa: E402

if TYPE_CHECKING:
    from langchain_core.outputs import LLMResult
    from langchain_core.prompt_values import PromptValue

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_DATASET_PATH = Path("docs/experiments/data/0001-golden-queries.jsonl")
DEFAULT_CHECKPOINT_PATH = Path("docs/experiments/data/0001-generations-checkpoint.json")
DEFAULT_SCORE_CHECKPOINT_PATH = Path("docs/experiments/data/0001-ragas-checkpoint.json")
DEFAULT_OUT_PATH = Path("docs/experiments/data/0001-results.json")

_RAGAS_METRIC_COLS = (
    "faithfulness",
    "answer_relevancy",
    "llm_context_precision_with_reference",
    "context_recall",
)


@dataclass
class QueryEvalRecord:
    """Single evaluated query record for one retrieval system."""

    id: str
    category: str
    system: str
    question: str
    reference: str
    answer: str
    retrieved_contexts: list[str]
    retrieved_urls: list[str]
    latency_ms: int
    provider: str
    expected_urls: list[str] = field(default_factory=list)


def _tokenize_bm25(text: str) -> list[str]:
    return re.findall(r"\w+", (text or "").lower(), flags=re.UNICODE)


class BM25CorpusRetriever:
    """In-memory BM25 retriever over Qdrant Silver chunks for fair Baseline B ablation."""

    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        from rank_bm25 import BM25Okapi  # type: ignore[import-not-found]

        self.chunks = chunks
        self._corpus_tokens = [_tokenize_bm25(c.text) for c in chunks]
        self._bm25 = BM25Okapi(self._corpus_tokens) if chunks else None

    @classmethod
    def from_qdrant(
        cls,
        qdrant_client: QdrantClient,
        collection_name: str,
        batch_size: int = 256,
    ) -> BM25CorpusRetriever:
        chunks: list[RetrievedChunk] = []
        offset = None
        while True:
            points, next_offset = qdrant_client.scroll(
                collection_name=collection_name,
                limit=batch_size,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for pt in points:
                payload = pt.payload or {}
                meta = payload.get("metadata") or {}
                domain = str(meta.get("domain") or "unknown")
                chunks.append(
                    RetrievedChunk(
                        text=str(payload.get("page_content") or ""),
                        domain=domain,
                        source_url=str(meta.get("source_url") or f"https://{domain}"),
                        crawl_date=str(meta.get("crawl_date") or ""),
                        metadata=meta,
                    )
                )
            if next_offset is None:
                break
            offset = next_offset
        return cls(chunks)

    def retrieve(self, query: str, top_k: int = 6) -> list[RetrievedChunk]:
        if not self.chunks or self._bm25 is None:
            return []
        q_tokens = _tokenize_bm25(query)
        if not q_tokens:
            return []
        scores = self._bm25.get_scores(q_tokens)
        ranked = sorted(range(len(scores)), key=lambda idx: scores[idx], reverse=True)
        out: list[RetrievedChunk] = []
        for idx in ranked[:top_k]:
            if scores[idx] <= 0:
                continue
            c = self.chunks[idx]
            out.append(
                RetrievedChunk(
                    text=c.text,
                    domain=c.domain,
                    source_url=c.source_url,
                    crawl_date=c.crawl_date,
                    score=float(scores[idx]),
                    metadata=c.metadata,
                )
            )
        return out


def load_golden_dataset(path: Path, limit: int = 0, per_category: int = 0) -> list[dict[str, Any]]:
    """Load JSONL golden evaluation queries with optional stratified per-category sampling."""
    path = ensure_experiment_file(path)
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            raw = line.strip()
            if not raw:
                continue
            rows.append(json.loads(raw))

    if per_category > 0:
        counts: dict[str, int] = {}
        stratified: list[dict[str, Any]] = []
        for row in rows:
            cat = str(row.get("category") or "general")
            seen = counts.get(cat, 0)
            if seen < per_category:
                stratified.append(row)
                counts[cat] = seen + 1
        rows = stratified

    return rows[:limit] if limit > 0 else rows


def _percentile(values: list[int], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * pct
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(ordered[int(k)])
    return float(ordered[f] * (c - k) + ordered[c] * (k - f))


def _safe_mean(values: list[float]) -> float:
    valid = [float(v) for v in values if v is not None and not math.isnan(float(v))]
    return round(statistics.mean(valid), 4) if valid else 0.0


def _normalize_url(url: str) -> str:
    raw = (url or "").strip().lower().rstrip("/")
    if raw.startswith("http://"):
        raw = "https://" + raw[7:]
    return raw


def _url_matches(expected: str, retrieved: str) -> bool:
    exp = _normalize_url(expected)
    ret = _normalize_url(retrieved)
    if not exp or not ret:
        return False
    return ret == exp or ret.startswith(exp + "/") or exp.startswith(ret + "/")


def _is_transient_judge_error(exc: Exception) -> bool:
    msg = str(exc).upper()
    return any(
        token in msg
        for token in ("429", "RESOURCE_EXHAUSTED", "RATE LIMIT", "QUOTA", "500", "502", "503", "504", "TIMEOUT")
    )


class RotatingRagasLLM(BaseRagasLLM):
    """Thread-safe round-robin Ragas LLM wrapper with cooldown failover across Gemini keys and Groq."""

    def __init__(
        self,
        backends: list[tuple[str, Any]],
        cooldown_seconds: float = 35.0,
        max_wait_cycles: int = 2,
    ) -> None:
        if not backends:
            raise ValueError("RotatingRagasLLM requires at least one LLM backend.")
        super().__init__()
        self.backends = backends
        self.cooldown_seconds = cooldown_seconds
        self.max_wait_cycles = max_wait_cycles
        self._lock = threading.Lock()
        self._cursor = 0
        self._cooldowns: dict[int, float] = {}

    def set_run_config(self, run_config: Any) -> None:
        self.run_config = run_config
        for _, backend in self.backends:
            if hasattr(backend, "set_run_config"):
                backend.set_run_config(run_config)

    def is_finished(self, response: LLMResult) -> bool:
        first_backend = self.backends[0][1]
        if hasattr(first_backend, "is_finished"):
            return bool(first_backend.is_finished(response))
        return True

    def _ordered_indices(self) -> tuple[list[int], float]:
        """Return (ready_indices, earliest_ready_at) in round-robin order."""
        n = len(self.backends)
        now = time.monotonic()
        with self._lock:
            start = self._cursor % n
            self._cursor += 1
            rotated = [(start + offset) % n for offset in range(n)]
            ready = [idx for idx in rotated if self._cooldowns.get(idx, 0.0) <= now]
            cooling_times = [self._cooldowns[idx] for idx in rotated if self._cooldowns.get(idx, 0.0) > now]
        earliest = min(cooling_times) if cooling_times else now
        return ready, earliest

    def _mark_cooldown(self, idx: int) -> None:
        with self._lock:
            self._cooldowns[idx] = time.monotonic() + self.cooldown_seconds

    def generate_text(
        self,
        prompt: PromptValue,
        n: int = 1,
        temperature: float = 0.01,
        stop: list[str] | None = None,
        callbacks: Any = None,
    ) -> LLMResult:
        last_exc: Exception | None = None
        for cycle in range(self.max_wait_cycles + 1):
            ready, earliest = self._ordered_indices()
            if not ready:
                if cycle >= self.max_wait_cycles:
                    break
                wait_s = max(0.2, min(self.cooldown_seconds, earliest - time.monotonic()))
                time.sleep(wait_s)
                continue
            for idx in ready:
                _, backend = self.backends[idx]
                try:
                    return backend.generate_text(
                        prompt,
                        n=n,
                        temperature=temperature,
                        stop=stop,
                        callbacks=callbacks,
                    )
                except Exception as exc:
                    last_exc = exc
                    if _is_transient_judge_error(exc):
                        self._mark_cooldown(idx)
            if cycle < self.max_wait_cycles and last_exc is not None and _is_transient_judge_error(last_exc):
                time.sleep(min(5.0, self.cooldown_seconds))
        assert last_exc is not None
        raise last_exc

    async def agenerate_text(
        self,
        prompt: PromptValue,
        n: int = 1,
        temperature: float | None = 0.01,
        stop: list[str] | None = None,
        callbacks: Any = None,
    ) -> LLMResult:
        last_exc: Exception | None = None
        for cycle in range(self.max_wait_cycles + 1):
            ready, earliest = self._ordered_indices()
            if not ready:
                if cycle >= self.max_wait_cycles:
                    break
                wait_s = max(0.2, min(self.cooldown_seconds, earliest - time.monotonic()))
                await asyncio.sleep(wait_s)
                continue
            for idx in ready:
                _, backend = self.backends[idx]
                try:
                    return await backend.agenerate_text(
                        prompt,
                        n=n,
                        temperature=temperature,
                        stop=stop,
                        callbacks=callbacks,
                    )
                except Exception as exc:
                    last_exc = exc
                    if _is_transient_judge_error(exc):
                        self._mark_cooldown(idx)
            if cycle < self.max_wait_cycles and last_exc is not None and _is_transient_judge_error(last_exc):
                await asyncio.sleep(min(5.0, self.cooldown_seconds))
        assert last_exc is not None
        raise last_exc


def _build_ragas_evaluators(judge: str = "auto") -> tuple[Any, Any, int]:
    """Initialize rotating Ragas LLM judge (Gemini key pool + Groq) & Cloudflare BGE-M3 embeddings."""
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper

    backends: list[tuple[str, Any]] = []
    if judge in ("auto", "gemini"):
        gemini_keys = settings.get_gemini_api_keys()
        if gemini_keys:
            from langchain_google_genai import ChatGoogleGenerativeAI  # type: ignore[import-not-found]

            chat_model = settings.get_chat_model()
            for idx, api_key in enumerate(gemini_keys, 1):
                llm = ChatGoogleGenerativeAI(
                    model=chat_model,
                    google_api_key=api_key,
                    temperature=0.0,
                    max_retries=1,
                )
                backends.append((f"gemini-{idx}", LangchainLLMWrapper(llm)))
        elif judge == "gemini":
            raise RuntimeError("GEMINI_API_KEY (or GEMINI_API_KEY_2..4 / GOOGLE_API_KEY) is required for --judge gemini.")

    if judge in ("auto", "groq"):
        groq_key = settings.groq_api_key.strip()
        if groq_key:
            from langchain_openai import ChatOpenAI  # type: ignore[import-not-found]

            groq_model = settings.groq_chat_model.strip() or "qwen/qwen3.8-27b"
            if groq_model == "llama-3.3-70b-versatile":
                groq_model = "qwen/qwen3.8-27b"
            llm = ChatOpenAI(
                model=groq_model,
                api_key=groq_key,
                base_url="https://api.groq.com/openai/v1",
                temperature=0.0,
                max_retries=2,
                timeout=60,
            )
            backends.append(("groq", LangchainLLMWrapper(llm)))
        elif judge == "groq":
            raise RuntimeError("GROQ_API_KEY is required when --judge groq is selected.")

    if not backends:
        raise RuntimeError("No judge LLM keys configured (set GEMINI_API_KEY* or GROQ_API_KEY in .env).")

    from acdp.v2.rag_ingest import CloudflareWorkersAIEmbeddings

    rotating_llm = RotatingRagasLLM(backends=backends)
    return rotating_llm, LangchainEmbeddingsWrapper(CloudflareWorkersAIEmbeddings()), len(backends)


def _is_row_fully_scored(row: dict[str, Any]) -> bool:
    return all(
        row.get(k) is not None and not (isinstance(row.get(k), float) and math.isnan(float(row[k])))
        for k in ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    )


def _save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def score_records_with_ragas(
    records: list[QueryEvalRecord],
    judge: str = "auto",
    batch_size: int = 6,
    score_checkpoint_path: Path | None = None,
    max_workers: int | None = None,
) -> list[dict[str, Any]]:
    """Run batched Ragas evaluation with incremental score checkpointing."""
    from datasets import Dataset
    from ragas import evaluate
    from ragas.metrics import (
        AnswerRelevancy,
        Faithfulness,
        LLMContextPrecisionWithReference,
        LLMContextRecall,
    )
    from ragas.run_config import RunConfig

    completed_map: dict[tuple[str, str], dict[str, Any]] = {}
    if score_checkpoint_path is not None and score_checkpoint_path.exists():
        raw_scored = json.loads(score_checkpoint_path.read_text(encoding="utf-8"))
        for row in raw_scored:
            if _is_row_fully_scored(row):
                completed_map[(str(row["system"]), str(row["id"]))] = row
        if completed_map:
            print(f">> Loaded {len(completed_map)} scored rows from {score_checkpoint_path}")

    pending = [rec for rec in records if (rec.system, rec.id) not in completed_map]
    if pending:
        eval_llm, eval_embeddings, num_backends = _build_ragas_evaluators(judge=judge)
        workers = max_workers if max_workers and max_workers > 0 else min(4, max(1, num_backends))
        metrics = [
            Faithfulness(llm=eval_llm),
            AnswerRelevancy(llm=eval_llm, embeddings=eval_embeddings, strictness=1),
            LLMContextPrecisionWithReference(llm=eval_llm),
            LLMContextRecall(llm=eval_llm),
        ]
        step = max(1, batch_size)
        for start in range(0, len(pending), step):
            batch = pending[start : start + step]
            ds = Dataset.from_dict(
                {
                    "user_input": [r.question for r in batch],
                    "response": [r.answer for r in batch],
                    "retrieved_contexts": [r.retrieved_contexts or [""] for r in batch],
                    "reference": [r.reference for r in batch],
                }
            )
            result = evaluate(
                dataset=ds,
                metrics=metrics,
                run_config=RunConfig(timeout=90, max_retries=3, max_wait=20, max_workers=workers),
                raise_exceptions=False,
            )
            df = result.to_pandas()
            for idx, rec in enumerate(batch):
                row_dict = asdict(rec)
                for col in _RAGAS_METRIC_COLS:
                    if col in df.columns:
                        val = df.iloc[idx][col]
                        norm_key = "context_precision" if col == "llm_context_precision_with_reference" else col
                        row_dict[norm_key] = (
                            None if val is None or (isinstance(val, float) and math.isnan(val)) else round(float(val), 4)
                        )
                completed_map[(rec.system, rec.id)] = row_dict
            if score_checkpoint_path is not None:
                _save_json(score_checkpoint_path, list(completed_map.values()))
                print(
                    f">> Scored batch {start + len(batch)}/{len(pending)} "
                    f"(saved {len(completed_map)} total scored rows to {score_checkpoint_path})"
                )

    return [completed_map[(rec.system, rec.id)] for rec in records]


def summarize_system_scores(scored_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Aggregate mean Ragas metrics, URL recall, citation rate, and latency percentiles per system."""
    by_sys: dict[str, list[dict[str, Any]]] = {}
    for row in scored_rows:
        by_sys.setdefault(row["system"], []).append(row)

    summary: dict[str, dict[str, Any]] = {}
    for sys_name, rows in sorted(by_sys.items()):
        latencies = [int(r["latency_ms"]) for r in rows]

        url_recalls: list[float] = []
        cited_count = 0
        for r in rows:
            answer_lower = str(r.get("answer") or "").lower()
            if "nguồn:" in answer_lower or "http" in answer_lower:
                cited_count += 1
            expected = [u for u in (r.get("expected_urls") or []) if u]
            if expected:
                retrieved = [u for u in (r.get("retrieved_urls") or []) if u]
                matched = sum(1 for exp in expected if any(_url_matches(exp, ret) for ret in retrieved))
                url_recalls.append(matched / len(expected))

        summary[sys_name] = {
            "count": len(rows),
            "faithfulness": _safe_mean([r.get("faithfulness") for r in rows if r.get("faithfulness") is not None]),
            "answer_relevancy": _safe_mean([r.get("answer_relevancy") for r in rows if r.get("answer_relevancy") is not None]),
            "context_precision": _safe_mean([r.get("context_precision") for r in rows if r.get("context_precision") is not None]),
            "context_recall": _safe_mean([r.get("context_recall") for r in rows if r.get("context_recall") is not None]),
            "url_recall": round(statistics.mean(url_recalls), 4) if url_recalls else 0.0,
            "citation_rate": round(cited_count / len(rows), 4) if rows else 0.0,
            "latency_p50_ms": round(_percentile(latencies, 0.50), 1),
            "latency_p95_ms": round(_percentile(latencies, 0.95), 1),
            "latency_p99_ms": round(_percentile(latencies, 0.99), 1),
        }
    return summary


def _write_system_c_scorecard(scored_rows: list[dict[str, Any]], out_path: Path) -> None:
    """Write System C rows using compute_ragas_scorecard.py schema (`answer_relevance`)."""
    sys_c_rows = []
    for row in scored_rows:
        if row.get("system") != "C":
            continue
        sys_c_rows.append(
            {
                "id": row.get("id"),
                "category": row.get("category"),
                "question": row.get("question"),
                "faithfulness": row.get("faithfulness"),
                "answer_relevance": row.get("answer_relevancy"),
                "context_precision": row.get("context_precision"),
                "context_recall": row.get("context_recall"),
                "latency_ms": row.get("latency_ms"),
            }
        )
    if sys_c_rows:
        scorecard_path = out_path.parent / "0001-system-c-scorecard.json"
        _save_json(scorecard_path, {"system": "C", "results": sys_c_rows})


def run_evaluation(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    out_path: Path = DEFAULT_OUT_PATH,
    checkpoint_path: Path = DEFAULT_CHECKPOINT_PATH,
    score_checkpoint_path: Path = DEFAULT_SCORE_CHECKPOINT_PATH,
    systems: list[str] | None = None,
    limit: int = 0,
    per_category: int = 0,
    top_k: int = 4,
    sleep_seconds: float = 2.0,
    judge: str = "auto",
    from_checkpoint: bool = False,
    resume: bool = False,
    judge_batch_size: int = 6,
    judge_workers: int = 0,
    warmup: int = 0,
) -> dict[str, Any]:
    """Execute end-to-end retrieval + generation + Ragas evaluation across requested systems."""
    selected_systems = [s.upper() for s in (systems or ["A", "B", "C"])]
    queries = load_golden_dataset(dataset_path, limit=limit, per_category=per_category)
    if not queries:
        raise RuntimeError(f"Empty golden dataset: {dataset_path}")

    expected_urls_by_id = {q["id"]: list(q.get("expected_urls") or []) for q in queries}
    checkpoint_map: dict[tuple[str, str], QueryEvalRecord] = {}
    if (from_checkpoint or resume) and checkpoint_path.exists():
        raw_records = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        for r in raw_records:
            rec_data = dict(r)
            if not rec_data.get("expected_urls"):
                rec_data["expected_urls"] = expected_urls_by_id.get(rec_data["id"], [])
            rec = QueryEvalRecord(**rec_data)
            checkpoint_map[(rec.system, rec.id)] = rec
        print(f">> Loaded {len(checkpoint_map)} generated records from checkpoint: {checkpoint_path}")

    if from_checkpoint:
        records = [
            checkpoint_map[(sys_name, item["id"])]
            for sys_name in selected_systems
            for item in queries
            if (sys_name, item["id"]) in checkpoint_map
        ]
        if not records:
            raise RuntimeError(
                f"No matching checkpoint records found in {checkpoint_path} for systems={selected_systems}."
            )
    else:
        prev_cache_flag = settings.rag_cache_enabled
        settings.rag_cache_enabled = False
        bm25: BM25CorpusRetriever | None = None
        new_since_flush = 0
        try:
            if warmup > 0:
                for w_idx in range(warmup):
                    q_text = queries[w_idx % len(queries)]["question"]
                    retrieve_contexts(q_text, RetrievalConfig(use_gold_filter=True, limit=top_k, score_threshold=0.35))

            if "B" in selected_systems:
                qc = QdrantClient(url=settings.get_qdrant_url(), api_key=settings.get_qdrant_api_key(), timeout=20)
                bm25 = BM25CorpusRetriever.from_qdrant(qc, settings.get_qdrant_collection())

            records = []
            for sys_name in selected_systems:
                for idx, item in enumerate(queries, 1):
                    key = (sys_name, item["id"])
                    if resume and key in checkpoint_map:
                        rec = checkpoint_map[key]
                        records.append(rec)
                        print(f"[{sys_name}] {idx}/{len(queries)} {item['id']} | resumed from checkpoint")
                        continue

                    question = item["question"]
                    t0 = time.perf_counter()
                    if sys_name == "A":
                        chunks = retrieve_contexts(
                            question,
                            RetrievalConfig(use_gold_filter=False, limit=top_k, score_threshold=0.35),
                        )
                    elif sys_name == "B":
                        assert bm25 is not None
                        chunks = bm25.retrieve(question, top_k=top_k)
                    elif sys_name == "C":
                        chunks = retrieve_contexts(
                            question,
                            RetrievalConfig(use_gold_filter=True, limit=top_k, score_threshold=0.35),
                        )
                    else:
                        raise ValueError(f"Unsupported system '{sys_name}'. Expected A, B, or C.")

                    answer, citations, provider = ("", [], "none")
                    for attempt in range(1, 4):
                        try:
                            answer, citations, provider = answer_with_contexts(question, chunks)
                            break
                        except Exception as exc:
                            if attempt == 3:
                                raise
                            wait_s = 15 * attempt
                            print(f"[{sys_name}] {item['id']} rate-limited/failed (attempt {attempt}), sleeping {wait_s}s: {exc}")
                            time.sleep(wait_s)
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    rec = QueryEvalRecord(
                        id=item["id"],
                        category=item.get("category", "general"),
                        system=sys_name,
                        question=question,
                        reference=item["reference"],
                        answer=answer,
                        retrieved_contexts=[c.text for c in chunks],
                        retrieved_urls=[c.url for c in citations],
                        latency_ms=elapsed_ms,
                        provider=provider,
                        expected_urls=list(item.get("expected_urls") or []),
                    )
                    records.append(rec)
                    checkpoint_map[key] = rec
                    new_since_flush += 1
                    print(f"[{sys_name}] {idx}/{len(queries)} {item['id']} | {len(chunks)} chunks | {elapsed_ms}ms | {provider}")
                    if new_since_flush >= 3:
                        _save_json(checkpoint_path, [asdict(r) for r in checkpoint_map.values()])
                        new_since_flush = 0
                    if sleep_seconds > 0 and idx < len(queries):
                        time.sleep(sleep_seconds)

                _save_json(checkpoint_path, [asdict(r) for r in checkpoint_map.values()])
                new_since_flush = 0
        finally:
            settings.rag_cache_enabled = prev_cache_flag

        _save_json(checkpoint_path, [asdict(r) for r in checkpoint_map.values()])
        print(f">> Saved {len(checkpoint_map)} generated answers checkpoint to {checkpoint_path}")

    print(f">> Running Ragas judge scoring (judge={judge}, batch_size={judge_batch_size})...")
    scored_rows = score_records_with_ragas(
        records,
        judge=judge,
        batch_size=judge_batch_size,
        score_checkpoint_path=score_checkpoint_path,
        max_workers=judge_workers if judge_workers > 0 else None,
    )
    summary = summarize_system_scores(scored_rows)

    payload = {
        "dataset": str(dataset_path),
        "query_count": len(queries),
        "per_category": per_category,
        "top_k": top_k,
        "systems": selected_systems,
        "judge": judge,
        "summary": summary,
        "records": scored_rows,
    }
    _save_json(out_path, payload)
    _write_system_c_scorecard(scored_rows, out_path)
    print(f">> Saved evaluation results to {out_path}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return payload


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ACDP v2 Dual-Layer RAG Ragas Evaluator (NT-012)")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT_PATH)
    parser.add_argument("--score-checkpoint", type=Path, default=DEFAULT_SCORE_CHECKPOINT_PATH)
    parser.add_argument("--from-checkpoint", action="store_true", help="Skip generation and score from saved checkpoint")
    parser.add_argument("--resume", action="store_true", help="Resume generation and scoring from saved checkpoints")
    parser.add_argument("--judge", choices=["auto", "gemini", "groq"], default="auto", help="Ragas LLM judge provider")
    parser.add_argument("--judge-batch-size", type=int, default=6, help="Records per incremental Ragas scoring batch")
    parser.add_argument("--judge-workers", type=int, default=0, help="Concurrent Ragas judge workers (0=auto by key count)")
    parser.add_argument("--systems", nargs="+", default=["A", "B", "C"], choices=["A", "B", "C"])
    parser.add_argument("--limit", type=int, default=0, help="Limit number of queries for smoke testing")
    parser.add_argument("--per-category", type=int, default=0, help="Stratified sample size per category (e.g. 3 -> 12 queries)")
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--sleep", type=float, default=2.0, help="Delay between queries (seconds)")
    parser.add_argument("--warmup", type=int, default=0, help="Optional unmeasured retrieval warmup iterations")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    run_evaluation(
        dataset_path=args.dataset,
        out_path=args.out,
        checkpoint_path=args.checkpoint,
        score_checkpoint_path=args.score_checkpoint,
        systems=args.systems,
        limit=args.limit,
        per_category=args.per_category,
        top_k=args.top_k,
        sleep_seconds=args.sleep,
        judge=args.judge,
        from_checkpoint=args.from_checkpoint,
        resume=args.resume,
        judge_batch_size=args.judge_batch_size,
        judge_workers=args.judge_workers,
        warmup=args.warmup,
    )


if __name__ == "__main__":
    main()
