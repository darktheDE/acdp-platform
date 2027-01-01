"""Tests for /api/v1/health, /api/v1/analytics/*, and /api/v1/competitions*."""

from __future__ import annotations

import time
from unittest.mock import patch

import pytest
from httpx import AsyncClient


@pytest.mark.anyio
async def test_health_endpoint_reports_db_and_gold_count(api_client: AsyncClient) -> None:
    with patch("acdp.api.routers.health.check_qdrant_health", return_value="up"):
        resp = await api_client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["postgres"] == "up"
    assert body["duckdb"] == "up"
    assert body["qdrant"] == "up"
    assert body["gold_competitions_count"] >= 18


@pytest.mark.anyio
async def test_analytics_overview_and_seasonality_match_gold_star_schema(api_client: AsyncClient) -> None:
    t0 = time.perf_counter()
    resp = await api_client.get("/api/v1/analytics/overview")
    elapsed_ms = (time.perf_counter() - t0) * 1000

    assert resp.status_code == 200
    assert elapsed_ms < 5000, f"Unexpectedly slow analytics query: {elapsed_ms:.1f} ms"
    data = resp.json()
    assert data["kpi"]["total_competitions"] >= 18
    assert data["kpi"]["unique_domains"] == 5
    assert len(data["domains"]) == 5
    assert sum(d["allocated_prize_vnd"] for d in data["domains"]) == data["kpi"]["total_prize_pool_vnd"]
    assert len(data["seasonality"]) > 0
    assert len(data["mode_team_matrix"]) > 0
    assert len(data["top_organizers"]) > 0

    seas_resp = await api_client.get("/api/v1/analytics/seasonality")
    assert seas_resp.status_code == 200
    assert len(seas_resp.json()) == len(data["seasonality"])


@pytest.mark.anyio
async def test_competitions_explorer_filters_detail_and_sql_injection_safety(api_client: AsyncClient) -> None:
    resp = await api_client.get("/api/v1/competitions", params={"page": 1, "page_size": 50})
    assert resp.status_code == 200
    payload = resp.json()
    total_comps = payload["total"]
    assert total_comps >= 18
    assert len(payload["items"]) == total_comps

    # Domain filter
    ai_resp = await api_client.get("/api/v1/competitions", params={"domain": "ai-data-science"})
    assert ai_resp.status_code == 200
    assert 0 < ai_resp.json()["total"] <= total_comps

    # SQL injection attempt (EC-A5) must be safely parameterized, returning 0 matches, not 500
    sqli_resp = await api_client.get("/api/v1/competitions", params={"q": "' OR 1=1; DROP TABLE dim_competition;--"})
    assert sqli_resp.status_code == 200
    assert sqli_resp.json()["total"] == 0

    # Competition detail endpoint
    first_key = payload["items"][0]["competition_key"]
    detail_resp = await api_client.get(f"/api/v1/competitions/{first_key}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["competition_key"] == first_key
    assert isinstance(detail["prizes"], list)
    assert isinstance(detail["timeline_stages"], list)

    # Non-existent key returns 404
    missing_resp = await api_client.get("/api/v1/competitions/" + ("0" * 64))
    assert missing_resp.status_code == 404


@pytest.mark.anyio
async def test_gold_mart_ttl_cache_reduces_repeated_queries_over_95_pct(api_client: AsyncClient) -> None:
    from acdp.api.services.gold_queries import get_gold_mart_cache_stats, invalidate_gold_mart_cache

    invalidate_gold_mart_cache()
    for _ in range(25):
        resp = await api_client.get("/api/v1/analytics/overview")
        assert resp.status_code == 200

    stats = get_gold_mart_cache_stats()
    assert stats["enabled"] is True
    assert 300 <= stats["ttl_seconds"] <= 900
    assert len(stats["covered_marts"]) == 6
    assert stats["misses"] == 1
    assert stats["hits"] == 24
    assert stats["hit_rate_pct"] >= 95.0

    # Explorer & seasonality routes also benefit from TTL cache on mart_competition_explorer & mart_seasonality_academic
    for _ in range(5):
        seas = await api_client.get("/api/v1/analytics/seasonality")
        assert seas.status_code == 200
        comps = await api_client.get("/api/v1/competitions", params={"page": 1, "page_size": 20})
        assert comps.status_code == 200

    updated_stats = get_gold_mart_cache_stats()
    assert updated_stats["misses"] == 3
    assert updated_stats["hits"] == 32
    assert updated_stats["hit_rate_pct"] > 90.0

    invalidate_gold_mart_cache()
    cleared_stats = get_gold_mart_cache_stats()
    assert cleared_stats["cached_entries"] == 0
    assert cleared_stats["hits"] == 0
    assert cleared_stats["misses"] == 0


def test_deadline_asc_sorts_by_iso_date_not_raw_string() -> None:
    """Ensure sort=deadline_asc orders '15/10/2026' before '02/11/2026' via dim_date.full_date."""
    from datetime import date

    import duckdb

    from acdp.api.services.gold_queries import fetch_competitions, invalidate_gold_mart_cache

    invalidate_gold_mart_cache()
    con = duckdb.connect(":memory:")
    try:
        con.execute(
            """
            CREATE TABLE dim_date (
                date_sk INTEGER PRIMARY KEY,
                full_date DATE
            );
            INSERT INTO dim_date VALUES
                (-1, NULL),
                (20261015, DATE '2026-10-15'),
                (20261102, DATE '2026-11-02');

            CREATE TABLE fact_competitions (
                competition_sk BIGINT PRIMARY KEY,
                reg_deadline_date_sk INTEGER
            );
            INSERT INTO fact_competitions VALUES
                (1, 20261102),
                (2, 20261015),
                (3, -1);

            CREATE TABLE mart_competition_explorer (
                competition_sk BIGINT,
                competition_key VARCHAR,
                name VARCHAR,
                tagline VARCHAR,
                canonical_url VARCHAR,
                mode_canonical VARCHAR,
                is_free BOOLEAN,
                total_prize_vnd BIGINT,
                has_scholarship BOOLEAN,
                registration_status VARCHAR,
                registration_deadline_raw VARCHAR,
                domain_groups VARCHAR[],
                domain_slugs VARCHAR[],
                team_size_min SMALLINT,
                team_size_max SMALLINT,
                team_profile VARCHAR,
                event_end_raw VARCHAR,
                summary VARCHAR
            );
            INSERT INTO mart_competition_explorer VALUES
                (1, 'k-nov', 'Contest Nov', NULL, 'https://nov.example.com', 'Online', TRUE, 100, FALSE, 'open', '02/11/2026', ['AI'], ['ai-data-science'], 1, 4, 'Small Team (2-4)', NULL, 'nov'),
                (2, 'k-oct', 'Contest Oct', NULL, 'https://oct.example.com', 'Online', TRUE, 100, FALSE, 'open', '15/10/2026', ['AI'], ['ai-data-science'], 1, 4, 'Small Team (2-4)', NULL, 'oct'),
                (3, 'k-tbd', 'Contest TBD', NULL, 'https://tbd.example.com', 'Online', TRUE, 100, FALSE, 'upcoming', 'TBD', ['AI'], ['ai-data-science'], 1, 4, 'Small Team (2-4)', NULL, 'tbd');
            """
        )
        items, total = fetch_competitions(con, sort="deadline_asc", page=1, page_size=10)
        assert total == 3
        assert [i.competition_key for i in items] == ["k-oct", "k-nov", "k-tbd"]
        assert date(2026, 10, 15) < date(2026, 11, 2)
    finally:
        con.close()
        invalidate_gold_mart_cache()
