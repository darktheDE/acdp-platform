"""TASK-SEC-03: Automated Pre-Deployment Security Gate CLI (Gates G1–G8).

Verifies all 8 mandatory security gates before deploying ACDP to Vercel Hobby and
Hugging Face Spaces / Render:
  G1: Secret Isolation (no sensitive NEXT_PUBLIC_* vars, no tracked .env/keys, no hardcoded secrets)
  G2: Fail-Fast JWT Secret & Secure Cookie Hardening (OWASP A04:2025)
  G3: Auth-Only RAG Gate on /api/v1/rag/chat & /query (OWASP A01:2025)
  G4: Multi-Tier Rate Limiting (5/m, 30/d, 10 RPM, 10 Auth/m, 60 Public/m) & max_output_tokens=600 (LLM10:2025)
  G5: Hidden Public /docs, /redoc, /openapi.json in Production & Admin-Only Docs (OWASP A02:2025)
  G6: Admin RBAC (/api/v1/admin/*, require_admin, /admin UI guard, ADMIN_EMAILS) (OWASP A01:2025)
  G7: Strict CORS Whitelist, 7 OWASP Security Headers & HTTP 500 Exception Masking (OWASP A02/A10:2025)
  G8: Free-Tier Hard-Cap Guardrail ($0 LLM fallback chain, BGE-M3, R2 TLS, caches, container caps)

Usage:
    uv run python -m acdp.v2.security_audit
    uv run python -m acdp.v2.security_audit --strict-prod --env-file .env.production
    uv run python -m acdp.v2.security_audit --base-url https://acdp-api.hf.space
    uv run python -m acdp.v2.security_audit --out docs/experiments/data/sec03-security-audit-report.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, Field

from acdp.api.dependencies import get_current_user, require_admin
from acdp.api.main import app as live_app
from acdp.api.middleware import security as security_mod
from acdp.api.middleware.security import (
    MultiTierRateLimiter,
    SecurityHardeningMiddleware,
    enforce_ai_rate_limit,
    register_security_exception_handlers,
)
from acdp.api.routers import auth as auth_router
from acdp.config import DEFAULT_DEV_JWT_SECRET, AppConfig, settings

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[3]

ALLOWED_NEXT_PUBLIC_VARS = frozenset(
    {
        "NEXT_PUBLIC_API_URL",
        "NEXT_PUBLIC_USE_REWRITE_PROXY",
        "NEXT_PUBLIC_APP_URL",
        "NEXT_PUBLIC_SITE_URL",
        "NEXT_PUBLIC_ENVIRONMENT",
    }
)

SENSITIVE_NEXT_PUBLIC_KEYWORDS = (
    "SECRET",
    "KEY",
    "TOKEN",
    "PASSWORD",
    "PASSWD",
    "DATABASE_URL",
    "SUPABASE",
    "AWS_",
    "QDRANT_API",
    "GEMINI",
    "GROQ",
    "OPENROUTER",
    "CLOUDFLARE_API",
    "JWT",
    "MOTHERDUCK",
    "PRIVATE",
    "CREDENTIAL",
)

NEXT_PUBLIC_VAR_RE = re.compile(r"\b(NEXT_PUBLIC_[A-Z0-9_]+)\b")

HIGH_CONFIDENCE_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{32,}\b")),
    ("groq_api_key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("openrouter_api_key", re.compile(r"\bsk-or-v1-[0-9a-fA-F]{32,}\b")),
    (
        "cloud_postgres_uri_with_password",
        re.compile(
            r"postgres(?:ql)?(?:\+asyncpg)?://[^:\s'\"]+:[^@\s'\"]+@"
            r"(?!(?:localhost|127\.0\.0\.1|postgres|host\b|example\.com))[A-Za-z0-9._-]+"
        ),
    ),
    ("pem_private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
)

TRACKED_SECRET_FILE_RE = re.compile(r"(?:^|/)\.env(?:\.(?!example$).*)?$|\.pem$|\.key$", re.IGNORECASE)
WEB_SCAN_SUFFIXES = frozenset({".ts", ".tsx", ".js", ".mjs", ".cjs", ".json"})
WEB_SKIP_DIRS = frozenset({"node_modules", ".next", "out", ".turbo"})


class CheckItem(BaseModel):
    """Single deterministic check result within a security gate."""

    name: str
    passed: bool
    severity: Literal["error", "warning"] = "error"
    detail: str


class GateResult(BaseModel):
    """Aggregated outcome for one security gate (G1–G8)."""

    gate_id: Literal["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
    title: str
    owasp_ref: str
    passed: bool
    elapsed_ms: float
    checks: list[CheckItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SecurityAuditReport(BaseModel):
    """Complete pre-deployment security audit report (TASK-SEC-03)."""

    task_id: str = "TASK-SEC-03"
    mode: Literal["preflight", "strict-prod", "live"]
    audited_at_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    passed: bool
    gates_passed: int
    gates_total: int = 8
    elapsed_ms: float
    files_scanned: int
    live_base_url: str | None = None
    gates: list[GateResult] = Field(default_factory=list)

    def to_console_summary(self) -> str:
        """Render human-readable summary without ever printing secret values."""
        lines = [
            "=" * 88,
            f"TASK-SEC-03 PRE-DEPLOYMENT SECURITY GATE AUDIT | Mode: {self.mode}",
            f"Status: {'PASSED' if self.passed else 'FAILED'} ({self.gates_passed}/{self.gates_total} gates) | "
            f"Files Scanned: {self.files_scanned} | Elapsed: {self.elapsed_ms:.2f} ms",
        ]
        if self.live_base_url:
            lines.append(f"Live Target URL: {self.live_base_url}")
        lines.append("-" * 88)
        for gate in self.gates:
            status_tag = "PASS" if gate.passed else "FAIL"
            ok_checks = sum(1 for c in gate.checks if c.passed)
            lines.append(
                f"[{status_tag}] {gate.gate_id} | {gate.title} ({gate.owasp_ref}) | "
                f"{ok_checks}/{len(gate.checks)} checks | {gate.elapsed_ms:.2f} ms"
            )
            for chk in gate.checks:
                if not chk.passed:
                    lines.append(f"       [FAIL] {chk.name}: {chk.detail}")
            for warn in gate.warnings:
                lines.append(f"       [WARN] {warn}")
        lines.append("=" * 88)
        return "\n".join(lines)


def load_config_from_env_file(env_file: Path) -> AppConfig:
    """Parse a dotenv candidate file into an isolated AppConfig without OS env shadowing."""
    if not env_file.exists():
        raise FileNotFoundError(f"Environment file not found: {env_file}")

    valid_fields = set(AppConfig.model_fields.keys())
    parsed: dict[str, Any] = {}
    for raw_line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key_clean = key.strip().lower()
        val_clean = val.strip()
        if len(val_clean) >= 2 and (
            (val_clean.startswith('"') and val_clean.endswith('"'))
            or (val_clean.startswith("'") and val_clean.endswith("'"))
        ):
            val_clean = val_clean[1:-1]
        if key_clean in valid_fields:
            parsed[key_clean] = val_clean

    return AppConfig(_env_file=None, **parsed)


def _collect_dependant_callables(dependant: Any) -> set[Any]:
    """Recursively collect FastAPI dependency callables attached to a route."""
    calls: set[Any] = set()
    if dependant is None:
        return calls
    if getattr(dependant, "call", None) is not None:
        calls.add(dependant.call)
    for sub in getattr(dependant, "dependencies", ()) or ():
        calls.update(_collect_dependant_callables(sub))
    return calls


def _iter_api_routes(routes: Any, prefix: str = "") -> list[tuple[str, APIRoute]]:
    """Recursively collect (full_path, APIRoute) pairs across FastAPI routers and _IncludedRouter nodes."""
    collected: list[tuple[str, APIRoute]] = []
    for item in routes or ():
        if isinstance(item, APIRoute):
            collected.append((f"{prefix}{item.path}", item))
        elif hasattr(item, "original_router"):
            inc_prefix = getattr(getattr(item, "include_context", None), "prefix", "") or ""
            collected.extend(_iter_api_routes(item.original_router.routes, f"{prefix}{inc_prefix}"))
        elif hasattr(item, "routes"):
            sub_prefix = getattr(item, "prefix", "") or ""
            collected.extend(_iter_api_routes(item.routes, f"{prefix}{sub_prefix}"))
    return collected


def _find_api_route(path: str, method: str) -> APIRoute | None:
    """Find matching APIRoute on the live FastAPI app by full path and HTTP method."""
    target_method = method.upper()
    for full_path, route in _iter_api_routes(live_app.routes):
        if full_path == path and target_method in (route.methods or set()):
            return route
    return None


def _iter_filtered_files(root_dir: Path, suffixes: frozenset[str], skip_dirs: frozenset[str]) -> list[Path]:
    """Recursively list files with given suffixes while pruning skipped directories before descending."""
    if not root_dir.exists():
        return []
    collected: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        base = Path(dirpath)
        for fname in filenames:
            p = base / fname
            if p.suffix.lower() in suffixes:
                collected.append(p)
    return sorted(collected)


def _audit_g1_secret_isolation(repo_root: Path) -> tuple[GateResult, int]:
    """G1: Verify zero sensitive NEXT_PUBLIC_* vars, .gitignore rules, git history, and hardcoded keys."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []
    warnings: list[str] = []

    web_dir = repo_root / "apps" / "web"
    web_files = _iter_filtered_files(web_dir, WEB_SCAN_SUFFIXES, WEB_SKIP_DIRS)
    env_candidates = [
        p
        for p in [
            repo_root / ".env.example",
            repo_root / "docker-compose.yml",
            *(sorted(web_dir.glob(".env*")) if web_dir.exists() else []),
        ]
        if p.is_file()
    ]
    next_public_scan_files = [*web_files, *env_candidates]

    disallowed_vars: list[str] = []
    discovered_allowed: set[str] = set()
    for fpath in next_public_scan_files:
        text = fpath.read_text(encoding="utf-8", errors="replace")
        for match in NEXT_PUBLIC_VAR_RE.findall(text):
            is_sensitive = any(kw in match for kw in SENSITIVE_NEXT_PUBLIC_KEYWORDS)
            if is_sensitive or match not in ALLOWED_NEXT_PUBLIC_VARS:
                rel = fpath.relative_to(repo_root).as_posix()
                disallowed_vars.append(f"{match} ({rel})")
            else:
                discovered_allowed.add(match)

    checks.append(
        CheckItem(
            name="next_public_variable_allowlist",
            passed=len(disallowed_vars) == 0,
            detail=(
                f"Only safe NEXT_PUBLIC_* variables found: {sorted(discovered_allowed)}"
                if not disallowed_vars
                else f"Sensitive or unapproved NEXT_PUBLIC_* variables detected: {sorted(set(disallowed_vars))}"
            ),
        )
    )

    src_py_files = _iter_filtered_files(repo_root / "src" / "acdp", frozenset({".py"}), frozenset({"__pycache__"}))
    secret_scan_files = [*web_files, *src_py_files]
    secret_hits: list[str] = []
    for fpath in secret_scan_files:
        rel = fpath.relative_to(repo_root).as_posix()
        for line_no, line_text in enumerate(
            fpath.read_text(encoding="utf-8", errors="replace").splitlines(),
            start=1,
        ):
            for rule_name, pattern in HIGH_CONFIDENCE_SECRET_PATTERNS:
                if pattern.search(line_text):
                    secret_hits.append(f"{rel}:{line_no} [{rule_name}]")

    checks.append(
        CheckItem(
            name="hardcoded_secret_scan",
            passed=len(secret_hits) == 0,
            detail=(
                f"0 hardcoded high-confidence secrets across {len(secret_scan_files)} source files"
                if not secret_hits
                else f"Hardcoded secret patterns found at: {', '.join(secret_hits)}"
            ),
        )
    )

    gitignore_path = repo_root / ".gitignore"
    gitignore_lines = (
        {line.strip() for line in gitignore_path.read_text(encoding="utf-8", errors="replace").splitlines()}
        if gitignore_path.exists()
        else set()
    )
    has_env_ignore = ".env" in gitignore_lines or ".env*" in gitignore_lines
    has_local_ignore = ".env.local" in gitignore_lines or ".env*" in gitignore_lines
    has_key_ignore = "*.pem" in gitignore_lines and "*.key" in gitignore_lines
    gitignore_ok = has_env_ignore and has_local_ignore and has_key_ignore
    checks.append(
        CheckItem(
            name="gitignore_secret_rules",
            passed=gitignore_ok,
            detail=(
                ".gitignore blocks .env, .env.local, *.pem, and *.key"
                if gitignore_ok
                else f"Missing .gitignore secret patterns (env={has_env_ignore}, local={has_local_ignore}, keys={has_key_ignore})"
            ),
        )
    )

    tracked_secret_files: list[str] = []
    if (repo_root / ".git").exists():
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode == 0:
            for tracked in proc.stdout.splitlines():
                norm = tracked.strip().replace("\\", "/")
                if norm and TRACKED_SECRET_FILE_RE.search(norm):
                    tracked_secret_files.append(norm)
        else:
            warnings.append("Unable to inspect git ls-files; skipped tracked file verification.")
    else:
        warnings.append("No .git directory found in target root; skipped git ls-files check.")

    checks.append(
        CheckItem(
            name="git_tracked_secret_files",
            passed=len(tracked_secret_files) == 0,
            detail=(
                "0 secret/env/key files tracked in Git index"
                if not tracked_secret_files
                else f"Tracked secret files found in Git: {tracked_secret_files}"
            ),
        )
    )

    unique_scanned = len(set(next_public_scan_files) | set(secret_scan_files) | ({gitignore_path} if gitignore_path.exists() else set()))
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return (
        GateResult(
            gate_id="G1",
            title="Secret Isolation & NEXT_PUBLIC_ Boundary",
            owasp_ref="OWASP A02/A04:2025",
            passed=all(c.passed for c in checks),
            elapsed_ms=elapsed_ms,
            checks=checks,
            warnings=warnings,
        ),
        unique_scanned,
    )


def _audit_g2_jwt_and_cookie(target_cfg: AppConfig, strict_prod: bool) -> GateResult:
    """G2: Verify Fail-Fast JWT validation, production secret strength, and Secure cookie flags."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []
    warnings: list[str] = []

    fail_fast_ok = False
    try:
        rejected_default = False
        try:
            AppConfig(_env_file=None, environment="production", jwt_secret_key=DEFAULT_DEV_JWT_SECRET).validate_production_security()
        except RuntimeError:
            rejected_default = True

        rejected_short = False
        try:
            AppConfig(_env_file=None, environment="production", jwt_secret_key="short-secret-123").validate_production_security()
        except RuntimeError:
            rejected_short = True

        accepted_strong = False
        try:
            AppConfig(_env_file=None, environment="production", jwt_secret_key="a" * 48).validate_production_security()
            accepted_strong = True
        except RuntimeError:
            accepted_strong = False

        fail_fast_ok = rejected_default and rejected_short and accepted_strong
    except Exception as exc:
        fail_fast_ok = False
        warnings.append(f"Fail-fast check raised unexpected error: {exc}")

    checks.append(
        CheckItem(
            name="fail_fast_jwt_guard_proof",
            passed=fail_fast_ok,
            detail=(
                "AppConfig.validate_production_security() rejects default/short JWT secrets and accepts >=32-char secrets"
                if fail_fast_ok
                else "AppConfig.validate_production_security() failed fail-fast behavioral proof"
            ),
        )
    )

    cookie_ok = False
    prev_auth_env = auth_router.settings.environment
    try:
        auth_router.settings.environment = "production"
        dummy_resp = Response()
        auth_router._set_refresh_cookie(dummy_resp, "audit-refresh-token-value")
        cookie_hdr = dummy_resp.headers.get("set-cookie", "").lower()
        cookie_ok = all(
            token in cookie_hdr
            for token in ("httponly", "samesite=lax", "secure", "path=/api/v1/auth")
        )
    finally:
        auth_router.settings.environment = prev_auth_env

    checks.append(
        CheckItem(
            name="refresh_cookie_hardening",
            passed=cookie_ok,
            detail=(
                "Refresh token cookie enforces HttpOnly, SameSite=Lax, Secure, Path=/api/v1/auth in production"
                if cookie_ok
                else "Refresh token cookie missing required security attributes in production mode"
            ),
        )
    )

    secret_len = len((target_cfg.jwt_secret_key or "").strip())
    secret_strong = True
    try:
        AppConfig(
            _env_file=None,
            environment="production",
            jwt_secret_key=target_cfg.jwt_secret_key,
        ).validate_production_security()
    except RuntimeError:
        secret_strong = False

    if strict_prod or target_cfg.is_production:
        env_ok = target_cfg.is_production and secret_strong
        checks.append(
            CheckItem(
                name="production_jwt_and_environment",
                passed=env_ok,
                detail=(
                    f"ENVIRONMENT=production and JWT_SECRET_KEY strength verified (length={secret_len})"
                    if env_ok
                    else f"Production requirement failed (environment={target_cfg.environment!r}, jwt_strong={secret_strong}, length={secret_len})"
                ),
            )
        )
    else:
        if not secret_strong:
            warnings.append(
                f"Local dev JWT_SECRET_KEY is not production-grade (length={secret_len}); set >=32-byte random secret on Cloud."
            )
        checks.append(
            CheckItem(
                name="target_jwt_preflight_check",
                passed=True,
                detail=f"Preflight mode (environment={target_cfg.environment!r}, jwt_strong={secret_strong}, length={secret_len})",
            )
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateResult(
        gate_id="G2",
        title="Fail-Fast JWT & Cookie Hardening",
        owasp_ref="OWASP A04:2025",
        passed=all(c.passed for c in checks),
        elapsed_ms=elapsed_ms,
        checks=checks,
        warnings=warnings,
    )


async def _probe_asgi_g3() -> tuple[bool, str]:
    """Run zero-DB ASGI checks verifying /rag/chat and /rag/query reject anonymous/invalid JWT with 401."""
    async with AsyncClient(transport=ASGITransport(app=live_app), base_url="http://audit.local") as client:
        r1 = await client.post("/api/v1/rag/chat", json={"message": "audit probe"})
        r2 = await client.post(
            "/api/v1/rag/chat",
            json={"message": "audit probe"},
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        r3 = await client.post("/api/v1/rag/query", json={"message": "audit probe"})
    statuses = {"chat_anon": r1.status_code, "chat_bad_jwt": r2.status_code, "query_anon": r3.status_code}
    ok = r1.status_code == 401 and r2.status_code == 401 and r3.status_code == 401
    return ok, f"ASGI 401 probe statuses={statuses}"


def _audit_g3_rag_auth(
    repo_root: Path,
    base_url: str | None,
    client: httpx.Client | None,
) -> GateResult:
    """G3: Verify Auth-Only RAG Gate on API routes, ASGI runtime, UI, and optional live URL."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []

    route_ok = True
    missing_deps: list[str] = []
    for path in ("/api/v1/rag/chat", "/api/v1/rag/query"):
        route = _find_api_route(path, "POST")
        if route is None:
            route_ok = False
            missing_deps.append(f"missing route POST {path}")
            continue
        calls = _collect_dependant_callables(route.dependant)
        if get_current_user not in calls:
            route_ok = False
            missing_deps.append(f"{path} missing get_current_user")
        if enforce_ai_rate_limit not in calls:
            route_ok = False
            missing_deps.append(f"{path} missing enforce_ai_rate_limit")

    checks.append(
        CheckItem(
            name="rag_route_dependency_introspection",
            passed=route_ok,
            detail=(
                "POST /api/v1/rag/chat and /query require get_current_user + enforce_ai_rate_limit"
                if route_ok
                else "; ".join(missing_deps)
            ),
        )
    )

    asgi_ok, asgi_detail = asyncio.run(_probe_asgi_g3())
    checks.append(CheckItem(name="rag_asgi_401_probe", passed=asgi_ok, detail=asgi_detail))

    copilot_path = repo_root / "apps" / "web" / "components" / "copilot" / "CopilotWorkspace.tsx"
    ui_ok = False
    if copilot_path.exists():
        txt = copilot_path.read_text(encoding="utf-8", errors="replace")
        ui_ok = all(tok in txt for tok in ("useAuth", "/login", "401", "429"))
    checks.append(
        CheckItem(
            name="copilot_ui_auth_gate",
            passed=ui_ok,
            detail=(
                "CopilotWorkspace.tsx enforces login gate and handles 401/429"
                if ui_ok
                else "CopilotWorkspace.tsx missing auth gate or 401/429 handling"
            ),
        )
    )

    if base_url and client is not None:
        resp = client.post(f"{base_url}/api/v1/rag/chat", json={"message": "security audit probe"})
        live_ok = resp.status_code == 401
        checks.append(
            CheckItem(
                name="live_rag_chat_401",
                passed=live_ok,
                detail=f"POST {base_url}/api/v1/rag/chat without JWT returned HTTP {resp.status_code}",
            )
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateResult(
        gate_id="G3",
        title="Auth-Only RAG Gate",
        owasp_ref="OWASP A01:2025",
        passed=all(c.passed for c in checks),
        elapsed_ms=elapsed_ms,
        checks=checks,
    )


async def _probe_asgi_g4_429(auth_limit: int, public_limit: int) -> tuple[bool, str]:
    """Trigger real HTTP 429 via SecurityHardeningMiddleware without touching Postgres or DuckDB."""
    isolated = MultiTierRateLimiter()
    probe_ip = "198.51.100.250"
    prev_limiter = security_mod.rate_limiter
    prev_rl_enabled = security_mod.settings.rate_limit_enabled
    try:
        security_mod.settings.rate_limit_enabled = True
        security_mod.rate_limiter = isolated
        for _ in range(auth_limit):
            isolated.check_auth_limit(probe_ip)
        for _ in range(public_limit):
            isolated.check_public_limit(probe_ip)

        async with AsyncClient(transport=ASGITransport(app=live_app), base_url="http://audit.local") as client:
            auth_resp = await client.post(
                "/api/v1/auth/login",
                json={"email": "audit@hcmute.edu.vn", "password": "invalid"},
                headers={"X-Forwarded-For": probe_ip},
            )
            pub_resp = await client.get(
                "/api/v1/competitions",
                headers={"X-Forwarded-For": probe_ip},
            )
        auth_ok = (
            auth_resp.status_code == 429
            and int(auth_resp.headers.get("Retry-After", "0")) >= 1
            and auth_resp.headers.get("X-RateLimit-Tier") == "auth_ip_minute"
        )
        pub_ok = (
            pub_resp.status_code == 429
            and int(pub_resp.headers.get("Retry-After", "0")) >= 1
            and pub_resp.headers.get("X-RateLimit-Tier") == "public_ip_minute"
        )
        return (
            auth_ok and pub_ok,
            f"ASGI 429 middleware probe auth={auth_resp.status_code} ({auth_resp.headers.get('X-RateLimit-Tier')}), "
            f"public={pub_resp.status_code} ({pub_resp.headers.get('X-RateLimit-Tier')})",
        )
    finally:
        security_mod.rate_limiter = prev_limiter
        security_mod.settings.rate_limit_enabled = prev_rl_enabled


def _audit_g4_rate_limiting(
    target_cfg: AppConfig,
    base_url: str | None,
    probe_rate_limit: bool,
    client: httpx.Client | None,
) -> GateResult:
    """G4: Verify Multi-Tier Rate Limiting ceilings, 5 bucket transitions, HTTP 429 middleware, and max_output_tokens."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []

    cfg_ok = (
        target_cfg.rate_limit_enabled is True
        and 1 <= target_cfg.rate_limit_ai_per_minute <= 5
        and 1 <= target_cfg.rate_limit_ai_per_day <= 30
        and 1 <= target_cfg.rate_limit_ai_global_rpm <= 15
        and 1 <= target_cfg.rate_limit_auth_per_minute <= 10
        and 1 <= target_cfg.rate_limit_public_per_minute <= 60
        and 64 <= target_cfg.rag_max_output_tokens <= 600
    )
    checks.append(
        CheckItem(
            name="rate_limit_and_token_cap_config",
            passed=cfg_ok,
            detail=(
                f"enabled={target_cfg.rate_limit_enabled}, ai={target_cfg.rate_limit_ai_per_minute}/m|"
                f"{target_cfg.rate_limit_ai_per_day}/d|global={target_cfg.rate_limit_ai_global_rpm}RPM, "
                f"auth={target_cfg.rate_limit_auth_per_minute}/m, public={target_cfg.rate_limit_public_per_minute}/m, "
                f"max_output_tokens={target_cfg.rag_max_output_tokens}"
            ),
        )
    )

    bucket_ok = False
    prev_cfg = (
        security_mod.settings.rate_limit_enabled,
        security_mod.settings.rate_limit_ai_per_minute,
        security_mod.settings.rate_limit_ai_per_day,
        security_mod.settings.rate_limit_ai_global_rpm,
        security_mod.settings.rate_limit_auth_per_minute,
        security_mod.settings.rate_limit_public_per_minute,
    )
    try:
        security_mod.settings.rate_limit_enabled = True
        security_mod.settings.rate_limit_ai_per_minute = 5
        security_mod.settings.rate_limit_ai_per_day = 30
        security_mod.settings.rate_limit_ai_global_rpm = 10
        security_mod.settings.rate_limit_auth_per_minute = 10
        security_mod.settings.rate_limit_public_per_minute = 60

        lim_ai = MultiTierRateLimiter()
        ai_min_ok = all(lim_ai.check_ai_limit("u1").allowed for _ in range(5))
        ai_min_block = lim_ai.check_ai_limit("u1")
        ai_glob_ok = all(lim_ai.check_ai_limit("u2").allowed for _ in range(5))
        ai_glob_block = lim_ai.check_ai_limit("u3")

        security_mod.settings.rate_limit_ai_per_minute = 100
        security_mod.settings.rate_limit_ai_global_rpm = 100
        lim_day = MultiTierRateLimiter()
        ai_day_ok = all(lim_day.check_ai_limit("u_day").allowed for _ in range(30))
        ai_day_block = lim_day.check_ai_limit("u_day")

        lim_ip = MultiTierRateLimiter()
        auth_ok = all(lim_ip.check_auth_limit("198.51.100.10").allowed for _ in range(10))
        auth_block = lim_ip.check_auth_limit("198.51.100.10")
        pub_ok = all(lim_ip.check_public_limit("198.51.100.11").allowed for _ in range(60))
        pub_block = lim_ip.check_public_limit("198.51.100.11")

        bucket_ok = (
            ai_min_ok
            and not ai_min_block.allowed
            and ai_min_block.tier == "ai_user_minute"
            and ai_glob_ok
            and not ai_glob_block.allowed
            and ai_glob_block.tier == "ai_global_rpm"
            and ai_day_ok
            and not ai_day_block.allowed
            and ai_day_block.tier == "ai_user_day"
            and auth_ok
            and not auth_block.allowed
            and auth_block.tier == "auth_ip_minute"
            and pub_ok
            and not pub_block.allowed
            and pub_block.tier == "public_ip_minute"
        )
    finally:
        (
            security_mod.settings.rate_limit_enabled,
            security_mod.settings.rate_limit_ai_per_minute,
            security_mod.settings.rate_limit_ai_per_day,
            security_mod.settings.rate_limit_ai_global_rpm,
            security_mod.settings.rate_limit_auth_per_minute,
            security_mod.settings.rate_limit_public_per_minute,
        ) = prev_cfg

    checks.append(
        CheckItem(
            name="multi_tier_bucket_transitions",
            passed=bucket_ok,
            detail="Verified all 5 sliding-window buckets (ai_user_minute, ai_user_day, ai_global_rpm, auth_ip_minute, public_ip_minute)",
        )
    )

    asgi_429_ok, asgi_429_detail = asyncio.run(
        _probe_asgi_g4_429(
            auth_limit=security_mod.settings.rate_limit_auth_per_minute,
            public_limit=security_mod.settings.rate_limit_public_per_minute,
        )
    )
    checks.append(CheckItem(name="middleware_http_429_probe", passed=asgi_429_ok, detail=asgi_429_detail))

    if base_url and probe_rate_limit and client is not None:
        hit_429 = False
        attempts = target_cfg.rate_limit_auth_per_minute + 2
        for _ in range(attempts):
            r = client.post(
                f"{base_url}/api/v1/auth/login",
                json={"email": "sec03-probe@invalid.local", "password": "wrong-password"},
            )
            if r.status_code == 429 and int(r.headers.get("Retry-After", "0")) >= 1:
                hit_429 = True
                break
        checks.append(
            CheckItem(
                name="live_auth_rate_limit_429",
                passed=hit_429,
                detail=(
                    f"Live {base_url}/api/v1/auth/login returned HTTP 429 with Retry-After"
                    if hit_429
                    else f"Did not observe HTTP 429 within {attempts} probes on {base_url}/api/v1/auth/login"
                ),
            )
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateResult(
        gate_id="G4",
        title="Multi-Tier Rate Limiting & Token Cap",
        owasp_ref="OWASP A06/A07 & LLM10:2025",
        passed=all(c.passed for c in checks),
        elapsed_ms=elapsed_ms,
        checks=checks,
    )


async def _probe_asgi_g5() -> tuple[bool, str, bool, str]:
    """Verify /docs, /redoc, /openapi.json return 404 in production and admin docs require auth (401)."""
    prev_env = security_mod.settings.environment
    try:
        security_mod.settings.environment = "production"
        async with AsyncClient(transport=ASGITransport(app=live_app), base_url="http://audit.local") as client:
            hidden_statuses: dict[str, int] = {}
            headers_ok = True
            for p in ("/docs", "/docs/", "/redoc", "/openapi.json"):
                resp = await client.get(p)
                hidden_statuses[p] = resp.status_code
                if (
                    resp.status_code != 404
                    or resp.headers.get("X-Content-Type-Options") != "nosniff"
                    or not resp.headers.get("Strict-Transport-Security", "").startswith("max-age=63072000")
                ):
                    headers_ok = False
            adm_docs = await client.get("/api/v1/admin/docs")
            adm_openapi = await client.get("/api/v1/admin/openapi.json")
        public_ok = headers_ok and all(code == 404 for code in hidden_statuses.values())
        admin_anon_ok = adm_docs.status_code == 401 and adm_openapi.status_code == 401
        return (
            public_ok,
            f"Production hidden docs probe statuses={hidden_statuses}",
            admin_anon_ok,
            f"Admin docs anon statuses={{docs:{adm_docs.status_code}, openapi:{adm_openapi.status_code}}}",
        )
    finally:
        security_mod.settings.environment = prev_env


def _audit_g5_hidden_docs(base_url: str | None, client: httpx.Client | None) -> GateResult:
    """G5: Verify public /docs, /redoc, /openapi.json return 404 in production and admin docs are protected."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []

    public_ok, public_detail, admin_anon_ok, admin_anon_detail = asyncio.run(_probe_asgi_g5())
    checks.append(CheckItem(name="public_docs_hidden_404", passed=public_ok, detail=public_detail))

    route_ok = True
    for path in ("/api/v1/admin/docs", "/api/v1/admin/openapi.json"):
        route = _find_api_route(path, "GET")
        if route is None or route.include_in_schema is not False:
            route_ok = False
            continue
        if require_admin not in _collect_dependant_callables(route.dependant):
            route_ok = False

    checks.append(
        CheckItem(
            name="admin_docs_protected_schema_hidden",
            passed=route_ok and admin_anon_ok,
            detail=f"include_in_schema=False + require_admin={route_ok}; {admin_anon_detail}",
        )
    )

    if base_url and client is not None:
        live_statuses = {p: client.get(f"{base_url}{p}").status_code for p in ("/docs", "/redoc", "/openapi.json")}
        live_ok = all(code == 404 for code in live_statuses.values())
        checks.append(
            CheckItem(
                name="live_public_docs_404",
                passed=live_ok,
                detail=f"Live {base_url} hidden paths returned {live_statuses}",
            )
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateResult(
        gate_id="G5",
        title="Hidden Public Docs & Protected Admin Docs",
        owasp_ref="OWASP A02:2025",
        passed=all(c.passed for c in checks),
        elapsed_ms=elapsed_ms,
        checks=checks,
    )


async def _probe_asgi_g6() -> tuple[bool, str]:
    """Verify anonymous requests to /api/v1/admin/* return 401 before DB queries."""
    async with AsyncClient(transport=ASGITransport(app=live_app), base_url="http://audit.local") as client:
        r_tel = await client.get("/api/v1/admin/telemetry")
        r_usr = await client.get("/api/v1/admin/users")
        r_ref = await client.post("/api/v1/admin/cache/refresh", json={"target": "all"})
    statuses = {"telemetry": r_tel.status_code, "users": r_usr.status_code, "cache_refresh": r_ref.status_code}
    ok = all(code == 401 for code in statuses.values())
    return ok, f"Admin anonymous ASGI probe statuses={statuses}"


def _audit_g6_admin_rbac(
    repo_root: Path,
    target_cfg: AppConfig,
    strict_prod: bool,
    base_url: str | None,
    client: httpx.Client | None,
) -> GateResult:
    """G6: Verify 100% of /api/v1/admin/* routes enforce require_admin, UI guard, and ADMIN_EMAILS."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []
    warnings: list[str] = []

    admin_routes = [
        (full_path, r)
        for full_path, r in _iter_api_routes(live_app.routes)
        if full_path.startswith("/api/v1/admin")
    ]
    unprotected = [
        full_path
        for full_path, r in admin_routes
        if require_admin not in _collect_dependant_callables(r.dependant)
    ]
    routes_ok = len(admin_routes) >= 6 and len(unprotected) == 0
    checks.append(
        CheckItem(
            name="admin_routes_require_admin_coverage",
            passed=routes_ok,
            detail=(
                f"All {len(admin_routes)} /api/v1/admin/* routes enforce require_admin"
                if routes_ok
                else f"Admin routes missing require_admin (count={len(admin_routes)}, unprotected={unprotected})"
            ),
        )
    )

    asgi_ok, asgi_detail = asyncio.run(_probe_asgi_g6())
    checks.append(CheckItem(name="admin_asgi_401_probe", passed=asgi_ok, detail=asgi_detail))

    admin_page = repo_root / "apps" / "web" / "app" / "admin" / "page.tsx"
    ui_ok = False
    if admin_page.exists():
        txt = admin_page.read_text(encoding="utf-8", errors="replace")
        ui_ok = 'user?.role !== "admin"' in txt
    checks.append(
        CheckItem(
            name="admin_ui_role_guard",
            passed=ui_ok,
            detail=(
                "apps/web/app/admin/page.tsx enforces user?.role !== 'admin' guard"
                if ui_ok
                else "apps/web/app/admin/page.tsx missing admin role guard"
            ),
        )
    )

    admins = target_cfg.get_admin_emails()
    if strict_prod:
        checks.append(
            CheckItem(
                name="admin_emails_configured",
                passed=len(admins) > 0,
                detail=(
                    f"ADMIN_EMAILS configured ({len(admins)} account(s))"
                    if admins
                    else "ADMIN_EMAILS is empty; production deployment requires at least one admin email"
                ),
            )
        )
    else:
        if not admins:
            warnings.append("ADMIN_EMAILS is empty in local config; set ADMIN_EMAILS before production deploy.")
        checks.append(
            CheckItem(
                name="admin_emails_preflight",
                passed=True,
                detail=f"Preflight ADMIN_EMAILS count={len(admins)}",
            )
        )

    if base_url and client is not None:
        resp = client.get(f"{base_url}/api/v1/admin/telemetry")
        checks.append(
            CheckItem(
                name="live_admin_telemetry_401",
                passed=resp.status_code == 401,
                detail=f"GET {base_url}/api/v1/admin/telemetry without JWT returned HTTP {resp.status_code}",
            )
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateResult(
        gate_id="G6",
        title="Admin RBAC & Kill-Switch",
        owasp_ref="OWASP A01:2025",
        passed=all(c.passed for c in checks),
        elapsed_ms=elapsed_ms,
        checks=checks,
        warnings=warnings,
    )


async def _probe_asgi_g7() -> tuple[bool, str, bool, str]:
    """Verify OWASP security headers and HTTP 500 exception masking in production mode."""
    prev_env = security_mod.settings.environment
    try:
        security_mod.settings.environment = "production"
        async with AsyncClient(transport=ASGITransport(app=live_app), base_url="http://audit.local") as client:
            hdr_resp = await client.get("/docs")

        required_headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "X-XSS-Protection": "0",
        }
        headers_ok = (
            all(hdr_resp.headers.get(k) == v for k, v in required_headers.items())
            and "geolocation=()" in hdr_resp.headers.get("Permissions-Policy", "")
            and "frame-ancestors 'none'" in hdr_resp.headers.get("Content-Security-Policy", "")
            and hdr_resp.headers.get("Strict-Transport-Security", "").startswith("max-age=63072000")
        )

        test_app = FastAPI()
        register_security_exception_handlers(test_app)
        test_app.add_middleware(SecurityHardeningMiddleware)

        @test_app.get("/api/v1/audit-boom")
        async def _boom() -> dict[str, str]:
            raise RuntimeError("DB_PASSWORD=audit_secret_sentinel_do_not_leak")

        async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://audit.local") as err_client:
            err_resp = await err_client.get("/api/v1/audit-boom")

        mask_ok = (
            err_resp.status_code == 500
            and err_resp.json() == {"detail": "Internal server error.", "error_code": "INTERNAL_SERVER_ERROR"}
            and "audit_secret_sentinel_do_not_leak" not in err_resp.text
            and "Traceback" not in err_resp.text
        )
        return (
            headers_ok,
            f"All 7 OWASP Security Headers verified on production ASGI response (ok={headers_ok})",
            mask_ok,
            f"HTTP 500 exception masking verified without leaking traceback/secrets (ok={mask_ok})",
        )
    finally:
        security_mod.settings.environment = prev_env


def _audit_g7_cors_headers_masking(
    repo_root: Path,
    target_cfg: AppConfig,
    strict_prod: bool,
    base_url: str | None,
    client: httpx.Client | None,
) -> GateResult:
    """G7: Verify strict CORS policy, OWASP Security Headers (API + Next.js), and HTTP 500 masking."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []

    origins = [o.strip() for o in (target_cfg.cors_origins or "").split(",") if o.strip()]
    has_wildcard = "*" in origins
    has_cors_mw = any(getattr(m, "cls", None) is CORSMiddleware for m in live_app.user_middleware)
    has_https_or_regex = any(o.startswith("https://") for o in origins) or bool((target_cfg.cors_origin_regex or "").strip())
    cors_ok = (not has_wildcard) and has_cors_mw and (has_https_or_regex if strict_prod else True)
    checks.append(
        CheckItem(
            name="strict_cors_configuration",
            passed=cors_ok,
            detail=(
                f"CORS middleware active, wildcard_absent={not has_wildcard}, https_or_regex={has_https_or_regex}"
            ),
        )
    )

    headers_ok, headers_detail, mask_ok, mask_detail = asyncio.run(_probe_asgi_g7())

    next_cfg_path = repo_root / "apps" / "web" / "next.config.ts"
    next_ok = False
    if next_cfg_path.exists():
        cfg_txt = next_cfg_path.read_text(encoding="utf-8", errors="replace")
        next_ok = all(
            tok in cfg_txt
            for tok in ("poweredByHeader: false", "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy")
        )
    checks.append(
        CheckItem(
            name="owasp_security_headers",
            passed=headers_ok and next_ok,
            detail=f"{headers_detail}; next.config.ts headers_ok={next_ok}",
        )
    )
    checks.append(CheckItem(name="http_500_exception_masking", passed=mask_ok, detail=mask_detail))

    if base_url and client is not None:
        resp = client.get(
            f"{base_url}/api/v1/health",
            headers={"Origin": "https://evil-audit-probe.invalid"},
        )
        acao = resp.headers.get("Access-Control-Allow-Origin", "")
        live_hdr_ok = (
            resp.status_code == 200
            and resp.headers.get("X-Content-Type-Options") == "nosniff"
            and resp.headers.get("X-Frame-Options") == "DENY"
            and bool(resp.headers.get("Referrer-Policy"))
            and bool(resp.headers.get("Content-Security-Policy"))
            and acao not in {"*", "https://evil-audit-probe.invalid"}
        )
        checks.append(
            CheckItem(
                name="live_headers_and_cors_rejection",
                passed=live_hdr_ok,
                detail=f"Live /api/v1/health status={resp.status_code}, ACAO={acao!r}",
            )
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateResult(
        gate_id="G7",
        title="Strict CORS, Security Headers & 500 Masking",
        owasp_ref="OWASP A02/A10:2025",
        passed=all(c.passed for c in checks),
        elapsed_ms=elapsed_ms,
        checks=checks,
    )


def _audit_g8_free_tier_cap(repo_root: Path, target_cfg: AppConfig) -> GateResult:
    """G8: Verify $0 Free-Tier hard-caps across LLM fallback chain, R2 TLS, caches, and Dockerfile."""
    t0 = time.perf_counter()
    checks: list[CheckItem] = []
    warnings: list[str] = []

    chat_model = target_cfg.get_chat_model()
    raw_or_model = (target_cfg.openrouter_chat_model or "").strip()
    chain = target_cfg.get_llm_fallback_chain()
    or_items = [item for item in chain if item.get("provider") == "openrouter"]

    gemini_free = "flash" in chat_model.lower()
    openrouter_free = (not raw_or_model or raw_or_model.endswith(":free")) and all(
        item.get("model", "").endswith(":free") for item in or_items
    )
    embed_free = target_cfg.get_embedding_model() == "@cf/baai/bge-m3"

    checks.append(
        CheckItem(
            name="free_tier_llm_and_embedding_models",
            passed=gemini_free and openrouter_free and embed_free,
            detail=(
                f"chat={chat_model}, openrouter_raw={raw_or_model or 'unset'}, "
                f"embedding={target_cfg.get_embedding_model()}"
            ),
        )
    )

    storage_cache_ok = (
        target_cfg.bronze_storage_backend == "cloudflare_r2"
        and target_cfg.aws_allow_http is False
        and target_cfg.rag_cache_enabled is True
        and target_cfg.gold_mart_cache_enabled is True
        and target_cfg.rag_max_output_tokens <= 600
    )
    checks.append(
        CheckItem(
            name="r2_tls_cache_and_token_cost_guardrails",
            passed=storage_cache_ok,
            detail=(
                f"backend={target_cfg.bronze_storage_backend}, aws_allow_http={target_cfg.aws_allow_http}, "
                f"rag_cache={target_cfg.rag_cache_enabled}, gold_cache={target_cfg.gold_mart_cache_enabled}, "
                f"max_tokens={target_cfg.rag_max_output_tokens}"
            ),
        )
    )

    dockerfile_path = repo_root / "Dockerfile.api"
    docker_ok = False
    if dockerfile_path.exists():
        d_txt = dockerfile_path.read_text(encoding="utf-8", errors="replace")
        docker_ok = all(
            tok in d_txt for tok in ("USER appuser", "DUCKDB_MEMORY_LIMIT=256MB", "--workers 1")
        )
    checks.append(
        CheckItem(
            name="container_non_root_and_ram_cap",
            passed=docker_ok,
            detail=(
                "Dockerfile.api enforces USER appuser, DUCKDB_MEMORY_LIMIT=256MB, and --workers 1"
                if docker_ok
                else "Dockerfile.api missing non-root user or 256MB / 1-worker guardrail"
            ),
        )
    )

    if (target_cfg.openai_api_key or "").strip():
        warnings.append(
            "OPENAI_API_KEY is populated in config though unused by the $0 fallback chain; omit it from Cloud secrets."
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return GateResult(
        gate_id="G8",
        title="Free-Tier $0 Hard-Cap Guardrail",
        owasp_ref="OWASP LLM10:2025 ($0 Cap)",
        passed=all(c.passed for c in checks),
        elapsed_ms=elapsed_ms,
        checks=checks,
        warnings=warnings,
    )


def run_security_audit(
    *,
    repo_root: Path = REPO_ROOT,
    config: AppConfig | None = None,
    strict_prod: bool = False,
    base_url: str | None = None,
    probe_rate_limit: bool = False,
    http_client: httpx.Client | None = None,
) -> SecurityAuditReport:
    """Execute all 8 pre-deployment security gates (G1–G8) and return structured report."""
    t_total = time.perf_counter()
    target_cfg = config or settings
    normalized_url = base_url.rstrip("/") if base_url else None

    mode: Literal["preflight", "strict-prod", "live"] = (
        "live" if normalized_url else ("strict-prod" if strict_prod else "preflight")
    )

    owns_client = normalized_url is not None and http_client is None
    client = httpx.Client(timeout=15.0, follow_redirects=False) if owns_client else http_client
    sec_logger = logging.getLogger("acdp.api.middleware.security")
    prev_log_level = sec_logger.level
    sec_logger.setLevel(logging.CRITICAL)
    try:
        g1, files_scanned = _audit_g1_secret_isolation(repo_root)
        g2 = _audit_g2_jwt_and_cookie(target_cfg, strict_prod=strict_prod)
        g3 = _audit_g3_rag_auth(repo_root, normalized_url, client)
        g4 = _audit_g4_rate_limiting(target_cfg, normalized_url, probe_rate_limit, client)
        g5 = _audit_g5_hidden_docs(normalized_url, client)
        g6 = _audit_g6_admin_rbac(repo_root, target_cfg, strict_prod, normalized_url, client)
        g7 = _audit_g7_cors_headers_masking(repo_root, target_cfg, strict_prod, normalized_url, client)
        g8 = _audit_g8_free_tier_cap(repo_root, target_cfg)
    finally:
        sec_logger.setLevel(prev_log_level)
        if owns_client and client is not None:
            client.close()

    gates = [g1, g2, g3, g4, g5, g6, g7, g8]
    gates_passed = sum(1 for g in gates if g.passed)
    total_ms = round((time.perf_counter() - t_total) * 1000, 2)

    return SecurityAuditReport(
        mode=mode,
        passed=gates_passed == 8,
        gates_passed=gates_passed,
        gates_total=8,
        elapsed_ms=total_ms,
        files_scanned=files_scanned,
        live_base_url=normalized_url,
        gates=gates,
    )


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m acdp.v2.security_audit",
        description="TASK-SEC-03 Pre-Deployment Security Gate CLI (OWASP 2025/2026 & LLM10:2025 G1–G8)",
    )
    parser.add_argument(
        "--strict-prod",
        action="store_true",
        help="Require ENVIRONMENT=production, strong >=32-char JWT_SECRET_KEY, non-empty ADMIN_EMAILS, and HTTPS CORS.",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="Audit an explicit candidate .env file (e.g. .env.production) instead of active settings.",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=None,
        help="Optional deployed backend URL (HF Spaces / Render) for live HTTP verification.",
    )
    parser.add_argument(
        "--probe-rate-limit",
        action="store_true",
        help="When paired with --base-url, actively probe /api/v1/auth/login until HTTP 429 is returned.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional output path to save structured JSON audit report.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="print_json",
        help="Print structured JSON report to stdout instead of console summary table.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root directory to scan (defaults to project root).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning exit code 0 when all 8 gates pass, else 1."""
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    cfg = load_config_from_env_file(args.env_file.resolve()) if args.env_file else settings
    report = run_security_audit(
        repo_root=args.repo_root.resolve(),
        config=cfg,
        strict_prod=args.strict_prod,
        base_url=args.base_url,
        probe_rate_limit=args.probe_rate_limit,
    )

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(report.model_dump(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.print_json:
        print(json.dumps(report.model_dump(), ensure_ascii=False, indent=2))
    else:
        print(report.to_console_summary())

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
