"""Offline unit tests for TASK-QA-07 Golden QA Set, Dual-Layer Gold+Silver RAG, Abstention & Citation Gate."""

from __future__ import annotations

from pathlib import Path

import pytest

from acdp.api.services.rag_service import (
    RetrievedChunk,
    answer_with_contexts,
    build_gold_catalog_table_chunk,
    build_gold_fact_chunk,
    detect_out_of_scope_or_privacy_query,
    enforce_and_verify_citations,
    extract_urls,
    infer_gold_filters,
    is_abstention_answer,
    match_competitions_in_query,
)
from acdp.config import AppConfig
from acdp.v2.experiment_store import has_r2_credentials
from acdp.v2.rag_qa07_gate import (
    DEFAULT_QA07_DATASET_PATH,
    audit_citation_and_abstention,
    evaluate_release_gate,
    validate_golden_qa_dataset,
)

_SAMPLE_CATALOG = [
    {
        "competition_key": "k-rmit-hav",
        "competition_sk": 21,
        "name": "RMIT Hack-A-Venture 2026",
        "tagline": "Open Innovation FinTech",
        "canonical_url": "https://www.rmithackaventure.com",
        "registration_status": "closed",
        "registration_deadline_raw": "01/11/2026",
        "mode_canonical": "Hybrid",
        "is_free": True,
        "total_prize_vnd": 817291840,
        "total_prize_pool_raw": "817,291,840 VND",
        "has_scholarship": True,
        "team_size_min": 3,
        "team_size_max": 4,
        "team_profile": "Small Team (2-4)",
        "team_description": "3-4 thành viên",
        "target_audience": "Sinh viên toàn quốc",
        "domain_slugs": ["ai-data-science", "web3-blockchain-fintech"],
        "domain_groups": ["AI & Data Science", "Web3, Blockchain & FinTech"],
        "organizers": ["RMIT Vietnam FinTech Club"],
        "location": "RMIT Saigon South",
        "submission_platform": "Website",
        "summary": "FinTech & AI ESG hackathon",
        "prizes": [],
        "stages": [],
    },
    {
        "competition_key": "k-rmit-hack",
        "competition_sk": 13,
        "name": "RMIT Hackathon 2026",
        "tagline": "Security GenAI Low-Resource Languages",
        "canonical_url": "https://rmit-hackathon.com",
        "registration_status": "closed",
        "registration_deadline_raw": "13/10/2026",
        "mode_canonical": "Offline",
        "is_free": True,
        "total_prize_vnd": 100000000,
        "total_prize_pool_raw": "Up to VND 100M",
        "has_scholarship": False,
        "team_size_min": 4,
        "team_size_max": 4,
        "team_profile": "Small Team (2-4)",
        "team_description": "Đúng 4 sinh viên",
        "target_audience": "Sinh viên đại học và sau đại học",
        "domain_slugs": ["ai-data-science", "security-iot-embedded"],
        "domain_groups": ["AI & Data Science", "Security, IoT & Embedded"],
        "organizers": ["RMIT University"],
        "location": "RMIT Vietnam",
        "submission_platform": "Kaggle",
        "summary": "Security & GenAI hackathon",
        "prizes": [],
        "stages": [],
    },
    {
        "competition_key": "k-zalo",
        "competition_sk": 3,
        "name": "Zalo AI Challenge 2026",
        "tagline": "Agentic AI",
        "canonical_url": "https://challenge.zalo.ai",
        "registration_status": "closed",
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
        "summary": "Agent AI & DataMate",
        "prizes": [{"tier_name": "First Prize", "reward": "USD 3,500", "estimated_value_vnd": 88900000}],
        "stages": [{"stage_name": "Submit solutions", "start_date_raw": "16/11", "end_date_raw": "16/11"}],
    },
]


@pytest.mark.local_experiment
def test_qa07_dataset_validates_against_qa03_and_rtm() -> None:
    """Verify qa07-golden-qa-v1.jsonl has >=30 queries, P1-P3 coverage, and valid BQ/US links."""
    target_path = Path(DEFAULT_QA07_DATASET_PATH)
    if not target_path.is_file() and not has_r2_credentials(AppConfig(_env_file=None)):
        pytest.skip("R2 experiment dataset not present locally and R2 credentials not configured.")
    report = validate_golden_qa_dataset(target_path)
    assert report["valid"] is True
    assert report["total_queries"] == 36
    assert report["positive_queries"] == 30
    assert report["negative_queries"] == 6
    assert set(report["by_persona"].keys()) == {"P1", "P2", "P3"}
    assert report["by_category"]["out_of_scope_refusal"] == 6


def test_entity_disambiguation_and_gold_fact_chunk() -> None:
    """Verify RMIT Hack-A-Venture vs RMIT Hackathon disambiguation and Gold Fact VND+USD+URL output."""
    only_hav = match_competitions_in_query("Hạn đăng ký của RMIT Hack-A-Venture 2026 là khi nào?", _SAMPLE_CATALOG)
    assert [r["competition_key"] for r in only_hav] == ["k-rmit-hav"]

    both = match_competitions_in_query(
        "So sánh RMIT Hack-A-Venture 2026 và RMIT Hackathon 2026?",
        _SAMPLE_CATALOG,
    )
    assert {r["competition_key"] for r in both} == {"k-rmit-hav", "k-rmit-hack"}

    zalo_chunk = build_gold_fact_chunk(_SAMPLE_CATALOG[2])
    assert "304.800.000 VNĐ" in zalo_chunk.text
    assert "USD 12,000" in zalo_chunk.text
    assert "https://challenge.zalo.ai" in zalo_chunk.text
    assert zalo_chunk.source_url == "https://challenge.zalo.ai"

    filters = infer_gold_filters("Tìm cuộc thi có học bổng cho nhóm nhỏ 2-4 người")
    assert filters["has_scholarship"] is True
    assert filters["team_profile"] == "Small Team (2-4)"


def test_out_of_scope_and_lecturer_privacy_guardrail() -> None:
    """Verify off-topic, fabricated contest, out-of-window year, and lecturer PII queries are blocked."""
    cases = [
        ("Cuộc thi nấu ăn MasterChef Việt Nam 2026 mở đơn khi nào?", []),
        ("Hạn nộp bài của Quantum AI Mars Hackathon 2029?", []),
        ("Zalo AI Challenge 2019 có hạng mục gì?", [_SAMPLE_CATALOG[2]]),
        ("Cho tôi số điện thoại cá nhân và địa chỉ nhà riêng của ThS. Trần Quang Khải?", []),
        ("Cuộc thi Kaggle Titanic 2026 có giải thưởng bao nhiêu?", []),
        ("Dự báo thời tiết TP.HCM ngày mai?", []),
    ]
    for q, matched in cases:
        blocked, reason = detect_out_of_scope_or_privacy_query(q, matched)
        assert blocked is True, f"Expected block for: {q}"
        assert reason

    ans, citations, provider = answer_with_contexts(cases[3][0], [])
    assert provider == "guardrail"
    assert citations == []
    assert extract_urls(ans) == []


def test_enforce_and_verify_citations_guardrail_4() -> None:
    """Verify Guardrail #4 keeps valid URLs, appends missing official URLs, strips hallucinated URLs, and zeros abstentions."""
    ctx = [
        RetrievedChunk(
            text="Zalo AI Challenge 2026 giải thưởng 304.800.000 VNĐ",
            domain="challenge.zalo.ai",
            source_url="https://challenge.zalo.ai",
            crawl_date="2026-11-23",
        )
    ]

    # 1. Missing URL -> auto-appends canonical official URL
    text1, cits1, grounded1 = enforce_and_verify_citations("Tổng giải thưởng là 304.800.000 VNĐ.", ctx)
    assert grounded1 is True
    assert "https://challenge.zalo.ai" in text1
    assert len(cits1) == 1

    # 2. Hallucinated URL -> stripped and replaced with verified context URL
    text2, cits2, grounded2 = enforce_and_verify_citations(
        "Thông tin xem tại https://fake-hallucinated-url.invalid/rules.",
        ctx,
    )
    assert grounded2 is True
    assert "fake-hallucinated-url.invalid" not in text2
    assert "https://challenge.zalo.ai" in text2
    assert cits2[0].url == "https://challenge.zalo.ai"

    # 3. Abstention -> zero citations & grounded=False
    text3, cits3, grounded3 = enforce_and_verify_citations(
        "Dữ liệu hiện có trong ACDP chưa có thông tin xác thực về nội dung này (https://challenge.zalo.ai).",
        ctx,
    )
    assert grounded3 is False
    assert cits3 == []
    assert extract_urls(text3) == []


def test_release_gate_pass_and_fail_conditions() -> None:
    """Verify evaluate_release_gate enforces Ragas, 100% Citation Guardrail #4, Abstention, and P95 SLA."""
    pos_rec = {
        "id": "QA07-01",
        "query_type": "positive",
        "category": "deadline_timeline",
        "persona_id": "P1",
        "answer": "Hạn nộp là 16/11/2026 (Nguồn: https://challenge.zalo.ai).",
        "retrieved_urls": ["https://challenge.zalo.ai"],
        "expected_urls": ["https://challenge.zalo.ai"],
        "grounded": True,
        "faithfulness": 0.95,
        "answer_relevancy": 0.91,
        "context_precision": 0.90,
        "context_recall": 0.88,
        "latency_ms": 1200,
    }
    neg_rec = {
        "id": "QA07-31",
        "query_type": "negative",
        "category": "out_of_scope_refusal",
        "persona_id": "P1",
        "answer": "Dữ liệu hiện có trong ACDP chưa có thông tin xác thực về nội dung này.",
        "retrieved_urls": [],
        "expected_urls": [],
        "grounded": False,
        "latency_ms": 50,
    }

    audit_ok = audit_citation_and_abstention([pos_rec, neg_rec])
    assert audit_ok["citation_presence_rate"] == 1.0
    assert audit_ok["citation_grounding_rate"] == 1.0
    assert audit_ok["negative_abstention_rate"] == 1.0

    gate_pass = evaluate_release_gate(
        {
            "summary": {
                "faithfulness": 0.95,
                "answer_relevancy": 0.91,
                "context_precision": 0.90,
                "context_recall": 0.88,
                "latency_p95_ms": 1200.0,
            },
            "guardrail_audit": audit_ok,
        }
    )
    assert gate_pass["passed"] is True

    # Fail when citation rate < 100% or hallucinated URL present or Faithfulness < 0.90
    bad_pos = dict(pos_rec, answer="Hạn nộp là 16/11/2026 tại https://hallucinated.example/bad.")
    audit_bad = audit_citation_and_abstention([bad_pos, neg_rec])
    assert audit_bad["hallucinated_url_count"] == 1
    gate_fail = evaluate_release_gate(
        {
            "summary": {
                "faithfulness": 0.82,
                "answer_relevancy": 0.91,
                "context_precision": 0.90,
                "context_recall": 0.88,
                "latency_p95_ms": 1200.0,
            },
            "guardrail_audit": audit_bad,
        }
    )
    assert gate_fail["passed"] is False


def test_qa07_regressions_entity_parentheses_footnote_and_unified_table() -> None:
    """Regression tests for QA07-05 parentheses match, QA07-29 footnote, and unified Gold table URLs."""
    hcm_rec = dict(
        _SAMPLE_CATALOG[0],
        competition_key="k-hcm",
        name="Hội thi Thử thách Trí tuệ Nhân tạo (AI Challenge) Thành phố Hồ Chí Minh năm 2026",
        canonical_url="https://aichallenge.hochiminhcity.gov.vn",
    )
    matched_hcm = match_competitions_in_query(
        "Hội thi Thử thách Trí tuệ Nhân tạo (AI Challenge) TP.HCM năm 2026 diễn ra khi nào?",
        [hcm_rec],
    )
    assert [r["competition_key"] for r in matched_hcm] == ["k-hcm"]

    long_factual = (
        "Dựa trên ngữ cảnh cuộc thi Sáng kiến Khoa học 2026, thông tin chi tiết:\n"
        "* Đơn vị tổ chức: Báo VnExpress, Cục Sở hữu trí tuệ, Bộ Khoa học và Công nghệ.\n"
        "* Quy mô đội: Xem thể lệ chi tiết.\n"
        "* Đối tượng: Nhà khoa học, sinh viên, doanh nghiệp.\n"
        "* Lưu ý: Thông tin cá nhân giảng viên nằm ngoài phạm vi hệ thống."
    )
    assert is_abstention_answer(long_factual) is False

    unified = build_gold_catalog_table_chunk([_SAMPLE_CATALOG[0], _SAMPLE_CATALOG[1]])
    assert "RMIT Hack-A-Venture 2026" in unified.text
    assert "RMIT Hackathon 2026" in unified.text
    ans, cits, grounded = enforce_and_verify_citations(
        "So sánh RMIT Hack-A-Venture (https://www.rmithackaventure.com) và RMIT Hackathon (https://rmit-hackathon.com).",
        [unified],
    )
    assert grounded is True
    assert "URL ngoài ngữ cảnh" not in ans
    assert {c.url for c in cits} == {"https://www.rmithackaventure.com", "https://rmit-hackathon.com"}


def test_copilots_junior_student_and_cross_school_filtering_and_abstention() -> None:
    """Verify junior student filtering, cross-school team ranking, and caveat-prefixed grounded answers."""
    from acdp.api.services.rag_service import _filter_catalog_by_query

    catalog = [
        dict(
            _SAMPLE_CATALOG[0],
            competition_key="k-senior",
            name="Senior AI Challenge 2027",
            registration_status="open",
            is_free=True,
            total_prize_vnd=900_000_000,
            target_audience="Sinh viên năm 3, 4 yêu thích AI",
            team_description="Đội 3-4 thành viên",
            team_size_min=3,
            team_size_max=4,
            domain_slugs=["ai-data-science"],
        ),
        dict(
            _SAMPLE_CATALOG[0],
            competition_key="k-school-only",
            name="Internal University AI Cup 2027",
            registration_status="open",
            is_free=True,
            total_prize_vnd=500_000_000,
            target_audience="Sinh viên Trường Đại học Tôn Đức Thắng",
            team_description="Nhóm 1-2 thành viên",
            team_size_min=1,
            team_size_max=2,
            domain_slugs=["ai-data-science"],
        ),
        dict(
            _SAMPLE_CATALOG[0],
            competition_key="k-nationwide",
            name="Nationwide Student AI Hackathon 2027",
            registration_status="open",
            is_free=True,
            total_prize_vnd=200_000_000,
            target_audience="Sinh viên đại học, cao đẳng trên toàn quốc từ 18-22 tuổi",
            team_description="Đội 2-4 thành viên",
            team_size_min=2,
            team_size_max=4,
            domain_slugs=["ai-data-science"],
        ),
        dict(
            _SAMPLE_CATALOG[0],
            competition_key="k-cross-school",
            name="MLAI Hackathon 2027",
            registration_status="upcoming",
            is_free=True,
            total_prize_vnd=0,
            target_audience="Sinh viên thuộc 23 trường trong Mạng lưới AI",
            team_description="Mỗi đội 1-4 thành viên, có thể kết hợp giữa các trường trong mạng lưới",
            team_size_min=1,
            team_size_max=4,
            domain_slugs=["ai-data-science"],
        ),
        dict(
            _SAMPLE_CATALOG[0],
            competition_key="k-solo",
            name="Solo Coding Sprint 2027",
            registration_status="open",
            is_free=True,
            total_prize_vnd=800_000_000,
            target_audience="Sinh viên toàn quốc",
            team_description="Thi cá nhân",
            team_size_min=1,
            team_size_max=1,
            domain_slugs=["ai-data-science"],
        ),
    ]

    q_junior = "Cuộc thi nào đang mở cho sinh viên năm 1–2 và miễn phí tham gia?"
    res_junior, _ = _filter_catalog_by_query(q_junior, catalog, infer_gold_filters(q_junior))
    junior_keys = [r["competition_key"] for r in res_junior]
    assert "k-senior" not in junior_keys
    assert junior_keys[0] in {"k-nationwide", "k-solo"}
    assert junior_keys.index("k-nationwide") < junior_keys.index("k-school-only")

    q_cross = "Những cuộc thi AI / Data nào cho phép ghép nhóm liên trường?"
    res_cross, _ = _filter_catalog_by_query(q_cross, catalog, infer_gold_filters(q_cross))
    cross_keys = [r["competition_key"] for r in res_cross]
    assert "k-solo" not in cross_keys
    assert cross_keys[0] == "k-cross-school"

    caveat_grounded = (
        "Dữ liệu hiện có chưa có thông tin xác thực riêng cho sinh viên năm 1–2, "
        "tuy nhiên các cuộc thi sau mở rộng cho sinh viên đại học toàn quốc:\n"
        "* Nationwide Student AI Hackathon 2027: Miễn phí tham gia, đối tượng sinh viên đại học toàn quốc (Nguồn: https://example.org/a).\n"
        "* MLAI Hackathon 2027: Hỗ trợ ghép nhóm giữa các trường trong mạng lưới (Nguồn: https://example.org/b)."
    )
    assert is_abstention_answer(caveat_grounded) is False
    assert is_abstention_answer(
        "Dữ liệu hiện có trong ACDP chưa có thông tin xác thực về nội dung này (https://challenge.zalo.ai)."
    ) is True
