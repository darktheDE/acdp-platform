"""Offline deployment contract tests for TASK-CLD-08 ($0/month Full Cloud Production)."""

from __future__ import annotations

import json

import httpx
import pytest
import yaml

from acdp.api.middleware import security as security_mod
from acdp.api.middleware.security import MultiTierRateLimiter
from acdp.config import AppConfig
from acdp.v2.cloud_ops import ping_serving_api
from acdp.v2.prod_verify import (
    run_production_verification,
    verify_vercel_frontend,
    wake_and_check_backend,
)
from acdp.v2.security_audit import REPO_ROOT, run_security_audit


def test_dockerfile_api_production_hardening() -> None:
    """Verify Dockerfile.api enforces non-root UID 1000, multi-port binding, and 256MB DuckDB cap."""
    dockerfile = (REPO_ROOT / "Dockerfile.api").read_text(encoding="utf-8")
    for token in (
        "--uid 1000",
        "USER appuser",
        "PORT=7860",
        "${PORT:-7860}",
        "DUCKDB_MEMORY_LIMIT=256MB",
        "DUCKDB_THREADS=2",
        "--workers 1",
        "INSTALL httpfs",
    ):
        assert token in dockerfile, f"Missing production hardening token '{token}' in Dockerfile.api"


def test_render_yaml_and_vercel_json_main_only_dir025() -> None:
    """Verify Render Free and Vercel Hobby deployment manifests follow DIR-025 main-only rule."""
    render_cfg = yaml.safe_load((REPO_ROOT / "render.yaml").read_text(encoding="utf-8"))
    services = render_cfg["services"]
    assert len(services) == 1
    api_svc = services[0]
    assert api_svc["name"] == "acdp-api"
    assert api_svc["runtime"] == "docker"
    assert api_svc["dockerfilePath"] == "./Dockerfile.api"
    assert api_svc["branch"] == "main"
    assert api_svc["plan"] == "free"
    assert api_svc["healthCheckPath"] == "/api/v1/health"

    vercel_cfg = json.loads((REPO_ROOT / "apps" / "web" / "vercel.json").read_text(encoding="utf-8"))
    deployment_enabled = vercel_cfg["git"]["deploymentEnabled"]
    assert deployment_enabled["main"] is True
    assert deployment_enabled["**"] is False
    assert "main" in vercel_cfg["ignoreCommand"]


def test_next_config_and_api_client_same_origin_proxy() -> None:
    """Verify Vercel rewrite proxy, conditional standalone output, OWASP headers, and cookie credentials."""
    next_cfg = (REPO_ROOT / "apps" / "web" / "next.config.ts").read_text(encoding="utf-8")
    for token in (
        'process.env.VERCEL === "1"',
        'isVercel ? undefined : "standalone"',
        "/api/v1/:path*",
        "poweredByHeader: false",
        "X-Content-Type-Options",
        "X-Frame-Options",
        "Referrer-Policy",
    ):
        assert token in next_cfg, f"Missing token '{token}' in apps/web/next.config.ts"

    api_client = (REPO_ROOT / "apps" / "web" / "lib" / "api-client.ts").read_text(encoding="utf-8")
    assert 'process.env.NEXT_PUBLIC_USE_REWRITE_PROXY === "true"' in api_client
    assert 'return "";' in api_client
    assert 'credentials: "include"' in api_client


def test_security_audit_strict_prod_with_mocked_live_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify strict-prod 8/8 security gates pass with mocked live HTTP responses."""
    monkeypatch.setattr(security_mod, "rate_limiter", MultiTierRateLimiter())
    prod_cfg = AppConfig(
        _env_file=None,
        environment="production",
        jwt_secret_key="9f8e7d6c5b4a3928172635445566778899aabbccddeeff001122334455667788",
        admin_emails="admin.acdplatform@gmail.com",
        cors_origins="https://acdp-platform.vercel.app",
        cors_origin_regex=r"^https://.*\.vercel\.app$",
    )

    owasp_headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
        "Strict-Transport-Security": "max-age=63072000; includeSubDomains; preload",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/v1/health" and request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "status": "ok",
                    "postgres": "up",
                    "duckdb": "up",
                    "qdrant": "up",
                    "gold_competitions_count": 24,
                },
                headers=owasp_headers,
            )
        if path in {"/docs", "/redoc", "/openapi.json"}:
            return httpx.Response(404, json={"detail": "Not Found"}, headers=owasp_headers)
        if path == "/api/v1/rag/chat" and request.method == "POST":
            return httpx.Response(401, json={"detail": "Not authenticated"}, headers=owasp_headers)
        if path == "/api/v1/admin/telemetry" and request.method == "GET":
            return httpx.Response(401, json={"detail": "Not authenticated"}, headers=owasp_headers)
        return httpx.Response(500, json={"detail": f"Unexpected probe: {request.method} {path}"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        report = run_security_audit(
            repo_root=REPO_ROOT,
            config=prod_cfg,
            strict_prod=True,
            base_url="https://acdp-api.onrender.com",
            http_client=client,
        )

    assert report.passed is True
    assert report.gates_passed == 8
    assert report.mode == "live"

    checks_by_name = {chk.name: chk.passed for gate in report.gates for chk in gate.checks}
    for live_check in (
        "live_rag_chat_401",
        "live_public_docs_404",
        "live_admin_telemetry_401",
        "live_headers_and_cors_rejection",
    ):
        assert checks_by_name.get(live_check) is True


def test_cloud_ops_ping_serving_api_cold_start_retry() -> None:
    """Verify ping_serving_api retries once on Render 503 cold-start and succeeds with 200 OK."""
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert request.url.path == "/api/v1/health"
        if attempts == 1:
            return httpx.Response(503, text="Service waking up")
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "postgres": "up",
                "duckdb": "up",
                "qdrant": "up",
                "gold_competitions_count": 24,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = ping_serving_api(
            api_url="https://acdp-api.onrender.com",
            max_retries=2,
            retry_delay=0.0,
            strict_api=True,
            http_client=client,
        )

    assert result["status"] == "ok"
    assert result["attempts"] == 2
    assert result["http_status"] == 200
    assert result["api_health"]["gold_competitions_count"] == 24


def test_prod_verify_wake_backend_cold_start_and_degraded_fail_fast() -> None:
    """Verify wake_and_check_backend retries 503 cold-start and rejects degraded health."""
    attempts = 0

    def wake_handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, text="Render waking up")
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "postgres": "up",
                "duckdb": "up",
                "qdrant": "up",
                "gold_competitions_count": 24,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(wake_handler)) as client:
        ok_res = wake_and_check_backend(
            "https://acdp-api.onrender.com",
            wake_timeout=10.0,
            retry_delay=0.0,
            http_client=client,
        )
    assert ok_res.passed is True
    assert ok_res.attempts == 2
    assert ok_res.gold_competitions_count == 24

    def degraded_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status": "degraded",
                "postgres": "up",
                "duckdb": "down",
                "qdrant": "up",
                "gold_competitions_count": 0,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(degraded_handler)) as client:
        bad_res = wake_and_check_backend(
            "https://acdp-api.onrender.com",
            wake_timeout=5.0,
            retry_delay=0.0,
            http_client=client,
        )
    assert bad_res.passed is False
    assert bad_res.status == "degraded"


def test_prod_verify_vercel_frontend_and_proxy_leak_detection() -> None:
    """Verify Vercel SSR headers + Same-Origin proxy pass on 200/404 and fail if /openapi.json leaks."""
    vercel_headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }

    def ok_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/health":
            return httpx.Response(
                200,
                json={"status": "ok", "postgres": "up", "duckdb": "up", "qdrant": "up", "gold_competitions_count": 24},
            )
        if request.url.path == "/openapi.json":
            return httpx.Response(404, json={"detail": "Not Found"})
        return httpx.Response(200, text="<html>ok</html>", headers=vercel_headers)

    with httpx.Client(transport=httpx.MockTransport(ok_handler)) as client:
        pages, proxy = verify_vercel_frontend("https://acdp-platform.vercel.app", http_client=client)
    assert all(p.passed for p in pages)
    assert proxy.passed is True
    assert proxy.openapi_status == 404

    def leak_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/openapi.json":
            return httpx.Response(200, json={"openapi": "3.1.0"})
        if request.url.path == "/api/v1/health":
            return httpx.Response(200, json={"status": "ok", "gold_competitions_count": 24})
        return httpx.Response(200, text="<html>ok</html>", headers=vercel_headers)

    with httpx.Client(transport=httpx.MockTransport(leak_handler)) as client:
        _, bad_proxy = verify_vercel_frontend("https://acdp-platform.vercel.app", http_client=client)
    assert bad_proxy.passed is False
    assert bad_proxy.openapi_status == 200


def test_run_production_verification_end_to_end_no_secret_leak(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify full run_production_verification passes with mocked Render + Vercel and never leaks secrets."""
    monkeypatch.setattr(security_mod, "rate_limiter", MultiTierRateLimiter())
    sentinel_secret = "9f8e7d6c5b4a3928172635445566778899aabbccddeeff001122334455667788"
    prod_cfg = AppConfig(
        _env_file=None,
        environment="production",
        jwt_secret_key=sentinel_secret,
        admin_emails="admin.acdplatform@gmail.com",
        cors_origins="https://acdp-platform.vercel.app",
        cors_origin_regex=r"^https://.*\.vercel\.app$",
    )
    owasp_headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
        "Strict-Transport-Security": "max-age=63072000; includeSubDomains; preload",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        path = request.url.path
        if host == "acdp-api.onrender.com":
            if path == "/api/v1/health":
                return httpx.Response(
                    200,
                    json={
                        "status": "ok",
                        "postgres": "up",
                        "duckdb": "up",
                        "qdrant": "up",
                        "gold_competitions_count": 24,
                    },
                    headers=owasp_headers,
                )
            if path in {"/api/v1/analytics/overview", "/api/v1/competitions"}:
                return httpx.Response(200, json={"ok": True}, headers=owasp_headers)
            if path in {"/docs", "/redoc", "/openapi.json"}:
                return httpx.Response(404, json={"detail": "Not Found"}, headers=owasp_headers)
            if path in {"/api/v1/rag/chat", "/api/v1/admin/telemetry"}:
                return httpx.Response(401, json={"detail": "Not authenticated"}, headers=owasp_headers)
        if host == "acdp-platform.vercel.app":
            if path == "/api/v1/health":
                return httpx.Response(200, json={"status": "ok", "gold_competitions_count": 24})
            if path == "/openapi.json":
                return httpx.Response(404, json={"detail": "Not Found"})
            return httpx.Response(200, text="<html>vercel</html>", headers=owasp_headers)
        return httpx.Response(500, json={"detail": f"Unexpected request {request.url}"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        prod_report, sec_report = run_production_verification(
            api_url="https://acdp-api.onrender.com",
            web_url="https://acdp-platform.vercel.app",
            repo_root=REPO_ROOT,
            config=prod_cfg,
            strict_prod=True,
            warm_runs=2,
            wake_timeout=10.0,
            retry_delay=0.0,
            http_client=client,
        )

    assert prod_report.passed is True
    assert sec_report.passed is True
    assert sec_report.gates_passed == 8
    dumped = json.dumps(prod_report.model_dump()) + json.dumps(sec_report.model_dump())
    assert sentinel_secret not in dumped
