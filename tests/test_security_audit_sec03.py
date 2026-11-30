"""Automated unit and negative-path verification tests for TASK-SEC-03 Security Audit CLI."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from acdp.config import DEFAULT_DEV_JWT_SECRET, AppConfig
from acdp.v2.security_audit import (
    REPO_ROOT,
    _audit_g1_secret_isolation,
    _audit_g2_jwt_and_cookie,
    _audit_g4_rate_limiting,
    _audit_g6_admin_rbac,
    _audit_g7_cors_headers_masking,
    _audit_g8_free_tier_cap,
    main,
    run_security_audit,
)


def _create_minimal_clean_repo(root: Path) -> None:
    """Create a minimal compliant repository tree for isolated G1/G3/G6/G7/G8 tests."""
    (root / "apps" / "web" / "app" / "admin").mkdir(parents=True, exist_ok=True)
    (root / "apps" / "web" / "components" / "copilot").mkdir(parents=True, exist_ok=True)
    (root / "apps" / "web" / "lib").mkdir(parents=True, exist_ok=True)
    (root / "src" / "acdp").mkdir(parents=True, exist_ok=True)

    (root / ".gitignore").write_text(".env\n.env.local\n*.pem\n*.key\n", encoding="utf-8")
    (root / ".env.example").write_text("NEXT_PUBLIC_API_URL=http://localhost:8000\n", encoding="utf-8")
    (root / "apps" / "web" / "lib" / "api-client.ts").write_text(
        "export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';\n",
        encoding="utf-8",
    )
    (root / "apps" / "web" / "components" / "copilot" / "CopilotWorkspace.tsx").write_text(
        "// useAuth /login 401 429\n",
        encoding="utf-8",
    )
    (root / "apps" / "web" / "app" / "admin" / "page.tsx").write_text(
        'if (user?.role !== "admin") return null;\n',
        encoding="utf-8",
    )
    (root / "apps" / "web" / "next.config.ts").write_text(
        "const cfg = { poweredByHeader: false, headers: ['X-Content-Type-Options', 'X-Frame-Options', 'Referrer-Policy'] };\n",
        encoding="utf-8",
    )
    (root / "Dockerfile.api").write_text(
        "ENV DUCKDB_MEMORY_LIMIT=256MB\nUSER appuser\nCMD ['uvicorn', '--workers 1']\n",
        encoding="utf-8",
    )


def test_sec03_full_preflight_audit_passes_on_repo() -> None:
    """Verify full 8-gate preflight audit passes on the live repository with exit code 0."""
    report = run_security_audit(repo_root=REPO_ROOT, strict_prod=False)
    assert report.passed is True
    assert report.gates_passed == 8
    assert report.gates_total == 8
    assert [g.gate_id for g in report.gates] == ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
    assert all(g.passed for g in report.gates)
    assert main([]) == 0


def test_g1_detects_next_public_secret_and_hardcoded_keys(tmp_path: Path) -> None:
    """Gate G1 must fail when NEXT_PUBLIC_* exposes secrets or source files hardcode API keys."""
    _create_minimal_clean_repo(tmp_path)
    secret_sentinel = "AIza" + "SyDummyHardcodedKeyForTesting1234567"
    (tmp_path / "apps" / "web" / "lib" / "bad.ts").write_text(
        f'const k = process.env.NEXT_PUBLIC_GEMINI_API_KEY;\nconst raw = "{secret_sentinel}";\n',
        encoding="utf-8",
    )

    g1, files_scanned = _audit_g1_secret_isolation(tmp_path)
    assert files_scanned >= 3
    assert g1.passed is False
    failed_names = {c.name for c in g1.checks if not c.passed}
    assert "next_public_variable_allowlist" in failed_names
    assert "hardcoded_secret_scan" in failed_names
    # Matched raw secret value must never appear in audit details
    assert secret_sentinel not in " ".join(c.detail for c in g1.checks)


def test_g1_detects_missing_gitignore_entries(tmp_path: Path) -> None:
    """Gate G1 must fail when .gitignore omits .env, .env.local, *.pem, or *.key."""
    _create_minimal_clean_repo(tmp_path)
    (tmp_path / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")

    g1, _ = _audit_g1_secret_isolation(tmp_path)
    assert g1.passed is False
    failed = {c.name for c in g1.checks if not c.passed}
    assert "gitignore_secret_rules" in failed


def test_g2_strict_prod_rejects_default_or_short_jwt_and_accepts_strong() -> None:
    """Gate G2 in --strict-prod must reject dev/short JWT secrets and accept >=32-char custom secret."""
    dev_env = AppConfig(_env_file=None, environment="development", jwt_secret_key="x" * 48)
    assert _audit_g2_jwt_and_cookie(dev_env, strict_prod=True).passed is False

    prod_default = AppConfig(_env_file=None, environment="production", jwt_secret_key=DEFAULT_DEV_JWT_SECRET)
    assert _audit_g2_jwt_and_cookie(prod_default, strict_prod=True).passed is False

    prod_short = AppConfig(_env_file=None, environment="production", jwt_secret_key="too-short")
    assert _audit_g2_jwt_and_cookie(prod_short, strict_prod=True).passed is False

    prod_strong = AppConfig(
        _env_file=None,
        environment="production",
        jwt_secret_key="9f8e7d6c5b4a3928172635445566778899aabbccddeeff0011",
    )
    assert _audit_g2_jwt_and_cookie(prod_strong, strict_prod=True).passed is True


def test_g4_detects_disabled_rate_limit_or_excessive_token_cap() -> None:
    """Gate G4 must fail if rate limiting is disabled or rag_max_output_tokens exceeds 600."""
    disabled_rl = AppConfig(_env_file=None, rate_limit_enabled=False)
    assert _audit_g4_rate_limiting(disabled_rl, None, False, None).passed is False

    high_tokens = AppConfig(_env_file=None, rate_limit_enabled=True, rag_max_output_tokens=1500)
    assert _audit_g4_rate_limiting(high_tokens, None, False, None).passed is False


def test_g6_strict_prod_requires_admin_emails() -> None:
    """Gate G6 in --strict-prod must fail if ADMIN_EMAILS is empty and pass when populated."""
    no_admin = AppConfig(_env_file=None, environment="production", admin_emails="")
    g6_fail = _audit_g6_admin_rbac(REPO_ROOT, no_admin, strict_prod=True, base_url=None, client=None)
    assert g6_fail.passed is False

    with_admin = AppConfig(_env_file=None, environment="production", admin_emails="hung@hcmute.edu.vn")
    g6_pass = _audit_g6_admin_rbac(REPO_ROOT, with_admin, strict_prod=True, base_url=None, client=None)
    assert g6_pass.passed is True


def test_g7_rejects_wildcard_cors_origin() -> None:
    """Gate G7 must fail if cors_origins contains wildcard '*'."""
    wildcard_cfg = AppConfig(_env_file=None, environment="production", cors_origins="*")
    g7 = _audit_g7_cors_headers_masking(REPO_ROOT, wildcard_cfg, strict_prod=True, base_url=None, client=None)
    assert g7.passed is False
    failed = {c.name for c in g7.checks if not c.passed}
    assert "strict_cors_configuration" in failed


def test_g8_rejects_paid_openrouter_model_or_insecure_r2_http() -> None:
    """Gate G8 must fail when paid OpenRouter models or unencrypted R2 HTTP are configured."""
    paid_or = AppConfig(_env_file=None, openrouter_chat_model="openai/gpt-4o")
    assert _audit_g8_free_tier_cap(REPO_ROOT, paid_or).passed is False

    insecure_r2 = AppConfig(_env_file=None, aws_allow_http=True)
    assert _audit_g8_free_tier_cap(REPO_ROOT, insecure_r2).passed is False


def test_live_base_url_probes_pass_and_fail() -> None:
    """Mocked HTTP client verifies live --base-url probes for passing and failing cloud endpoints."""
    strong_cfg = AppConfig(
        _env_file=None,
        environment="production",
        jwt_secret_key="9f8e7d6c5b4a3928172635445566778899aabbccddeeff0011",
        admin_emails="hung@hcmute.edu.vn",
        cors_origins="https://acdp.vercel.app",
    )

    def _mock_resp(status_code: int, headers: dict[str, str] | None = None) -> MagicMock:
        r = MagicMock()
        r.status_code = status_code
        r.headers = headers or {}
        return r

    passing_client = MagicMock()
    passing_client.get.side_effect = lambda url, **kw: (
        _mock_resp(
            200,
            {
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "strict-origin-when-cross-origin",
                "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
            },
        )
        if url.endswith("/api/v1/health")
        else _mock_resp(401 if "/admin/" in url else 404)
    )
    passing_client.post.return_value = _mock_resp(401)

    pass_report = run_security_audit(
        repo_root=REPO_ROOT,
        config=strong_cfg,
        strict_prod=True,
        base_url="https://acdp-api.hf.space",
        http_client=passing_client,
    )
    assert pass_report.mode == "live"
    assert pass_report.passed is True

    failing_client = MagicMock()
    failing_client.get.side_effect = lambda url, **kw: (
        _mock_resp(200, {"Access-Control-Allow-Origin": "*"})
        if url.endswith("/api/v1/health")
        else _mock_resp(200)
    )
    failing_client.post.return_value = _mock_resp(200)

    fail_report = run_security_audit(
        repo_root=REPO_ROOT,
        config=strong_cfg,
        strict_prod=True,
        base_url="https://acdp-api.hf.space",
        http_client=failing_client,
    )
    assert fail_report.passed is False
    failed_gates = {g.gate_id for g in fail_report.gates if not g.passed}
    assert {"G3", "G5", "G6", "G7"}.issubset(failed_gates)


def test_cli_env_file_out_json_never_leaks_secrets(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI --env-file + --strict-prod + --out writes valid JSON and never leaks secret values."""
    sentinel_jwt = "SUPER_SECRET_SENTINEL_998877665544332211"
    sentinel_gem = "AIzaSySentinelValueNeverPrintedInAudit12345"
    env_file = tmp_path / ".env.production"
    env_file.write_text(
        "\n".join(
            [
                "ENVIRONMENT=production",
                f"JWT_SECRET_KEY={sentinel_jwt}",
                "ADMIN_EMAILS=hung@hcmute.edu.vn",
                "CORS_ORIGINS=https://acdp-portal.vercel.app",
                f"GEMINI_API_KEY={sentinel_gem}",
                "OPENROUTER_CHAT_MODEL=google/gemma-4-31b-it:free",
            ]
        ),
        encoding="utf-8",
    )
    out_json = tmp_path / "audit-out.json"

    exit_code = main(["--strict-prod", "--env-file", str(env_file), "--out", str(out_json)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert out_json.exists()
    raw_json = out_json.read_text(encoding="utf-8")
    parsed = json.loads(raw_json)
    assert parsed["passed"] is True
    assert parsed["gates_passed"] == 8
    assert parsed["mode"] == "strict-prod"
    assert sentinel_jwt not in captured.out
    assert sentinel_jwt not in raw_json
    assert sentinel_gem not in captured.out
    assert sentinel_gem not in raw_json
