"""Unit tests for ACDP v2 3-Tier URL Discovery (TASK-ING-03).

Tests canonicalization, noise filtering, XML/RSS/Atom/GDELT/Hub parsers,
Tier 2 budget guardrails & error fallback, HTTP 304 conditional checks,
and direct Cloudflare R2 manifest upload.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import httpx
import pytest

from acdp.v2 import discovery as discover_mod


def test_canonicalize_url_and_noise_filter() -> None:
    raw = "HTTPS://Example.EDU.VN:443/cuoc-thi-ai/?utm_source=fb&fbclid=123&b=2&a=1#section"
    canon = discover_mod.canonicalize_url(raw)
    assert canon == "https://example.edu.vn/cuoc-thi-ai?a=1&b=2"

    assert discover_mod.is_noise_url("https://fit.hcmute.edu.vn/lich-thi-hk1-2026") is True
    assert discover_mod.is_noise_url("https://vnexpress.net/tag/hackathon-818560") is True
    assert discover_mod.is_noise_url("https://www.uit.edu.vn/bai-viet/sinh-vien-uit-dat-giai-nhat-cuoc-thi-ai") is True
    assert discover_mod.is_noise_url("https://example.com/banner.png") is True
    assert discover_mod.is_noise_url("https://example.com/hackathon-2026", "AI Hackathon 2026") is False

    # Word-boundary guard: 'tai-cuoc-thi' must NOT trigger 'ai' tech match
    assert discover_mod._is_competition_relevant("https://ybox.vn/cuoc-thi/am-thuc-tai-cuoc-thi-2026", "Cuộc thi ẩm thực") is False
    assert discover_mod._is_competition_relevant("https://ybox.vn/cuoc-thi/ai-hackathon-2026", "AI Hackathon 2026") is True


def test_parse_sitemap_xml_urlset_and_index() -> None:
    index_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <sitemap><loc>https://ybox.vn/sitemap-contests.xml</loc></sitemap>
    </sitemapindex>"""
    children, items = discover_mod.parse_sitemap_xml(index_xml, "https://ybox.vn/sitemap.xml")
    assert children == ["https://ybox.vn/sitemap-contests.xml"]
    assert items == []

    recent_lastmod = (datetime.now(UTC) - timedelta(days=5)).strftime("%Y-%m-%dT10:00:00Z")
    urlset_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url>
        <loc>https://ybox.vn/cuoc-thi/ai-hackathon-2026?utm_source=test</loc>
        <lastmod>{recent_lastmod}</lastmod>
      </url>
      <url>
        <loc>https://ybox.vn/tin-tuc/thoi-tiet-hom-nay</loc>
        <lastmod>{recent_lastmod}</lastmod>
      </url>
    </urlset>"""
    children2, items2 = discover_mod.parse_sitemap_xml(urlset_xml, "https://ybox.vn/sitemap-contests.xml", lookback_days=30)
    assert children2 == []
    assert len(items2) == 1
    assert items2[0].canonical_url == "https://ybox.vn/cuoc-thi/ai-hackathon-2026"


def test_parse_rss_and_gdelt() -> None:
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Devpost</title>
        <item>
          <title>Vietnam AI Hackathon 2026</title>
          <link>https://devpost.com/vietnam-ai-2026?ref=rss</link>
          <description>Build AI agents for students</description>
        </item>
      </channel>
    </rss>"""
    rss_items = discover_mod.parse_rss_or_atom(rss_xml, "devpost_rss")
    assert len(rss_items) == 1
    assert rss_items[0].canonical_url == "https://devpost.com/vietnam-ai-2026"

    gdelt_payload = {
        "articles": [
            {"url": "https://tuoitre.vn/ai-challenge-2026-sinh-vien.htm", "title": "AI Challenge 2026", "seendate": "20261122T080000Z"},
            {"url": "https://example.edu.vn/lich-thi-cuoi-ky", "title": "Lịch thi cuối kỳ", "seendate": "20261122T080000Z"},
        ]
    }
    gdelt_items = discover_mod.parse_gdelt_response(gdelt_payload)
    assert len(gdelt_items) == 1
    assert gdelt_items[0].sources == ["gdelt_doc_v2"]


@pytest.mark.heavy_extras
def test_parse_hub_html() -> None:
    hub = discover_mod.HubSourceConfig(name="ybox", url="https://ybox.vn/cuoc-thi", link_contains=("/cuoc-thi/",))
    html = """<html><body>
      <a href="/cuoc-thi/vietnam-datathon-2026">Vietnam Datathon 2026 cho sinh viên CNTT</a>
      <a href="/login">Đăng nhập</a>
    </body></html>"""
    hub_items = discover_mod.parse_hub_html(html, hub)
    assert len(hub_items) == 1
    assert hub_items[0].canonical_url == "https://ybox.vn/cuoc-thi/vietnam-datathon-2026"


def test_tier2_budget_cap_and_serper_fallback() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "api.tavily.com":
            return httpx.Response(429, json={"error": "rate limit"})
        if request.url.host == "google.serper.dev":
            return httpx.Response(
                200,
                json={
                    "organic": [
                        {
                            "title": "HCMUTE AI Hackathon 2026",
                            "link": "https://fit.hcmute.edu.vn/hackathon-2026?utm_medium=search",
                            "snippet": "Cuộc thi lập trình AI cho sinh viên",
                        }
                    ]
                },
            )
        return httpx.Response(404)

    async def _run() -> tuple[list, object, list[str]]:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await discover_mod.run_tier2_discovery(
                client=client,
                provider_mode="auto",
                max_queries=3,
                tavily_key="tvly-test",
                exa_key="",
                serper_key="serper-test",
            )

    items, budget, errors = asyncio.run(_run())

    assert len(items) == 3
    assert items[0].canonical_url == "https://fit.hcmute.edu.vn/hackathon-2026"
    assert budget.tavily_queries_used == 0
    assert budget.serper_queries_used == 3
    assert len(errors) == 3
    assert "429" in errors[0]


def test_deduplication_and_http_304_check() -> None:
    c1 = discover_mod.DiscoveredCandidate(
        canonical_url="https://codetour.org/",
        raw_url="https://codetour.org/?utm_source=ybox",
        domain="codetour.org",
        title="Code Tour 2026",
        discovery_tier="tier1_zero_quota",
        sources=["hub:ybox"],
    )
    c2 = discover_mod.DiscoveredCandidate(
        canonical_url="https://codetour.org",
        raw_url="https://codetour.org",
        domain="codetour.org",
        title="Code Tour 2026 - Cuộc thi lập trình",
        discovery_tier="tier2_search_api",
        sources=["tavily"],
    )
    deduped, noise_count = discover_mod.deduplicate_and_rank([c1, c2], min_score=0.2)
    assert noise_count == 0
    assert len(deduped) == 1
    assert deduped[0].sources == ["hub:ybox", "tavily"]

    def head_handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("if-none-match") == '"v1"':
            return httpx.Response(304, headers={"ETag": '"v1"'})
        return httpx.Response(200, headers={"ETag": '"v2"'})

    cache = {"https://codetour.org/": {"etag": '"v1"', "last_modified": ""}}

    async def _run_head() -> tuple[list, list[str]]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(head_handler)) as client:
            return await discover_mod.apply_conditional_http_checks(client, deduped, cache)

    checked, errors = asyncio.run(_run_head())

    assert errors == []
    assert checked[0].http_status == 304
    assert checked[0].needs_crawl is False


def test_upload_manifest_to_r2(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_s3 = MagicMock()
    monkeypatch.setattr(discover_mod.settings, "bucket_name", "acdp-test-bucket")
    monkeypatch.setattr(type(discover_mod.settings), "create_r2_client", lambda self: fake_s3)

    manifest = discover_mod.DiscoveryManifest(
        budget=discover_mod.QueryBudgetReport(max_queries_per_run=12),
        total_raw=1,
        total_deduplicated=1,
        candidates=[
            discover_mod.DiscoveredCandidate(
                canonical_url="https://codetour.org",
                raw_url="https://codetour.org",
                domain="codetour.org",
                discovery_tier="tier1_zero_quota",
                sources=["gdelt_doc_v2"],
                relevance_score=0.75,
            )
        ],
    )
    latest_key, snapshot_key = discover_mod.upload_manifest_to_r2(manifest, http_cache={"https://codetour.org": {"etag": "1"}})
    assert latest_key == "bronze/_discovery/latest_manifest.json"
    assert snapshot_key.startswith("bronze/_discovery/year=")
    assert fake_s3.put_object.call_count == 3
    first_call_body = json.loads(fake_s3.put_object.call_args_list[0].kwargs["Body"].decode("utf-8"))
    assert first_call_body["total_deduplicated"] == 1


def test_tier1_source_registry_matches_thesis_counts() -> None:
    """Verify Discovery Tier 1 registry holds 18 verified seeds, 5 hubs, and active RSS feeds."""
    from acdp.v2.discovery_sources import CURATED_SEED_URLS, DEFAULT_RSS_FEEDS, DEFAULT_VIETNAM_HUBS

    assert len(CURATED_SEED_URLS) == 18
    assert len(set(CURATED_SEED_URLS)) == 18
    assert len(DEFAULT_VIETNAM_HUBS) == 5
    hub_names = {h.name for h in DEFAULT_VIETNAM_HUBS}
    assert hub_names == {"ybox", "khoahoctre", "vnoi", "topdev", "luma"}
    assert len(DEFAULT_RSS_FEEDS) >= 2


def test_parse_hub_html_stdlib_fallback_without_bs4(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure parse_hub_html works cleanly in lean --no-dev workflows when bs4 is unavailable."""
    import sys

    monkeypatch.setitem(sys.modules, "bs4", None)
    hub = discover_mod.HubSourceConfig(name="ybox", url="https://ybox.vn/cuoc-thi", link_contains=("/cuoc-thi/",))
    html = """<html><body>
      <a href="/cuoc-thi/vietnam-datathon-2026"><span>Vietnam Datathon 2026</span> cho sinh viên CNTT</a>
      <a href="/login">Đăng nhập</a>
      <a href="#top">Lên đầu trang</a>
    </body></html>"""
    items = discover_mod.parse_hub_html(html, hub)
    assert len(items) == 1
    assert items[0].canonical_url == "https://ybox.vn/cuoc-thi/vietnam-datathon-2026"
    assert "Vietnam Datathon 2026" in items[0].title


def test_future_first_scoring_and_zero_edu_bias() -> None:
    """2027 standalone hackathon outranks 2026 .edu.vn post; .edu.vn gets zero artificial TLD boost."""
    future_score = discover_mod.compute_relevance_score(
        "https://mlai-hackathon.devpost.com/",
        title="MLAI Hackathon 2027",
        snippet="Open registration for students",
        reference_year=2027,
    )
    past_edu_score = discover_mod.compute_relevance_score(
        "https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-tri-tue-nhan-tao-2026",
        title="Cuộc thi Trí tuệ nhân tạo 2026",
        snippet="Tin tức CNTT 2026",
        reference_year=2027,
    )
    edu_neutral = discover_mod.compute_relevance_score(
        "https://example.edu.vn/cuoc-thi-ai-2027",
        title="Cuộc thi AI 2027",
        reference_year=2027,
    )
    org_neutral = discover_mod.compute_relevance_score(
        "https://example.org/cuoc-thi-ai-2027",
        title="Cuộc thi AI 2027",
        reference_year=2027,
    )
    assert future_score > past_edu_score
    assert edu_neutral == org_neutral


def test_deduplicate_and_rank_enforces_root_domain_diversity_cap() -> None:
    """Single university root domain (cntt.ntt.edu.vn + ntt.edu.vn) is capped to max_per_root_domain=2."""
    raw = [
        discover_mod.DiscoveredCandidate(
            canonical_url=f"https://cntt.ntt.edu.vn/tin-tuc/hackathon-ai-2027-{i}",
            raw_url=f"https://cntt.ntt.edu.vn/tin-tuc/hackathon-ai-2027-{i}",
            domain="cntt.ntt.edu.vn",
            title=f"AI Hackathon 2027 #{i}",
            discovery_tier="tier2_search_api",
            sources=["tavily"],
        )
        for i in range(4)
    ] + [
        discover_mod.DiscoveredCandidate(
            canonical_url="https://ntt.edu.vn/ai-hackathon-2027",
            raw_url="https://ntt.edu.vn/ai-hackathon-2027",
            domain="ntt.edu.vn",
            title="AI Hackathon 2027 Main",
            discovery_tier="tier2_search_api",
            sources=["exa"],
        ),
        discover_mod.DiscoveredCandidate(
            canonical_url="https://mlai-hackathon.devpost.com/",
            raw_url="https://mlai-hackathon.devpost.com/",
            domain="mlai-hackathon.devpost.com",
            title="MLAI Hackathon 2027",
            discovery_tier="tier2_search_api",
            sources=["tavily"],
        ),
        discover_mod.DiscoveredCandidate(
            canonical_url="https://other-hack.devpost.com/",
            raw_url="https://other-hack.devpost.com/",
            domain="other-hack.devpost.com",
            title="Other Hackathon 2027",
            discovery_tier="tier2_search_api",
            sources=["tavily"],
        ),
    ]
    ranked, filtered = discover_mod.deduplicate_and_rank(raw, min_score=0.2, max_per_root_domain=2, reference_year=2027)
    ntt_kept = [c for c in ranked if discover_mod.extract_root_domain(c.canonical_url) == "ntt.edu.vn"]
    devpost_kept = [c for c in ranked if "devpost.com" in c.canonical_url]
    assert len(ntt_kept) == 2
    assert len(devpost_kept) == 2
    assert filtered == 3


def test_noise_filter_blocks_guides_categories_recaps_and_non_tech() -> None:
    """Noise gate blocks guides, category archives, recap/result posts, and non-tech contests."""
    assert discover_mod.is_noise_url("https://fit.neu.edu.vn/post/huong-dan-sinh-vien-tham-gia-olympic-tin-hoc") is True
    assert discover_mod.is_noise_url("https://khoahoctre.com.vn/category/hoi-thi-giai-thuong/makerthon") is True
    assert discover_mod.is_noise_url("https://ybox.vn/cuoc-thi/olympic-tieng-anh-toeic-2027") is True
    assert discover_mod.is_noise_url("https://ybox.vn/cuoc-thi/phim-ngan-sang-tao-bang-ai-2027") is True
    assert discover_mod.is_noise_url("https://cntt.ntt.edu.vn/tin-tuc/cuoc-thi-ai-but-pha-sang-tao") is True


def test_build_future_tier2_queries_targets_current_and_next_year_interleaved() -> None:
    """Future Tier 2 queries hold 20 interleaved items anchored to (y0 OR y0+1) with global & VN corporate coverage."""
    from acdp.v2.discovery_sources import build_future_tier2_queries

    qs = build_future_tier2_queries(reference_year=2027)
    assert len(qs) == 20
    assert all("(2027 OR 2028)" in q for _, q in qs)
    tags = [tag for tag, _ in qs]
    assert all(not t.startswith("A_edu_") for t in tags[:3])
    for expected in (
        "C_vn_tech_corporate",
        "G_kaggle_zindi_data",
        "C_vn_cyber_blockchain",
        "G_unstop_hackathons",
        "C_vn_ai_data_open",
        "G_ctftime_security",
        "G_mlh_devfolio_global",
        "G_asean_apac_student",
    ):
        assert expected in tags


def test_parse_devpost_ctftime_unstop_json_apis() -> None:
    """JSON API parsers keep online open/upcoming competitions and filter onsite/offline/restricted rows."""
    devpost_payload = {
        "hackathons": [
            {
                "title": "AI Builder Hackathon 2027",
                "url": "https://aibuilder2027.devpost.com/?utm_source=feed",
                "open_state": "open",
                "submission_period_dates": "Jan 10, 2027 - Feb 20, 2027",
                "themes": [{"name": "AI"}, {"name": "Beginner Friendly"}],
                "displayed_location": {"location": "Online"},
            },
            {
                "title": "Local In-Person Hack",
                "url": "https://localonly.devpost.com/",
                "open_state": "open",
                "displayed_location": {"location": "Austin, TX"},
            },
            {
                "title": "Closed Hack",
                "url": "https://closed.devpost.com/",
                "open_state": "ended",
                "displayed_location": {"location": "Online"},
            },
        ]
    }
    dp_items = discover_mod.parse_devpost_api_response(devpost_payload, source_name="api:devpost_prize")
    assert len(dp_items) == 1
    assert dp_items[0].canonical_url == "https://aibuilder2027.devpost.com/"
    assert "2027" in dp_items[0].snippet

    ctftime_payload = [
        {
            "title": "OpenSec CTF 2027",
            "url": "https://opensec.example.org/ctf",
            "ctftime_url": "https://ctftime.org/event/9999/",
            "onsite": False,
            "restrictions": "Open",
            "format": "Jeopardy",
            "start": "2027-02-01T00:00:00+00:00",
            "finish": "2027-02-02T00:00:00+00:00",
        },
        {
            "title": "Onsite CTF",
            "url": "https://onsite.example.org/",
            "onsite": True,
            "restrictions": "Open",
        },
        {
            "title": "Academic Closed CTF",
            "url": "https://closed.example.org/",
            "onsite": False,
            "restrictions": "High-school only",
        },
    ]
    ctf_items = discover_mod.parse_ctftime_api_response(ctftime_payload)
    assert len(ctf_items) == 1
    assert ctf_items[0].canonical_url == "https://opensec.example.org/ctf"
    assert "2027" in ctf_items[0].snippet

    unstop_payload = {
        "data": {
            "data": [
                {
                    "title": "Global AI Hackathon 2027",
                    "public_url": "hackathons/global-ai-hackathon-2027-12345",
                    "region": "online",
                    "end_date": "2027-03-01T00:00:00+05:30",
                    "organisation": {"name": "Global Tech Org"},
                },
                {
                    "title": "Campus Offline Hack 2027",
                    "public_url": "hackathons/campus-offline-999",
                    "region": "offline",
                    "end_date": "2027-03-01T00:00:00+05:30",
                },
            ]
        }
    }
    un_items = discover_mod.parse_unstop_api_response(unstop_payload)
    assert len(un_items) == 1
    assert un_items[0].canonical_url == "https://unstop.com/hackathons/global-ai-hackathon-2027-12345"
    assert "2027" in un_items[0].snippet


def test_deduplicate_and_rank_caps_hub_monopoly() -> None:
    """Hub bucket cap prevents *.devpost.com from crowding out other sources."""
    raw = [
        discover_mod.DiscoveredCandidate(
            canonical_url=f"https://hack{i}.devpost.com/",
            raw_url=f"https://hack{i}.devpost.com/",
            domain=f"hack{i}.devpost.com",
            title=f"AI Hackathon 2027 #{i}",
            discovery_tier="tier1_zero_quota",
            sources=["api:devpost_prize"],
        )
        for i in range(6)
    ] + [
        discover_mod.DiscoveredCandidate(
            canonical_url="https://unstop.com/hackathons/ai-open-2027-1",
            raw_url="https://unstop.com/hackathons/ai-open-2027-1",
            domain="unstop.com",
            title="AI Open Hackathon 2027",
            discovery_tier="tier1_zero_quota",
            sources=["api:unstop_online"],
        ),
        discover_mod.DiscoveredCandidate(
            canonical_url="https://ctf.example.org/",
            raw_url="https://ctf.example.org/",
            domain="ctf.example.org",
            title="OpenSec CTF 2027",
            discovery_tier="tier1_zero_quota",
            sources=["api:ctftime_open"],
        ),
    ]
    ranked, filtered = discover_mod.deduplicate_and_rank(
        raw,
        min_score=0.2,
        max_per_root_domain=2,
        max_per_hub_domain=3,
        reference_year=2027,
    )
    devpost_kept = [c for c in ranked if "devpost.com" in c.canonical_url]
    other_kept = [c for c in ranked if "devpost.com" not in c.canonical_url]
    assert len(devpost_kept) == 3
    assert len(other_kept) == 2
    assert filtered == 3
