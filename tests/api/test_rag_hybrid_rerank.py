"""Unit tests for Online Hybrid RAG (BM25 + RRF + Cloudflare Cross-Encoder Reranker)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from unittest.mock import MagicMock, patch

import httpx

from acdp.api.services import rag_service


@dataclass
class _FakePoint:
    payload: dict[str, Any]
    score: float


def test_bm25_rrf_promotes_exact_lexical_match_and_preserves_cosine_score() -> None:
    pts = [
        _FakePoint(
            payload={
                "page_content": "Cuộc thi trí tuệ nhân tạo chung dành cho sinh viên công nghệ.",
                "metadata": {"competition_name": "General AI Contest", "domain": "ai.example.com"},
            },
            score=0.88,
        ),
        _FakePoint(
            payload={
                "page_content": "Thể lệ Code Tour 2026 quy định thí sinh thi cá nhân trực tuyến miễn phí.",
                "metadata": {"competition_name": "Code Tour 2026", "domain": "codetour.org"},
            },
            score=0.72,
        ),
        _FakePoint(
            payload={
                "page_content": "Hướng dẫn nộp bài cuộc thi thiết kế giao diện web cho sinh viên.",
                "metadata": {"competition_name": "Design Contest", "domain": "design.example.com"},
            },
            score=0.75,
        ),
    ]
    fused = rag_service._fuse_dense_and_bm25_rrf(
        pts, "Thể lệ Code Tour 2026 thi cá nhân", rrf_k=60
    )
    assert fused[0].payload["metadata"]["competition_name"] == "Code Tour 2026"
    # Original dense cosine score must remain untouched for ABSTENTION_MIN_SCORE
    assert fused[0].score == 0.72


def test_cross_encoder_reranker_supports_both_response_schemas() -> None:
    def _handler_result_response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "success": True,
                "result": {
                    "response": [
                        {"id": 2, "score": 0.94},
                        {"id": 0, "score": 0.41},
                        {"id": 1, "score": 0.12},
                    ]
                },
            },
        )

    client1 = httpx.Client(transport=httpx.MockTransport(_handler_result_response))
    reranker1 = rag_service.CloudflareCrossEncoderReranker(
        account_id="acc123", api_token="tok123", http_client=client1
    )
    ranked1 = reranker1.rerank("query", ["doc0", "doc1", "doc2"], top_k=2)
    assert ranked1 == [(2, 0.94), (0, 0.41)]

    def _handler_result_list(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "success": True,
                "result": [
                    {"index": 1, "score": 0.89},
                    {"index": 0, "score": 0.22},
                ],
            },
        )

    client2 = httpx.Client(transport=httpx.MockTransport(_handler_result_list))
    reranker2 = rag_service.CloudflareCrossEncoderReranker(
        account_id="acc123", api_token="tok123", http_client=client2
    )
    ranked2 = reranker2.rerank("query", ["doc0", "doc1"], top_k=2)
    assert ranked2 == [(1, 0.89), (0, 0.22)]


def test_cross_encoder_graceful_fallback_on_429_and_timeout() -> None:
    pts = [
        _FakePoint(payload={"page_content": "First RRF doc", "metadata": {}}, score=0.80),
        _FakePoint(payload={"page_content": "Second RRF doc", "metadata": {}}, score=0.75),
    ]

    mock_reranker_429 = rag_service.CloudflareCrossEncoderReranker(
        account_id="acc123",
        api_token="tok123",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda _r: httpx.Response(429, json={"error": "rate limit"}))
        ),
    )
    with (
        patch.object(rag_service, "_get_reranker", return_value=mock_reranker_429),
        patch.object(rag_service.settings, "cloudflare_api_token", "tok123"),
        patch.object(rag_service.settings, "cloudflare_account_id", "acc123"),
        patch.object(rag_service.settings, "rag_cross_encoder_enabled", True),
    ):
        out_429 = rag_service._rerank_points_with_cross_encoder("test", pts, top_k=2)
    assert [p.payload["page_content"] for p in out_429] == ["First RRF doc", "Second RRF doc"]

    mock_reranker_timeout = MagicMock()
    mock_reranker_timeout.rerank.return_value = None
    with (
        patch.object(rag_service, "_get_reranker", return_value=mock_reranker_timeout),
        patch.object(rag_service.settings, "cloudflare_api_token", "tok123"),
        patch.object(rag_service.settings, "cloudflare_account_id", "acc123"),
        patch.object(rag_service.settings, "rag_cross_encoder_enabled", True),
    ):
        out_timeout = rag_service._rerank_points_with_cross_encoder("test", pts, top_k=2)
    assert [p.payload["page_content"] for p in out_timeout] == ["First RRF doc", "Second RRF doc"]
