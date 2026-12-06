"""Offline unit tests for NT-012 Gold pre-filtering and Ragas evaluation harness."""

from __future__ import annotations

from pathlib import Path

import pytest

from acdp.api.services.rag_service import RetrievedChunk, build_gold_filter, infer_gold_filters
from acdp.config import AppConfig
from acdp.v2.experiment_store import has_r2_credentials
from acdp.v2.rag_eval import (
    DEFAULT_DATASET_PATH,
    BM25CorpusRetriever,
    load_golden_dataset,
    summarize_system_scores,
)

pytestmark = pytest.mark.heavy_extras


def test_infer_gold_filters_extracts_structured_intents() -> None:
    filters = infer_gold_filters("Tìm cuộc thi AI miễn phí đang mở đăng ký thi online")
    assert filters["is_free"] is True
    assert filters["mode_canonical"] == "Online"
    assert filters["registration_status"] == "open"
    assert filters["domain_slugs"] == "ai-data-science"


def test_build_gold_filter_constructs_qdrant_must_conditions() -> None:
    q_filter = build_gold_filter(
        domain_filter="challenge.zalo.ai",
        gold_filters={"mode_canonical": "Online", "is_free": True, "registration_status": "open"},
    )
    assert q_filter is not None
    keys = {cond.key for cond in q_filter.must}
    assert keys == {"metadata.domain", "metadata.mode_canonical", "metadata.registration_status", "metadata.is_free"}


def test_bm25_corpus_retriever_ranks_relevant_chunk_first() -> None:
    chunks = [
        RetrievedChunk(text="Zalo AI Challenge 2026 giải thưởng 304 triệu đồng", domain="challenge.zalo.ai", source_url="https://challenge.zalo.ai", crawl_date="2026-11-23"),
        RetrievedChunk(text="Code Tour 2026 thi lập trình cá nhân", domain="codetour.org", source_url="https://codetour.org", crawl_date="2026-11-23"),
        RetrievedChunk(text="RMIT Hackathon 2026 tổ chức tại cơ sở Nam Sài Gòn", domain="rmit-hackathon.com", source_url="https://rmit-hackathon.com", crawl_date="2026-11-23"),
        RetrievedChunk(text="LotusHacks 2026 cuộc thi công nghệ dành cho sinh viên", domain="lotushack.org", source_url="https://lotushack.org", crawl_date="2026-11-23"),
    ]
    bm25 = BM25CorpusRetriever(chunks)
    hits = bm25.retrieve("giải thưởng Zalo AI Challenge", top_k=1)
    assert len(hits) == 1
    assert hits[0].domain == "challenge.zalo.ai"


@pytest.mark.local_experiment
def test_golden_dataset_has_20_valid_queries() -> None:
    target_path = Path(DEFAULT_DATASET_PATH)
    if not target_path.is_file() and not has_r2_credentials(AppConfig(_env_file=None)):
        pytest.skip("R2 experiment dataset not present locally and R2 credentials not configured.")
    rows = load_golden_dataset(target_path)
    assert len(rows) == 20
    categories = {r["category"] for r in rows}
    assert categories == {"deadline", "team_size", "domain_mode", "prize"}
    for row in rows:
        assert row["question"].strip()
        assert row["reference"].strip()
        assert row["expected_urls"]


def test_summarize_system_scores_aggregates_metrics_and_percentiles() -> None:
    rows = [
        {"system": "A", "faithfulness": 0.8, "answer_relevancy": 0.7, "context_precision": 0.6, "context_recall": 0.5, "latency_ms": 1000},
        {"system": "A", "faithfulness": 1.0, "answer_relevancy": 0.9, "context_precision": 0.8, "context_recall": 0.7, "latency_ms": 2000},
    ]
    summary = summarize_system_scores(rows)
    assert summary["A"]["count"] == 2
    assert summary["A"]["faithfulness"] == 0.9
    assert summary["A"]["latency_p50_ms"] == 1500.0
    assert summary["A"]["latency_p95_ms"] == 1950.0


def test_percentile_semantic_chunker_splits_on_topic_shift_without_deprecation() -> None:
    """Verify PercentileSemanticChunker splits semantically distant topics cleanly (RFC-0001 R6)."""
    from langchain_core.documents import Document
    from langchain_core.embeddings import Embeddings

    from acdp.v2.rag_ingest import build_chunker, chunk_single_document

    class _TopicEmbeddings(Embeddings):
        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            vecs = []
            for text in texts:
                if "giải thưởng" in text.lower() or "tiền" in text.lower():
                    vecs.append([1.0, 0.0, 0.0])
                else:
                    vecs.append([0.0, 1.0, 0.0])
            return vecs

        def embed_query(self, text: str) -> list[float]:
            return self.embed_documents([text])[0]

    chunker = build_chunker(_TopicEmbeddings())
    chunker.min_chunk_size = 40
    doc = Document(
        page_content=(
            "Giải thưởng cuộc thi AI Challenge 2026 lên tới 300 triệu đồng tiền mặt. "
            "Giải nhất nhận tiền thưởng trực tiếp và cúp lưu niệm từ ban tổ chức. "
            "Thể lệ đăng ký yêu cầu đội thi gồm hai đến bốn sinh viên chính quy tại trường đại học."
        ),
        metadata={"domain": "aichallenge.vn", "source_url": "https://aichallenge.vn"},
    )
    parts = chunk_single_document(chunker, doc)
    assert len(parts) >= 2
    assert all("[Nguồn: aichallenge.vn | URL: https://aichallenge.vn]" in p.page_content for p in parts)
    assert [p.metadata["chunk_index"] for p in parts] == list(range(len(parts)))


def test_config_get_gemini_api_keys_dedup_and_placeholder_filter() -> None:
    """Verify AppConfig.get_gemini_api_keys() collects, deduplicates, filters placeholders, and keeps 3-tier chain."""
    from acdp.config import AppConfig

    cfg = AppConfig(
        _env_file=None,
        gemini_api_key="key-1",
        gemini_api_key_2="your_gemini_api_key_here",
        gemini_api_key_3="key-2",
        gemini_api_key_4="key-1",
        gemini_api_keys="key-3, changeme, key-2",
        google_api_key="ignored-when-primary-set",
        groq_api_key="gsk-test",
        openrouter_api_key="or-test",
    )
    assert cfg.get_gemini_api_keys() == ["key-1", "key-2", "key-3"]
    chain = cfg.get_llm_fallback_chain()
    assert [tier["provider"] for tier in chain] == ["gemini", "groq", "openrouter"]
    assert chain[0]["api_key"] == "key-1"

    fallback_cfg = AppConfig(
        _env_file=None,
        gemini_api_key="",
        gemini_api_key_2="",
        gemini_api_key_3="",
        gemini_api_key_4="",
        gemini_api_keys="",
        google_api_key="key-google-only",
    )
    assert fallback_cfg.get_gemini_api_keys() == ["key-google-only"]


@pytest.mark.local_experiment
def test_load_golden_dataset_per_category_stratified_12() -> None:
    """Verify stratified sampling returns 3 queries per category (12 total) across all 4 categories."""
    target_path = Path(DEFAULT_DATASET_PATH)
    if not target_path.is_file() and not has_r2_credentials(AppConfig(_env_file=None)):
        pytest.skip("R2 experiment dataset not present locally and R2 credentials not configured.")
    rows = load_golden_dataset(target_path, per_category=3)
    assert len(rows) == 12
    counts: dict[str, int] = {}
    for row in rows:
        cat = row["category"]
        counts[cat] = counts.get(cat, 0) + 1
    assert counts == {"deadline": 3, "team_size": 3, "domain_mode": 3, "prize": 3}


def test_rotating_ragas_llm_round_robin_and_429_failover() -> None:
    """Verify RotatingRagasLLM distributes load round-robin and fails over on 429 RESOURCE_EXHAUSTED."""
    import asyncio

    from langchain_core.outputs import Generation, LLMResult
    from langchain_core.prompt_values import StringPromptValue

    from acdp.v2.rag_eval import RotatingRagasLLM

    calls: list[str] = []

    class _FakeBackend:
        def __init__(self, name: str, fail_429: bool = False) -> None:
            self.name = name
            self.fail_429 = fail_429

        def set_run_config(self, run_config) -> None:
            self.run_config = run_config

        def is_finished(self, response: LLMResult) -> bool:
            return True

        def generate_text(self, prompt, n=1, temperature=0.01, stop=None, callbacks=None) -> LLMResult:
            calls.append(f"sync:{self.name}")
            if self.fail_429:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return LLMResult(generations=[[Generation(text=f"ok:{self.name}")]])

        async def agenerate_text(self, prompt, n=1, temperature=0.01, stop=None, callbacks=None) -> LLMResult:
            calls.append(f"async:{self.name}")
            if self.fail_429:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return LLMResult(generations=[[Generation(text=f"ok:{self.name}")]])

    rot = RotatingRagasLLM(
        backends=[("b1", _FakeBackend("b1", fail_429=True)), ("b2", _FakeBackend("b2", fail_429=False))],
        cooldown_seconds=30.0,
    )
    prompt = StringPromptValue(text="Evaluate faithfulness")

    sync_res = rot.generate_text(prompt)
    assert sync_res.generations[0][0].text == "ok:b2"
    assert calls[:2] == ["sync:b1", "sync:b2"]

    async_res = asyncio.run(rot.agenerate_text(prompt))
    assert async_res.generations[0][0].text == "ok:b2"
    assert calls[-1] == "async:b2"


def test_summarize_system_scores_url_recall_citation_and_p99() -> None:
    """Verify deterministic url_recall, citation_rate, and latency_p99_ms aggregation."""
    rows = [
        {
            "system": "C",
            "faithfulness": 0.95,
            "answer_relevancy": 0.90,
            "context_precision": 0.88,
            "context_recall": 0.85,
            "latency_ms": 1000,
            "answer": "Hạn là 16/11/2026 (Nguồn: https://challenge.zalo.ai).",
            "expected_urls": ["https://challenge.zalo.ai"],
            "retrieved_urls": ["https://challenge.zalo.ai/rules"],
        },
        {
            "system": "C",
            "faithfulness": 0.91,
            "answer_relevancy": 0.86,
            "context_precision": 0.84,
            "context_recall": 0.81,
            "latency_ms": 2000,
            "answer": "Chưa tìm thấy nguồn xác thực.",
            "expected_urls": ["https://qvic.vn", "https://codetour.org"],
            "retrieved_urls": ["https://qvic.vn"],
        },
    ]
    summary = summarize_system_scores(rows)
    assert summary["C"]["url_recall"] == 0.75
    assert summary["C"]["citation_rate"] == 0.5
    assert summary["C"]["latency_p99_ms"] == 1990.0
