"""Unit tests verifying multi-key Gemini + Groq + OpenRouter LLM fallback across all ACDP layers."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import Any

import pytest

from acdp.api.services import rag_service
from acdp.config import AppConfig
from acdp.v2 import bronze_crawl, silver_transform
from acdp.v2.schemas import CompetitionExtractionResult


def test_config_get_gemini_api_keys_discovers_numbered_keys_and_deduplicates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AppConfig.get_gemini_api_keys loads primary, #2-#5, dynamic #6, and CSV keys without duplicates."""
    monkeypatch.setenv("GEMINI_API_KEY_6", "key-6-env")
    monkeypatch.setenv("GEMINI_API_KEY_5", "key-5-env")
    cfg = AppConfig(
        gemini_api_key="key-1",
        gemini_api_key_2="key-2",
        gemini_api_key_3="key-3",
        gemini_api_key_4="key-2",  # duplicate should be dropped
        gemini_api_key_5="key-5",
        gemini_api_keys="key-csv-1, your_gemini_api_key_here, key-3, key-csv-2",
    )
    keys = cfg.get_gemini_api_keys()
    assert keys == ["key-1", "key-2", "key-3", "key-5", "key-csv-1", "key-csv-2", "key-5-env", "key-6-env"]


def test_silver_fallback_pool_fails_over_from_gemini_503_429_to_groq(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_FallbackInstructorPool rotates past Gemini 503 & 429 and succeeds via Groq."""
    targets = [
        {"provider": "gemini", "model": "gemini-3.5-flash-lite", "api_key": "g1", "base_url": "https://g1", "label": "gemini[1]"},
        {"provider": "gemini", "model": "gemini-3.5-flash-lite", "api_key": "g2", "base_url": "https://g2", "label": "gemini[2]"},
        {"provider": "groq", "model": "qwen/qwen3.8-27b", "api_key": "gq", "base_url": "https://groq", "label": "groq"},
        {"provider": "openrouter", "model": "google/gemma-4-31b-it:free", "api_key": "or", "base_url": "https://or", "label": "openrouter"},
    ]
    pool = silver_transform._FallbackInstructorPool(targets, cooldown_seconds=90.0)
    calls: list[str] = []

    class _FakeCompletions:
        def __init__(self, idx: int) -> None:
            self.idx = idx

        def create(self, **_kwargs: Any) -> CompetitionExtractionResult:
            calls.append(targets[self.idx]["label"])
            if self.idx == 0:
                raise RuntimeError('503 UNAVAILABLE: "This model is currently experiencing high demand."')
            if self.idx == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")
            return CompetitionExtractionResult(is_competition=False, reasoning="ok via groq", competitions=[])

    def _fake_get_client(idx: int) -> Any:
        return SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions(idx)))

    monkeypatch.setattr(pool, "_get_client", _fake_get_client)

    res = pool.extract(
        response_model=CompetitionExtractionResult,
        messages=[{"role": "user", "content": "hi"}],
    )
    assert res.reasoning == "ok via groq"
    assert calls == ["gemini[1]", "gemini[2]", "groq"]
    assert pool.last_used_provider == "groq"
    assert pool.last_used_model == "qwen/qwen3.8-27b"

    # Second call should skip cooled-down Gemini keys and hit Groq directly
    calls.clear()
    res2 = pool.extract(
        response_model=CompetitionExtractionResult,
        messages=[{"role": "user", "content": "hi again"}],
    )
    assert res2.reasoning == "ok via groq"
    assert calls[0] == "groq"


def test_silver_fallback_pool_reaches_openrouter_when_all_previous_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_FallbackInstructorPool reaches Tier-3 OpenRouter :free if Gemini and Groq fail."""
    targets = [
        {"provider": "gemini", "model": "gemini-3.5-flash-lite", "api_key": "g1", "base_url": "https://g1", "label": "gemini[1]"},
        {"provider": "groq", "model": "qwen/qwen3.8-27b", "api_key": "gq", "base_url": "https://groq", "label": "groq"},
        {"provider": "openrouter", "model": "google/gemma-4-31b-it:free", "api_key": "or", "base_url": "https://or", "label": "openrouter"},
    ]
    pool = silver_transform._FallbackInstructorPool(targets)

    def _fake_get_client(idx: int) -> Any:
        class _C:
            def create(self, **_kwargs: Any) -> CompetitionExtractionResult:
                if idx < 2:
                    raise RuntimeError("503 UNAVAILABLE")
                return CompetitionExtractionResult(is_competition=False, reasoning="ok via openrouter", competitions=[])
        return SimpleNamespace(chat=SimpleNamespace(completions=_C()))

    monkeypatch.setattr(pool, "_get_client", _fake_get_client)
    res = pool.extract(response_model=CompetitionExtractionResult, messages=[{"role": "user", "content": "x"}])
    assert res.reasoning == "ok via openrouter"
    assert pool.last_used_provider == "openrouter"


def test_silver_extract_competition_hybrid_keeps_custom_mock_client_compatible() -> None:
    """Passing a plain mock client to extract_competition_hybrid still invokes client.chat.completions.create."""
    seen: dict[str, Any] = {}

    class _MockClient:
        class _Chat:
            class _Comp:
                def create(self, **kwargs: Any) -> CompetitionExtractionResult:
                    seen["called"] = True
                    seen["response_model"] = kwargs["response_model"]
                    return CompetitionExtractionResult(is_competition=False, reasoning="mock", competitions=[])
            completions = _Comp()
        chat = _Chat()

    signals = silver_transform.DeterministicSignals(source_domain="example.vn", source_url="https://example.vn", is_html=True)
    out = silver_transform.extract_competition_hybrid(_MockClient(), signals, "# Example")
    assert seen["called"] is True
    assert out.reasoning == "mock"


def test_bronze_build_crawler_llm_candidates_includes_all_providers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_build_crawler_llm_candidates arms every Gemini key, then Groq, then OpenRouter :free."""
    monkeypatch.setattr(type(bronze_crawl.settings), "get_gemini_api_keys", lambda _self: ["g1", "g2", "g3"])
    monkeypatch.setattr(bronze_crawl.settings, "llm_fallback_enabled", True)
    monkeypatch.setattr(
        type(bronze_crawl.settings),
        "get_llm_fallback_chain",
        lambda _self: [
            {"provider": "gemini", "model": "gemini-3.5-flash-lite", "litellm_model": "gemini/gemini-3.5-flash-lite", "api_key": "g1"},
            {"provider": "groq", "model": "qwen/qwen3.8-27b", "litellm_model": "groq/qwen/qwen3.8-27b", "api_key": "gq"},
            {"provider": "openrouter", "model": "google/gemma-4-31b-it:free", "litellm_model": "openrouter/google/gemma-4-31b-it:free", "api_key": "or"},
        ],
    )
    cands = bronze_crawl._build_crawler_llm_candidates("gemini/gemini-3.5-flash-lite", "g1")
    assert [c["provider"] for c in cands] == [
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "groq/qwen/qwen3.8-27b",
        "openrouter/google/gemma-4-31b-it:free",
    ]
    assert [c["api_token"] for c in cands] == ["g1", "g2", "g3", "gq", "or"]


@pytest.mark.heavy_extras
def test_bronze_adaptive_query_expansion_fails_over_from_503_to_groq(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_attach_crawler_patches query expansion rotates past Gemini 503 to Groq and parses queries."""
    import crawl4ai.utils as c4_utils
    from crawl4ai.adaptive_crawler import EmbeddingStrategy

    class _FakeStrategy(EmbeddingStrategy):
        def __init__(self) -> None:
            self._validation_queries: list[str] = []

        def _get_query_llm_config_dict(self) -> dict[str, Any]:
            return {"provider": "gemini/gemini-3.5-flash-lite", "api_token": "g1"}

        async def _get_embeddings(self, texts: list[str]) -> list[list[float]]:
            return [[0.1] * 4 for _ in texts]

    strategy = _FakeStrategy()
    adaptive = SimpleNamespace(strategy=strategy, config=SimpleNamespace(link_preview_timeout=5), crawler=None)
    monkeypatch.setattr(
        bronze_crawl,
        "_build_crawler_llm_candidates",
        lambda _p, _k: [
            {"label": "gemini[1]", "provider": "gemini/gemini-3.5-flash-lite", "api_token": "g1", "base_url": None},
            {"label": "groq", "provider": "groq/qwen/qwen3.8-27b", "api_token": "gq", "base_url": "https://api.groq.com/openai/v1"},
        ],
    )
    attempted: list[str] = []

    def _fake_completion(**kwargs: Any) -> Any:
        attempted.append(kwargs["provider"])
        if "gemini" in kwargs["provider"]:
            raise RuntimeError("503 UNAVAILABLE: high demand")
        payload = json.dumps({"queries": ["prize", "rules", "deadline", "eligibility"]})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=payload))])

    monkeypatch.setattr(c4_utils, "perform_completion_with_backoff", _fake_completion)

    bronze_crawl._attach_crawler_patches(adaptive, "gemini/gemini-3.5-flash-lite", "g1")
    embs, train_q = asyncio.run(strategy.map_query_semantic_space("competition rules", n_synthetic=4))
    assert attempted == ["gemini/gemini-3.5-flash-lite", "groq/qwen/qwen3.8-27b"]
    assert len(embs) == len(train_q)
    assert strategy._validation_queries


def test_rag_service_recognizes_gemini_503_unavailable_as_recoverable() -> None:
    """rag_service._is_recoverable_rate_or_server_error flags Gemini 503 UNAVAILABLE / high demand."""
    exc = RuntimeError(
        'litellm.ServiceUnavailableError: {"error": {"code": 503, "message": "This model is currently experiencing high demand.", "status": "UNAVAILABLE"}}'
    )
    assert rag_service._is_recoverable_rate_or_server_error(exc) is True
    assert rag_service._is_recoverable_rate_or_server_error(RuntimeError("Invalid request format")) is False
