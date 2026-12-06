"""TASK-CLD-08: Full Cloud Production Verification CLI (Render Free + Vercel Hobby).

Verifies live Render FastAPI container wake/health, In-Memory TTL Cache warm latency,
Vercel Hobby SSR pages + OWASP security headers + Same-Origin rewrite proxy, and
delegates to TASK-SEC-03 `run_security_audit()` for strict G1-G8 enforcement.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from acdp.config import AppConfig, settings
from acdp.v2.security_audit import (
    REPO_ROOT,
    SecurityAuditReport,
    load_config_from_env_file,
    run_security_audit,
)

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

DEFAULT_API_URL = "https://acdp-api.onrender.com"
DEFAULT_WEB_URL = "https://acdp-platform.vercel.app"
DEFAULT_WARM_PATHS: tuple[str, ...] = (
    "/api/v1/health",
    "/api/v1/analytics/overview",
    "/api/v1/competitions?size=20",
)
DEFAULT_WEB_PAGES: tuple[str, ...] = (
    "/",
    "/competitions",
    "/dashboard",
    "/login",
    "/copilot",
)


class BackendHealthCheck(BaseModel):
    """Render Free FastAPI wake and /api/v1/health readiness probe result."""

    api_url: str
    passed: bool
    http_status: int | None = None
    attempts: int
    cold_start_ms: float
    status: str = "down"
    postgres: str = "down"
    duckdb: str = "down"
    qdrant: str = "down"
    gold_competitions_count: int = 0
    error: str | None = None


class EndpointLatencyStats(BaseModel):
    """Latency percentiles and success rate across warm production requests."""

    path: str
    runs: int
    ok_count: int
    min_ms: float
    p50_ms: float
    p95_ms: float
    max_ms: float
    passed: bool


class FrontendPageCheck(BaseModel):
    """Single Vercel Hobby page status and OWASP header check."""

    path: str
    http_status: int | None = None
    latency_ms: float
    headers_ok: bool
    passed: bool
    detail: str


class VercelProxyCheck(BaseModel):
    """Same-Origin rewrite proxy (/api/v1/*) and hidden /openapi.json check on Vercel."""

    health_status: int | None = None
    health_latency_ms: float = 0.0
    health_payload_status: str = "unknown"
    gold_competitions_count: int = 0
    openapi_status: int | None = None
    openapi_latency_ms: float = 0.0
    passed: bool
    detail: str


class ProductionVerificationReport(BaseModel):
    """Full TASK-CLD-08 Production Cloud Verification report (zero secret output)."""

    task_id: str = "TASK-CLD-08"
    verified_at_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    api_url: str
    web_url: str
    passed: bool
    elapsed_ms: float
    backend_health: BackendHealthCheck
    warm_latency: list[EndpointLatencyStats] = Field(default_factory=list)
    frontend_pages: list[FrontendPageCheck] = Field(default_factory=list)
    vercel_proxy: VercelProxyCheck
    security_gates_passed: int
    security_gates_total: int
    security_mode: Literal["preflight", "strict-prod", "live"]
    security_passed: bool

    def to_console_summary(self) -> str:
        """Render concise human-readable verification summary without leaking secrets."""
        lines = [
            "=" * 88,
            f"TASK-CLD-08 PRODUCTION CLOUD VERIFICATION | Status: {'PASSED' if self.passed else 'FAILED'}",
            f"Backend (Render): {self.api_url} | Frontend (Vercel): {self.web_url}",
            f"Verified UTC: {self.verified_at_utc} | Elapsed: {self.elapsed_ms:.2f} ms",
            "-" * 88,
            f"[{'PASS' if self.backend_health.passed else 'FAIL'}] Backend Wake & Health | "
            f"HTTP {self.backend_health.http_status} | attempts={self.backend_health.attempts} | "
            f"wake={self.backend_health.cold_start_ms:.1f} ms | "
            f"pg={self.backend_health.postgres} duck={self.backend_health.duckdb} "
            f"qdrant={self.backend_health.qdrant} gold={self.backend_health.gold_competitions_count}",
        ]
        for stat in self.warm_latency:
            lines.append(
                f"[{'PASS' if stat.passed else 'FAIL'}] Warm Latency {stat.path} | "
                f"{stat.ok_count}/{stat.runs} ok | min={stat.min_ms:.1f} p50={stat.p50_ms:.1f} "
                f"p95={stat.p95_ms:.1f} max={stat.max_ms:.1f} ms"
            )
        page_ok = sum(1 for p in self.frontend_pages if p.passed)
        lines.append(
            f"[{'PASS' if page_ok == len(self.frontend_pages) else 'FAIL'}] Vercel SSR & Headers | "
            f"{page_ok}/{len(self.frontend_pages)} pages 200 OK + OWASP headers"
        )
        for pg in self.frontend_pages:
            if not pg.passed:
                lines.append(f"       [FAIL] {pg.path}: {pg.detail}")
        lines.append(
            f"[{'PASS' if self.vercel_proxy.passed else 'FAIL'}] Vercel Same-Origin Proxy | "
            f"{self.vercel_proxy.detail}"
        )
        lines.append(
            f"[{'PASS' if self.security_passed else 'FAIL'}] Security Gate (TASK-SEC-03 {self.security_mode}) | "
            f"{self.security_gates_passed}/{self.security_gates_total} gates"
        )
        lines.append("=" * 88)
        return "\n".join(lines)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return round(ordered[lo], 2)
    frac = rank - lo
    return round(ordered[lo] + frac * (ordered[hi] - ordered[lo]), 2)


def wake_and_check_backend(
    api_url: str,
    *,
    wake_timeout: float = 90.0,
    retry_delay: float = 3.0,
    http_client: httpx.Client | None = None,
) -> BackendHealthCheck:
    """Poll GET /api/v1/health until Render Free wakes up and all 3 data engines report up."""
    base = api_url.strip().rstrip("/")
    health_url = f"{base}/api/v1/health"
    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=30.0, follow_redirects=True)
    t_start = time.perf_counter()
    attempts = 0
    last_status: int | None = None
    last_error: str | None = None

    try:
        while True:
            attempts += 1
            try:
                resp = client.get(health_url)
                last_status = resp.status_code
                if resp.status_code in {502, 503, 504}:
                    last_error = f"HTTP {resp.status_code} (Render cold-start)"
                else:
                    payload = resp.json() if resp.content else {}
                    elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
                    status_val = str(payload.get("status", "down"))
                    pg_val = str(payload.get("postgres", "down"))
                    duck_val = str(payload.get("duckdb", "down"))
                    qdrant_val = str(payload.get("qdrant", "down"))
                    gold_cnt = int(payload.get("gold_competitions_count") or 0)
                    healthy = (
                        resp.status_code == 200
                        and status_val == "ok"
                        and pg_val == "up"
                        and duck_val == "up"
                        and qdrant_val == "up"
                        and gold_cnt > 0
                    )
                    return BackendHealthCheck(
                        api_url=base,
                        passed=healthy,
                        http_status=resp.status_code,
                        attempts=attempts,
                        cold_start_ms=elapsed_ms,
                        status=status_val,
                        postgres=pg_val,
                        duckdb=duck_val,
                        qdrant=qdrant_val,
                        gold_competitions_count=gold_cnt,
                        error=None if healthy else f"Unhealthy payload: {payload}",
                    )
            except Exception as exc:
                last_error = str(exc)

            elapsed_sec = time.perf_counter() - t_start
            if elapsed_sec + retry_delay > wake_timeout:
                return BackendHealthCheck(
                    api_url=base,
                    passed=False,
                    http_status=last_status,
                    attempts=attempts,
                    cold_start_ms=round(elapsed_sec * 1000, 2),
                    error=last_error or "Wake timeout exceeded",
                )
            if retry_delay > 0:
                time.sleep(retry_delay)
    finally:
        if owns_client:
            client.close()


def benchmark_warm_endpoints(
    api_url: str,
    *,
    paths: tuple[str, ...] = DEFAULT_WARM_PATHS,
    runs: int = 5,
    http_client: httpx.Client | None = None,
) -> list[EndpointLatencyStats]:
    """Measure warm response latency across core FastAPI + DuckDB TTL Cache endpoints."""
    base = api_url.strip().rstrip("/")
    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=20.0, follow_redirects=True)
    results: list[EndpointLatencyStats] = []
    try:
        for path in paths:
            latencies: list[float] = []
            ok_count = 0
            for _ in range(max(1, runs)):
                t0 = time.perf_counter()
                try:
                    resp = client.get(f"{base}{path}")
                    ms = round((time.perf_counter() - t0) * 1000, 2)
                    latencies.append(ms)
                    if resp.status_code == 200:
                        ok_count += 1
                except Exception:
                    latencies.append(round((time.perf_counter() - t0) * 1000, 2))
            results.append(
                EndpointLatencyStats(
                    path=path,
                    runs=max(1, runs),
                    ok_count=ok_count,
                    min_ms=round(min(latencies), 2),
                    p50_ms=round(statistics.median(latencies), 2),
                    p95_ms=_percentile(latencies, 95.0),
                    max_ms=round(max(latencies), 2),
                    passed=ok_count == max(1, runs),
                )
            )
        return results
    finally:
        if owns_client:
            client.close()


def verify_vercel_frontend(
    web_url: str,
    *,
    pages: tuple[str, ...] = DEFAULT_WEB_PAGES,
    http_client: httpx.Client | None = None,
) -> tuple[list[FrontendPageCheck], VercelProxyCheck]:
    """Verify Vercel Hobby SSR pages, OWASP headers, and Same-Origin /api/v1 rewrite proxy."""
    base = web_url.strip().rstrip("/")
    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=25.0, follow_redirects=False)
    page_checks: list[FrontendPageCheck] = []
    try:
        for page_path in pages:
            t0 = time.perf_counter()
            try:
                resp = client.get(f"{base}{page_path}")
                ms = round((time.perf_counter() - t0) * 1000, 2)
                xcto = resp.headers.get("X-Content-Type-Options") == "nosniff"
                xfo = resp.headers.get("X-Frame-Options") == "DENY"
                ref = bool(resp.headers.get("Referrer-Policy"))
                no_powered_by = "x-powered-by" not in {k.lower() for k in resp.headers}
                headers_ok = xcto and xfo and ref and no_powered_by
                passed = resp.status_code == 200 and headers_ok
                page_checks.append(
                    FrontendPageCheck(
                        path=page_path,
                        http_status=resp.status_code,
                        latency_ms=ms,
                        headers_ok=headers_ok,
                        passed=passed,
                        detail=(
                            f"HTTP {resp.status_code}, headers_ok={headers_ok}"
                            if passed
                            else f"HTTP {resp.status_code}, xcto={xcto}, xfo={xfo}, ref={ref}, no_powered_by={no_powered_by}"
                        ),
                    )
                )
            except Exception as exc:
                page_checks.append(
                    FrontendPageCheck(
                        path=page_path,
                        latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                        headers_ok=False,
                        passed=False,
                        detail=f"Request error: {exc}",
                    )
                )

        # Same-Origin Rewrite Proxy checks
        t_h = time.perf_counter()
        health_status: int | None = None
        health_payload_status = "unknown"
        gold_cnt = 0
        health_err = ""
        try:
            h_resp = client.get(f"{base}/api/v1/health")
            health_status = h_resp.status_code
            if h_resp.status_code == 200:
                payload = h_resp.json()
                health_payload_status = str(payload.get("status", "unknown"))
                gold_cnt = int(payload.get("gold_competitions_count") or 0)
        except Exception as exc:
            health_err = str(exc)
        health_ms = round((time.perf_counter() - t_h) * 1000, 2)

        t_o = time.perf_counter()
        openapi_status: int | None = None
        openapi_err = ""
        try:
            o_resp = client.get(f"{base}/openapi.json")
            openapi_status = o_resp.status_code
        except Exception as exc:
            openapi_err = str(exc)
        openapi_ms = round((time.perf_counter() - t_o) * 1000, 2)

        proxy_ok = (
            health_status == 200
            and health_payload_status == "ok"
            and gold_cnt > 0
            and openapi_status == 404
        )
        detail = (
            f"/api/v1/health -> HTTP {health_status} ({health_payload_status}, gold={gold_cnt}, {health_ms} ms); "
            f"/openapi.json -> HTTP {openapi_status} ({openapi_ms} ms)"
        )
        if health_err or openapi_err:
            detail = f"{detail}; errors={[e for e in (health_err, openapi_err) if e]}"

        proxy_check = VercelProxyCheck(
            health_status=health_status,
            health_latency_ms=health_ms,
            health_payload_status=health_payload_status,
            gold_competitions_count=gold_cnt,
            openapi_status=openapi_status,
            openapi_latency_ms=openapi_ms,
            passed=proxy_ok,
            detail=detail,
        )
        return page_checks, proxy_check
    finally:
        if owns_client:
            client.close()


def run_production_verification(
    *,
    api_url: str = DEFAULT_API_URL,
    web_url: str = DEFAULT_WEB_URL,
    repo_root: Path = REPO_ROOT,
    config: AppConfig | None = None,
    strict_prod: bool = True,
    probe_rate_limit: bool = False,
    warm_runs: int = 5,
    wake_timeout: float = 90.0,
    retry_delay: float = 3.0,
    http_client: httpx.Client | None = None,
) -> tuple[ProductionVerificationReport, SecurityAuditReport]:
    """Execute end-to-end Render + Vercel + TASK-SEC-03 live verification."""
    t_total = time.perf_counter()
    normalized_api = api_url.strip().rstrip("/")
    normalized_web = web_url.strip().rstrip("/")

    backend_health = wake_and_check_backend(
        normalized_api,
        wake_timeout=wake_timeout,
        retry_delay=retry_delay,
        http_client=http_client,
    )
    warm_latency = benchmark_warm_endpoints(
        normalized_api,
        runs=warm_runs,
        http_client=http_client,
    )
    frontend_pages, vercel_proxy = verify_vercel_frontend(
        normalized_web,
        http_client=http_client,
    )
    sec_report = run_security_audit(
        repo_root=repo_root,
        config=config or settings,
        strict_prod=strict_prod,
        base_url=normalized_api,
        probe_rate_limit=probe_rate_limit,
        http_client=http_client,
    )

    overall_passed = (
        backend_health.passed
        and all(item.passed for item in warm_latency)
        and all(page.passed for page in frontend_pages)
        and vercel_proxy.passed
        and sec_report.passed
    )
    report = ProductionVerificationReport(
        api_url=normalized_api,
        web_url=normalized_web,
        passed=overall_passed,
        elapsed_ms=round((time.perf_counter() - t_total) * 1000, 2),
        backend_health=backend_health,
        warm_latency=warm_latency,
        frontend_pages=frontend_pages,
        vercel_proxy=vercel_proxy,
        security_gates_passed=sec_report.gates_passed,
        security_gates_total=sec_report.gates_total,
        security_mode=sec_report.mode,
        security_passed=sec_report.passed,
    )
    return report, sec_report


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m acdp.v2.prod_verify",
        description="TASK-CLD-08 Production Cloud Verification CLI (Render Free + Vercel Hobby)",
    )
    parser.add_argument("--api-url", default=DEFAULT_API_URL, help="Deployed Render FastAPI base URL")
    parser.add_argument("--web-url", default=DEFAULT_WEB_URL, help="Deployed Vercel Hobby Next.js URL")
    parser.add_argument("--env-file", type=Path, default=None, help="Optional candidate .env.production file")
    parser.add_argument(
        "--no-strict-prod",
        action="store_true",
        help="Disable strict-prod mode during TASK-SEC-03 audit (defaults to strict-prod)",
    )
    parser.add_argument(
        "--probe-rate-limit",
        action="store_true",
        help="Actively probe live /api/v1/auth/login for HTTP 429 verification",
    )
    parser.add_argument("--warm-runs", type=int, default=5, help="Requests per endpoint for warm latency")
    parser.add_argument("--wake-timeout", type=float, default=90.0, help="Max seconds to wait for Render cold start")
    parser.add_argument("--out", type=Path, default=None, help="Output path for ProductionVerificationReport JSON")
    parser.add_argument("--security-out", type=Path, default=None, help="Output path for SecurityAuditReport JSON")
    parser.add_argument("--json", action="store_true", dest="print_json", help="Print JSON summary to stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning exit code 0 when production verification and 8/8 security gates pass."""
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    cfg = load_config_from_env_file(args.env_file.resolve()) if args.env_file else settings

    report, sec_report = run_production_verification(
        api_url=args.api_url,
        web_url=args.web_url,
        repo_root=REPO_ROOT,
        config=cfg,
        strict_prod=not args.no_strict_prod,
        probe_rate_limit=args.probe_rate_limit,
        warm_runs=args.warm_runs,
        wake_timeout=args.wake_timeout,
    )

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(report.model_dump(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if args.security_out is not None:
        args.security_out.parent.mkdir(parents=True, exist_ok=True)
        args.security_out.write_text(
            json.dumps(sec_report.model_dump(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.print_json:
        print(json.dumps(report.model_dump(), ensure_ascii=False, indent=2))
    else:
        print(report.to_console_summary())
        print(sec_report.to_console_summary())

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
