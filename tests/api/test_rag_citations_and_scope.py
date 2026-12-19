"""Unit tests for TASK-FIN-03: RAG domain_filter scoping, citation isolation, live status, and zero internal leaks."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from acdp.api.services import rag_service
from acdp.v2.gold_star_schema import resolve_effective_registration_status

_CATALOG_FIXTURE = [
    {
        "competition_key": "k-zalo",
        "competition_sk": 1,
        "name": "Zalo AI Challenge 2026",
        "tagline": "Agentic AI",
        "canonical_url": "https://challenge.zalo.ai",
        "registration_status": resolve_effective_registration_status("open", "2026-11-16", reference_date=date(2026, 12, 19)),
        "registration_deadline_raw": "2026-11-16",
        "mode_canonical": "Online",
        "is_free": True,
        "total_prize_vnd": 304800000,
        "total_prize_pool_raw": "USD 12,000",
        "has_scholarship": False,
        "team_size_min": 1,
        "team_size_max": 5,
        "team_profile": "Large Team (5+)",
        "team_description": "1-5 thành viên",
        "target_audience": "Sinh viên và kỹ sư AI",
        "domain_slugs": ["ai-data-science"],
        "domain_groups": ["AI & Data Science"],
        "organizers": ["Zalo AI"],
        "location": None,
        "submission_platform": "Zalo AI Portal",
        "summary": "Agentic AI Challenge",
        "prizes": [],
        "stages": [],
    },
    {
        "competition_key": "k-qvic",
        "competition_sk": 2,
        "name": "Qualcomm Vietnam Innovation Challenge 2027",
        "tagline": "Deep Tech Startup & AI",
        "canonical_url": "https://qvic.vn",
        "registration_status": "upcoming",
        "registration_deadline_raw": "12/2026",
        "mode_canonical": "Hybrid",
        "is_free": True,
        "total_prize_vnd": 2540000000,
        "total_prize_pool_raw": "USD 100,000",
        "has_scholarship": False,
        "team_size_min": 1,
        "team_size_max": 5,
        "team_profile": "Large Team (5+)",
        "team_description": "1-5 thành viên",
        "target_audience": "Sinh viên và startup công nghệ",
        "domain_slugs": ["ai-data-science"],
        "domain_groups": ["AI & Data Science"],
        "organizers": ["Qualcomm Technologies"],
        "location": "Việt Nam",
        "submission_platform": "Website",
        "summary": "QVIC 2027",
        "prizes": [],
        "stages": [],
    },
]


def test_retrieve_contexts_honors_domain_filter_strictly(monkeypatch: pytest.MonkeyPatch) -> None:
    """Selecting a competition scope in /copilot must return only that competition's Gold Fact."""
    monkeypatch.setattr(rag_service, "_load_gold_catalog", lambda: _CATALOG_FIXTURE)

    # Generic question without naming Zalo AI Challenge, but domain_filter is set
    chunks = rag_service.retrieve_contexts(
        "Hạn nộp bài, giải thưởng và hình thức thi như thế nào?",
        config=rag_service.RetrievalConfig(domain_filter="challenge.zalo.ai"),
    )
    assert len(chunks) == 1
    assert chunks[0].source_url == "https://challenge.zalo.ai"
    assert "Zalo AI Challenge 2026" in chunks[0].text
    assert "Trạng thái đăng ký: closed" in chunks[0].text
    assert "qvic.vn" not in chunks[0].text


def test_multi_contest_citations_are_strictly_isolated() -> None:
    """When answer cites only contest #2 from a multi-contest Gold chunk, citations must NOT include contest #1."""
    multi_chunk = rag_service.build_gold_catalog_table_chunk(_CATALOG_FIXTURE)
    answer_text = (
        "Cuộc thi **Qualcomm Vietnam Innovation Challenge 2027** có tổng giải thưởng "
        "2.540.000.000 VNĐ (Nguồn: https://qvic.vn)."
    )
    sanitized, citations, grounded = rag_service.enforce_and_verify_citations(answer_text, [multi_chunk])
    assert grounded is True
    assert "https://qvic.vn" in sanitized
    assert [c.url for c in citations] == ["https://qvic.vn"]
    assert citations[0].title == "Qualcomm Vietnam Innovation Challenge 2027"


def test_ecosystem_chunk_and_service_have_no_hardcodes_or_internal_directives() -> None:
    """Verify no ntu.edu.sg, hardcoded qvic.vn header, acdp.hcmute.edu.vn, or DIR/ADV tags remain."""
    src_text = Path("src/acdp/api/services/rag_service.py").read_text(encoding="utf-8")
    for forbidden in ("ntu.edu.sg", "acdp.hcmute.edu.vn", "DIR-004", "DIR-022", "ADV-03"):
        assert forbidden not in src_text, f"Forbidden token found in rag_service.py: {forbidden}"

    eco = rag_service._build_ecosystem_summary_chunk([_CATALOG_FIXTURE[0]])
    assert "qvic.vn" not in eco.text
    assert eco.source_url == "https://challenge.zalo.ai"

    ans, cits, _ = rag_service.answer_with_contexts("Cuộc thi nào không có trong kho?", [])
    assert cits == []
    assert "DIR-" not in ans and "ADV-" not in ans
