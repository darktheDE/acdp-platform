"""Parameterized DuckDB Gold Star Schema queries with In-Memory TTL Cache (SPEC-0003, SPEC-0004, TASK-CLD-05)."""

from __future__ import annotations

import copy
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, TypeVar

import duckdb

from acdp.api.schemas.analytics import (
    AnalyticsDashboardDTO,
    DomainMetricDTO,
    KpiOverviewDTO,
    ModeTeamMetricDTO,
    OrganizerMetricDTO,
    SeasonalityMetricDTO,
)
from acdp.api.schemas.competitions import (
    CompetitionDetailDTO,
    CompetitionSummaryDTO,
    PrizeTierDTO,
    TimelineStageDTO,
)
from acdp.config import settings
from acdp.v2.gold_star_schema import resolve_effective_registration_status
from acdp.v2.schemas import normalize_canonical_url


def resolve_display_url(canonical_url: str, source_url: str | None) -> str:
    """Return source_url (preserving www./trailing slash) only when it maps to the exact same canonical resource."""
    clean_canon = str(canonical_url or "").strip()
    if not source_url or not isinstance(source_url, str):
        return clean_canon
    clean_src = source_url.strip()
    if not (clean_src.startswith("http://") or clean_src.startswith("https://")):
        return clean_canon
    if normalize_canonical_url(clean_src) == normalize_canonical_url(clean_canon):
        return clean_src
    return clean_canon


def _fetch_silver_source_urls_map(con: duckdb.DuckDBPyConnection) -> dict[str, str]:
    """Load competition_key -> source_url from optional silver_competitions_meta table/view."""
    try:
        exists_row = con.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_name = 'silver_competitions_meta'
            """
        ).fetchone()
        if not exists_row or int(exists_row[0]) == 0:
            return {}
        cols = {str(r[0]) for r in con.execute("DESCRIBE silver_competitions_meta").fetchall()}
        if "competition_key" not in cols or "source_url" not in cols:
            return {}
        rows = con.execute(
            "SELECT competition_key, source_url FROM silver_competitions_meta WHERE source_url IS NOT NULL"
        ).fetchall()
        return {str(r[0]): str(r[1]) for r in rows if r[0] and r[1]}
    except Exception:
        return {}

_T = TypeVar("_T")

_COVERED_GOLD_MARTS: tuple[str, ...] = (
    "mart_kpi_overview",
    "mart_domain_analytics",
    "mart_seasonality_academic",
    "mart_organizer_ecosystem",
    "mart_team_and_mode_matrix",
    "mart_competition_explorer",
)

_ALLOWED_SORTS: dict[str, str] = {
    "prize_desc": "m.total_prize_vnd DESC, m.name ASC",
    "prize_asc": "m.total_prize_vnd ASC, m.name ASC",
    "name_asc": "m.name ASC",
    "deadline_asc": "d.full_date ASC NULLS LAST, m.name ASC",
}


class GoldMartsTTLCache:
    """Thread-safe bounded In-Memory TTL Cache for Gold mart_* query results."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._entries: OrderedDict[tuple[Any, ...], tuple[float, Any]] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def get_or_set(self, key: tuple[Any, ...], loader: Callable[[], _T]) -> _T:
        """Return cached value within TTL or compute, cache, and return a fresh result."""
        ttl_seconds = settings.gold_mart_cache_ttl_seconds
        if not settings.gold_mart_cache_enabled or ttl_seconds <= 0:
            return loader()

        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None:
                expires_at, value = entry
                if now < expires_at:
                    self._entries.move_to_end(key)
                    self._hits += 1
                    return copy.deepcopy(value)
                del self._entries[key]
                self._evictions += 1

        value = loader()

        with self._lock:
            max_entries = max(1, settings.gold_mart_cache_max_entries)
            self._entries[key] = (time.monotonic() + ttl_seconds, copy.deepcopy(value))
            self._entries.move_to_end(key)
            while len(self._entries) > max_entries:
                self._entries.popitem(last=False)
                self._evictions += 1
            self._misses += 1

        return value

    def invalidate(self) -> None:
        """Clear all cached Gold Mart entries and reset hit/miss counters."""
        with self._lock:
            self._entries.clear()
            self._hits = 0
            self._misses = 0
            self._evictions = 0

    def stats(self) -> dict[str, Any]:
        """Return cache telemetry including hit rate across the 6 Gold mart_* tables."""
        with self._lock:
            now = time.monotonic()
            expired_keys = [k for k, (exp, _) in self._entries.items() if now >= exp]
            for k in expired_keys:
                del self._entries[k]
                self._evictions += 1

            total_requests = self._hits + self._misses
            hit_rate_pct = round((self._hits / total_requests) * 100, 2) if total_requests > 0 else 0.0
            return {
                "enabled": settings.gold_mart_cache_enabled and settings.gold_mart_cache_ttl_seconds > 0,
                "ttl_seconds": settings.gold_mart_cache_ttl_seconds,
                "max_entries": settings.gold_mart_cache_max_entries,
                "cached_entries": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
                "evictions": self._evictions,
                "hit_rate_pct": hit_rate_pct,
                "covered_marts": list(_COVERED_GOLD_MARTS),
            }


_gold_mart_cache = GoldMartsTTLCache()


def invalidate_gold_mart_cache() -> None:
    """Invalidate the Gold Marts TTL cache (called after R2 refresh or in test resets)."""
    _gold_mart_cache.invalidate()


def get_gold_mart_cache_stats() -> dict[str, Any]:
    """Return current In-Memory TTL Cache statistics for the 6 Gold mart_* tables."""
    return _gold_mart_cache.stats()


def _live_status(
    raw_status: str | None,
    deadline_raw: str | None,
    name: str | None = None,
    event_end_raw: str | None = None,
) -> str:
    """Evaluate registration_status dynamically against today's date (DIR-027)."""
    return resolve_effective_registration_status(
        raw_status,
        deadline_raw,
        reference_date=date.today(),
        event_end=event_end_raw,
        name=name,
    )


def _load_seasonality(con: duckdb.DuckDBPyConnection) -> list[SeasonalityMetricDTO]:
    rows = con.execute("""
        SELECT year, month, academic_year, academic_term, competition_count, total_prize_vnd
        FROM mart_seasonality_academic
        ORDER BY year ASC NULLS LAST, month ASC NULLS LAST
    """).fetchall()
    return [
        SeasonalityMetricDTO(
            year=int(r[0]) if r[0] is not None else None,
            month=int(r[1]) if r[1] is not None else None,
            academic_year=str(r[2]),
            academic_term=str(r[3]),  # type: ignore[arg-type]
            competition_count=int(r[4]),
            total_prize_vnd=int(r[5] or 0),
        )
        for r in rows
    ]


def _non_simulated_sql(alias: str = "") -> str:
    """Return SQL predicate excluding controlled derived '(Mô phỏng ...)' demo records."""
    prefix = f"{alias}." if alias else ""
    return (
        f"NOT ({prefix}name ILIKE '%(Mô phỏng %' "
        f"OR COALESCE({prefix}tagline, '') ILIKE '%[Dữ liệu mô phỏng%')"
    )


def fetch_analytics_overview(
    con: duckdb.DuckDBPyConnection,
    *,
    include_simulated: bool = True,
) -> AnalyticsDashboardDTO:
    """Fetch KPI overview, domain analytics, seasonality, mode/team matrix, and top organizers (TTL cached)."""
    today_iso = date.today().isoformat()

    def _load() -> AnalyticsDashboardDTO:
        if include_simulated:
            kpi_row = con.execute("""
                SELECT
                    total_competitions,
                    open_competitions,
                    total_prize_pool_vnd,
                    free_participation_pct,
                    scholarship_competitions,
                    avg_team_size_max,
                    unique_domains,
                    unique_organizers
                FROM mart_kpi_overview
            """).fetchone()

            status_rows = con.execute("""
                SELECT registration_status, registration_deadline_raw, name, event_end_raw
                FROM mart_competition_explorer
            """).fetchall()
            live_open_count = sum(
                1
                for r in status_rows
                if _live_status(r[0], r[1], r[2], r[3]) == "open"
            )

            kpi = (
                KpiOverviewDTO(
                    total_competitions=int(kpi_row[0]),
                    open_competitions=live_open_count if status_rows else int(kpi_row[1]),
                    total_prize_pool_vnd=int(kpi_row[2]),
                    free_participation_pct=float(kpi_row[3] or 0.0),
                    scholarship_competitions=int(kpi_row[4]),
                    avg_team_size_max=float(kpi_row[5] or 0.0),
                    unique_domains=int(kpi_row[6]),
                    unique_organizers=int(kpi_row[7]),
                )
                if kpi_row
                else KpiOverviewDTO(
                    total_competitions=0,
                    open_competitions=0,
                    total_prize_pool_vnd=0,
                    free_participation_pct=0.0,
                    scholarship_competitions=0,
                    avg_team_size_max=0.0,
                    unique_domains=0,
                    unique_organizers=0,
                )
            )

            domain_rows = con.execute("""
                SELECT domain_slug, domain_group, competition_count, ROUND(allocated_prize_vnd), free_count
                FROM mart_domain_analytics
                ORDER BY display_order ASC
            """).fetchall()
            seasonality = _load_seasonality(con)
            matrix_rows = con.execute("""
                SELECT mode_canonical, team_profile, competition_count, total_prize_vnd
                FROM mart_team_and_mode_matrix
                ORDER BY competition_count DESC, mode_canonical ASC
            """).fetchall()
            org_rows = con.execute("""
                SELECT organizer_slug, organizer_name, organizer_tier, role_type, competition_count, ROUND(allocated_prize_vnd)
                FROM mart_organizer_ecosystem
                ORDER BY competition_count DESC, allocated_prize_vnd DESC, organizer_name ASC
                LIMIT 20
            """).fetchall()
        else:
            ns_dc = _non_simulated_sql("dc")
            kpi_row = con.execute(f"""
                SELECT
                    COUNT(*) AS total_competitions,
                    COUNT(*) FILTER (WHERE LOWER(COALESCE(dc.registration_status, '')) = 'open') AS open_competitions,
                    CAST(COALESCE(SUM(f.total_prize_vnd), 0) AS BIGINT) AS total_prize_pool_vnd,
                    ROUND(COALESCE(AVG(CASE WHEN dc.is_free THEN 100.0 ELSE 0.0 END), 0.0), 1) AS free_participation_pct,
                    COUNT(*) FILTER (WHERE f.has_scholarship) AS scholarship_competitions,
                    ROUND(COALESCE(AVG(dc.team_size_max), 0.0), 1) AS avg_team_size_max,
                    (
                        SELECT COUNT(DISTINCT b.domain_sk)
                        FROM bridge_competition_domain AS b
                        JOIN dim_competition AS dc ON b.competition_sk = dc.competition_sk
                        WHERE b.domain_sk > 0 AND {ns_dc}
                    ) AS unique_domains,
                    (
                        SELECT COUNT(DISTINCT bo.organizer_sk)
                        FROM bridge_competition_organizer AS bo
                        JOIN dim_competition AS dc ON bo.competition_sk = dc.competition_sk
                        WHERE {ns_dc}
                    ) AS unique_organizers
                FROM fact_competitions AS f
                JOIN dim_competition AS dc ON f.competition_sk = dc.competition_sk
                WHERE {ns_dc}
            """).fetchone()

            status_rows = con.execute(f"""
                SELECT m.registration_status, m.registration_deadline_raw, m.name, m.event_end_raw
                FROM mart_competition_explorer AS m
                WHERE {_non_simulated_sql("m")}
            """).fetchall()
            live_open_count = sum(
                1
                for r in status_rows
                if _live_status(r[0], r[1], r[2], r[3]) == "open"
            )

            kpi = (
                KpiOverviewDTO(
                    total_competitions=int(kpi_row[0]),
                    open_competitions=live_open_count if status_rows else int(kpi_row[1]),
                    total_prize_pool_vnd=int(kpi_row[2]),
                    free_participation_pct=float(kpi_row[3] or 0.0),
                    scholarship_competitions=int(kpi_row[4]),
                    avg_team_size_max=float(kpi_row[5] or 0.0),
                    unique_domains=int(kpi_row[6]),
                    unique_organizers=int(kpi_row[7]),
                )
                if kpi_row
                else KpiOverviewDTO(
                    total_competitions=0,
                    open_competitions=0,
                    total_prize_pool_vnd=0,
                    free_participation_pct=0.0,
                    scholarship_competitions=0,
                    avg_team_size_max=0.0,
                    unique_domains=0,
                    unique_organizers=0,
                )
            )

            domain_rows = con.execute(f"""
                SELECT
                    dm.domain_slug,
                    dm.domain_group,
                    COUNT(DISTINCT b.competition_sk) AS competition_count,
                    ROUND(COALESCE(SUM(f.total_prize_vnd * b.allocation_weight), 0.0)) AS allocated_prize_vnd,
                    COUNT(DISTINCT b.competition_sk) FILTER (WHERE dc.is_free) AS free_count
                FROM dim_domain AS dm
                JOIN bridge_competition_domain AS b ON dm.domain_sk = b.domain_sk
                JOIN fact_competitions AS f ON b.competition_sk = f.competition_sk
                JOIN dim_competition AS dc ON f.competition_sk = dc.competition_sk
                WHERE {ns_dc}
                GROUP BY dm.domain_sk, dm.domain_slug, dm.domain_group, dm.display_order
                HAVING COUNT(DISTINCT b.competition_sk) > 0
                ORDER BY dm.display_order ASC
            """).fetchall()

            seas_rows = con.execute(f"""
                WITH anchored AS (
                    SELECT
                        f.competition_sk,
                        f.total_prize_vnd,
                        COALESCE(
                            NULLIF(f.event_start_date_sk, -1),
                            NULLIF(f.reg_deadline_date_sk, -1),
                            NULLIF(f.event_end_date_sk, -1),
                            -1
                        ) AS primary_date_sk
                    FROM fact_competitions AS f
                    JOIN dim_competition AS dc ON f.competition_sk = dc.competition_sk
                    WHERE {ns_dc}
                )
                SELECT dd.year, dd.month, dd.academic_year, dd.academic_term, COUNT(*), CAST(COALESCE(SUM(a.total_prize_vnd), 0) AS BIGINT)
                FROM anchored AS a
                JOIN dim_date AS dd ON a.primary_date_sk = dd.date_sk
                GROUP BY dd.year, dd.month, dd.academic_year, dd.academic_term
                ORDER BY dd.year ASC NULLS LAST, dd.month ASC NULLS LAST
            """).fetchall()
            seasonality = [
                SeasonalityMetricDTO(
                    year=int(r[0]) if r[0] is not None else None,
                    month=int(r[1]) if r[1] is not None else None,
                    academic_year=str(r[2]),
                    academic_term=str(r[3]),  # type: ignore[arg-type]
                    competition_count=int(r[4]),
                    total_prize_vnd=int(r[5] or 0),
                )
                for r in seas_rows
            ]

            matrix_rows = con.execute(f"""
                SELECT
                    dc.mode_canonical,
                    dc.team_profile,
                    COUNT(*) AS competition_count,
                    CAST(COALESCE(SUM(f.total_prize_vnd), 0) AS BIGINT) AS total_prize_vnd
                FROM fact_competitions AS f
                JOIN dim_competition AS dc ON f.competition_sk = dc.competition_sk
                WHERE {ns_dc}
                GROUP BY dc.mode_canonical, dc.team_profile
                ORDER BY competition_count DESC, dc.mode_canonical ASC
            """).fetchall()

            org_rows = con.execute(f"""
                SELECT
                    org.organizer_slug,
                    org.organizer_name,
                    org.organizer_tier,
                    b.role_type,
                    COUNT(DISTINCT b.competition_sk) AS competition_count,
                    ROUND(COALESCE(SUM(f.total_prize_vnd * b.allocation_weight), 0.0)) AS allocated_prize_vnd
                FROM bridge_competition_organizer AS b
                JOIN dim_organizer AS org ON b.organizer_sk = org.organizer_sk
                JOIN fact_competitions AS f ON b.competition_sk = f.competition_sk
                JOIN dim_competition AS dc ON f.competition_sk = dc.competition_sk
                WHERE {ns_dc}
                GROUP BY org.organizer_sk, org.organizer_slug, org.organizer_name, org.organizer_tier, b.role_type
                ORDER BY competition_count DESC, allocated_prize_vnd DESC, org.organizer_name ASC
                LIMIT 20
            """).fetchall()

        domains = [
            DomainMetricDTO(
                domain_slug=str(r[0]),
                domain_group=str(r[1]),
                competition_count=int(r[2]),
                allocated_prize_vnd=int(r[3] or 0),
                free_count=int(r[4]),
            )
            for r in domain_rows
        ]
        mode_team_matrix = [
            ModeTeamMetricDTO(
                mode_canonical=str(r[0]),  # type: ignore[arg-type]
                team_profile=str(r[1]),
                competition_count=int(r[2]),
                total_prize_vnd=int(r[3] or 0),
            )
            for r in matrix_rows
        ]
        top_organizers = [
            OrganizerMetricDTO(
                organizer_slug=str(r[0]),
                organizer_name=str(r[1]),
                organizer_tier=str(r[2]),
                role_type=str(r[3]),  # type: ignore[arg-type]
                competition_count=int(r[4]),
                allocated_prize_vnd=int(r[5] or 0),
            )
            for r in org_rows
        ]

        return AnalyticsDashboardDTO(
            kpi=kpi,
            domains=domains,
            seasonality=seasonality,
            mode_team_matrix=mode_team_matrix,
            top_organizers=top_organizers,
        )

    return _gold_mart_cache.get_or_set(("overview", today_iso, include_simulated), _load)


def fetch_seasonality(con: duckdb.DuckDBPyConnection) -> list[SeasonalityMetricDTO]:
    """Fetch academic term & monthly competition seasonality from mart_seasonality_academic (TTL cached)."""
    return _gold_mart_cache.get_or_set(("seasonality",), lambda: _load_seasonality(con))


def fetch_competitions(
    con: duckdb.DuckDBPyConnection,
    *,
    q: str | None = None,
    domain: str | None = None,
    mode: str | None = None,
    is_free: bool | None = None,
    status: str | None = None,
    include_simulated: bool = True,
    sort: str = "prize_desc",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[CompetitionSummaryDTO], int]:
    """Filter and paginate competitions from mart_competition_explorer using prepared placeholders (TTL cached)."""
    q_norm = q.strip() if q and q.strip() else None
    domain_norm = domain.strip().lower() if domain and domain.strip() else None
    mode_norm = mode.strip().lower() if mode and mode.strip() else None
    status_norm = status.strip().lower() if status and status.strip() else None
    today_iso = date.today().isoformat()
    cache_key = (
        "competitions",
        today_iso,
        q_norm,
        domain_norm,
        mode_norm,
        is_free,
        status_norm,
        include_simulated,
        sort,
        page,
        page_size,
    )

    def _load() -> tuple[list[CompetitionSummaryDTO], int]:
        clauses: list[str] = []
        params: list[Any] = []

        if not include_simulated:
            clauses.append(_non_simulated_sql("m"))
        if q_norm:
            like = f"%{q_norm}%"
            clauses.append("(m.name ILIKE ? OR COALESCE(m.summary, '') ILIKE ? OR COALESCE(m.tagline, '') ILIKE ?)")
            params.extend([like, like, like])
        if domain_norm:
            clauses.append("list_contains(m.domain_slugs, ?)")
            params.append(domain_norm)
        if mode_norm:
            clauses.append("LOWER(m.mode_canonical) = LOWER(?)")
            params.append(mode_norm)
        if is_free is not None:
            clauses.append("m.is_free = ?")
            params.append(is_free)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        order_sql = _ALLOWED_SORTS.get(sort, _ALLOWED_SORTS["prize_desc"])

        rows = con.execute(
            f"""
            SELECT
                m.competition_key,
                m.name,
                m.tagline,
                m.canonical_url,
                m.mode_canonical,
                m.is_free,
                m.total_prize_vnd,
                m.has_scholarship,
                m.registration_status,
                m.registration_deadline_raw,
                m.domain_groups,
                m.domain_slugs,
                m.team_size_min,
                m.team_size_max,
                m.team_profile,
                m.event_end_raw
            FROM mart_competition_explorer AS m
            LEFT JOIN fact_competitions AS f ON m.competition_sk = f.competition_sk
            LEFT JOIN dim_date AS d ON f.reg_deadline_date_sk = d.date_sk
            {where_sql}
            ORDER BY {order_sql}
            """,
            params,
        ).fetchall()

        source_url_map = _fetch_silver_source_urls_map(con)
        all_items: list[CompetitionSummaryDTO] = []
        for r in rows:
            effective_status = _live_status(r[8], r[9], str(r[1]), r[15])
            if status_norm and effective_status != status_norm:
                continue
            comp_key_str = str(r[0])
            canon_url_str = str(r[3])
            all_items.append(
                CompetitionSummaryDTO(
                    competition_key=comp_key_str,
                    name=str(r[1]),
                    tagline=r[2],
                    canonical_url=canon_url_str,
                    display_url=resolve_display_url(canon_url_str, source_url_map.get(comp_key_str)),
                    mode_canonical=str(r[4]),
                    is_free=bool(r[5]),
                    total_prize_vnd=int(r[6] or 0),
                    has_scholarship=bool(r[7]),
                    registration_status=effective_status,
                    registration_deadline_raw=r[9],
                    domain_groups=list(r[10] or []),
                    domain_slugs=list(r[11] or []),
                    team_size_min=int(r[12]) if r[12] is not None else None,
                    team_size_max=int(r[13]) if r[13] is not None else None,
                    team_profile=r[14],
                )
            )
        total = len(all_items)
        offset = (page - 1) * page_size
        return all_items[offset : offset + page_size], total

    return _gold_mart_cache.get_or_set(cache_key, _load)


def _fetch_silver_meta_for_competition(
    con: duckdb.DuckDBPyConnection, competition_key: str
) -> dict[str, Any]:
    """Read optional Silver advisor/eligibility metadata without changing the 15-table Gold schema."""
    wanted_cols = (
        "source_url",
        "official_rules_url",
        "organizer_contact",
        "requires_advisor",
        "team_registration_deadline",
        "required_skills",
        "allowed_majors",
        "is_individual_allowed",
        "eligibility_level",
    )
    try:
        exists_row = con.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_name = 'silver_competitions_meta'
            """
        ).fetchone()
        if not exists_row or int(exists_row[0]) == 0:
            return {}

        desc_rows = con.execute("DESCRIBE silver_competitions_meta").fetchall()
        available_cols = {str(r[0]) for r in desc_rows}
        if "competition_key" not in available_cols:
            return {}

        select_cols = [c for c in wanted_cols if c in available_cols]
        if not select_cols:
            return {}

        cols_sql = ", ".join(select_cols)
        meta_row = con.execute(
            f"SELECT {cols_sql} FROM silver_competitions_meta WHERE competition_key = ? LIMIT 1",
            [competition_key],
        ).fetchone()
        if meta_row is None:
            return {}

        return dict(zip(select_cols, meta_row, strict=False))
    except Exception:
        return {}


def fetch_competition_detail(con: duckdb.DuckDBPyConnection, competition_key: str) -> CompetitionDetailDTO | None:
    """Fetch complete competition profile including prize tiers and timeline stages (TTL cached)."""
    today_iso = date.today().isoformat()

    def _load() -> CompetitionDetailDTO | None:
        row = con.execute(
            """
            SELECT
                competition_sk,
                competition_key,
                name,
                tagline,
                canonical_url,
                mode_canonical,
                is_free,
                total_prize_vnd,
                has_scholarship,
                registration_status,
                registration_deadline_raw,
                domain_groups,
                domain_slugs,
                team_size_min,
                team_size_max,
                team_profile,
                summary,
                target_audience,
                location,
                submission_platform,
                challenge_overview,
                organizers,
                partners_and_sponsors,
                event_end_raw
            FROM mart_competition_explorer
            WHERE competition_key = ?
            """,
            [competition_key],
        ).fetchone()
        if row is None:
            return None

        comp_sk = int(row[0])
        prize_rows = con.execute(
            """
            SELECT tier_rank, tier_name, reward_description, estimated_value_vnd, is_scholarship
            FROM fact_prize_tiers
            WHERE competition_sk = ?
            ORDER BY tier_rank ASC
            """,
            [comp_sk],
        ).fetchall()
        stage_rows = con.execute(
            """
            SELECT stage_order, stage_name, start_date_raw, end_date_raw, description
            FROM fact_timeline_stages
            WHERE competition_sk = ?
            ORDER BY stage_order ASC
            """,
            [comp_sk],
        ).fetchall()
        silver_meta = _fetch_silver_meta_for_competition(con, str(row[1]))

        return CompetitionDetailDTO(
            competition_key=str(row[1]),
            name=str(row[2]),
            tagline=row[3],
            canonical_url=str(row[4]),
            display_url=resolve_display_url(str(row[4]), silver_meta.get("source_url")),
            mode_canonical=str(row[5]),
            is_free=bool(row[6]),
            total_prize_vnd=int(row[7] or 0),
            has_scholarship=bool(row[8]),
            registration_status=_live_status(row[9], row[10], str(row[2]), row[23]),
            registration_deadline_raw=row[10],
            domain_groups=list(row[11] or []),
            domain_slugs=list(row[12] or []),
            team_size_min=int(row[13]) if row[13] is not None else None,
            team_size_max=int(row[14]) if row[14] is not None else None,
            team_profile=row[15],
            summary=row[16],
            target_audience=row[17],
            location=row[18],
            submission_platform=row[19],
            challenge_overview=row[20],
            organizers=list(row[21] or []),
            partners_and_sponsors=list(row[22] or []),
            official_rules_url=silver_meta.get("official_rules_url"),
            organizer_contact=silver_meta.get("organizer_contact"),
            requires_advisor=(
                bool(silver_meta["requires_advisor"])
                if silver_meta.get("requires_advisor") is not None
                else None
            ),
            team_registration_deadline_raw=silver_meta.get("team_registration_deadline"),
            required_skills=list(silver_meta.get("required_skills") or []),
            allowed_majors=list(silver_meta.get("allowed_majors") or []),
            is_individual_allowed=(
                bool(silver_meta["is_individual_allowed"])
                if silver_meta.get("is_individual_allowed") is not None
                else None
            ),
            eligibility_level=silver_meta.get("eligibility_level"),
            prizes=[
                PrizeTierDTO(
                    tier_rank=int(p[0]),
                    tier_name=str(p[1]),
                    reward_description=str(p[2]),
                    estimated_value_vnd=int(p[3] or 0),
                    is_scholarship=bool(p[4]),
                )
                for p in prize_rows
            ],
            timeline_stages=[
                TimelineStageDTO(
                    stage_order=int(s[0]),
                    stage_name=str(s[1]),
                    start_date_raw=s[2],
                    end_date_raw=s[3],
                    description=s[4],
                )
                for s in stage_rows
            ],
        )

    return _gold_mart_cache.get_or_set(("competition_detail", today_iso, competition_key), _load)


def check_competition_name(con: duckdb.DuckDBPyConnection, competition_key: str) -> str | None:
    """Return canonical competition name if competition_key exists in Gold, else None."""
    row = con.execute(
        "SELECT name FROM dim_competition WHERE competition_key = ?",
        [competition_key],
    ).fetchone()
    return str(row[0]) if row else None


def fetch_gold_metadata_map(
    con: duckdb.DuckDBPyConnection, keys: list[str]
) -> dict[str, tuple[str, int]]:
    """Return {competition_key: (mode_canonical, total_prize_vnd)} for saved bookmarks (TTL cached)."""
    if not keys:
        return {}
    sorted_keys = tuple(sorted(set(keys)))

    def _load() -> dict[str, tuple[str, int]]:
        placeholders = ", ".join(["?"] * len(sorted_keys))
        rows = con.execute(
            f"""
            SELECT competition_key, mode_canonical, total_prize_vnd
            FROM mart_competition_explorer
            WHERE competition_key IN ({placeholders})
            """,
            list(sorted_keys),
        ).fetchall()
        return {str(r[0]): (str(r[1]), int(r[2] or 0)) for r in rows}

    return _gold_mart_cache.get_or_set(("metadata_map", sorted_keys), _load)


@dataclass(frozen=True)
class CompetitionTeamConstraint:
    """Canonical Gold layer competition constraints for team formation (TASK-SRV-02)."""

    competition_key: str
    name: str
    team_size_min: int | None
    team_size_max: int | None
    team_profile: str | None
    registration_status: str | None
    canonical_url: str | None


def fetch_competition_team_constraints(
    con: duckdb.DuckDBPyConnection, competition_key: str
) -> CompetitionTeamConstraint | None:
    """Fetch team size rules and canonical metadata for a competition from mart_competition_explorer."""
    today_iso = date.today().isoformat()

    def _load() -> CompetitionTeamConstraint | None:
        row = con.execute(
            """
            SELECT
                competition_key,
                name,
                team_size_min,
                team_size_max,
                team_profile,
                registration_status,
                canonical_url,
                registration_deadline_raw,
                event_end_raw
            FROM mart_competition_explorer
            WHERE competition_key = ?
            """,
            [competition_key],
        ).fetchone()
        if row is None:
            return None
        return CompetitionTeamConstraint(
            competition_key=str(row[0]),
            name=str(row[1]),
            team_size_min=int(row[2]) if row[2] is not None else None,
            team_size_max=int(row[3]) if row[3] is not None else None,
            team_profile=str(row[4]) if row[4] is not None else None,
            registration_status=_live_status(row[5], row[7], str(row[1]), row[8]),
            canonical_url=str(row[6]) if row[6] is not None else None,
        )

    return _gold_mart_cache.get_or_set(("team_constraints", today_iso, competition_key), _load)
