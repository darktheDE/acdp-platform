"""CI/CD Guard Tests ensuring zero CI failures from .gitignore exclusions (DIR-026)."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = REPO_ROOT / "tests"

EXCLUDED_TEST_MARKERS = frozenset({"docs", "local_experiment", "heavy_extras", "production"})
FORBIDDEN_CI_GITIGNORED_TOKENS = (
    ".scratchpad",
    "docs/experiments/data/",
    ".env.dev",
)
ALLOWED_EXPLICIT_GITIGNORE_TEST_FILES = frozenset(
    {
        "tests/test_ci_gitignore_safety.py",
        "tests/test_experiment_store_r2.py",
    }
)
OPTIONAL_EXTRA_TOP_MODULES = frozenset(
    {
        "langchain",
        "langchain_core",
        "langchain_qdrant",
        "langchain_experimental",
        "langchain_text_splitters",
        "langchain_google_genai",
        "langchain_ollama",
        "prefect",
        "bs4",
        "crawl4ai",
        "ddgs",
        "instructor",
        "litellm",
        "pypdf",
        "ragas",
        "datasets",
        "rank_bm25",
        "jsonref",
        "deltalake",
    }
)
EAGER_OPTIONAL_ACDP_MODULES = frozenset(
    {
        "acdp.v2.rag_ingest",
        "acdp.v2.flow.medallion_pipeline",
    }
)


def _decorator_marker_names(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for dec in node.decorator_list:
        if (
            isinstance(dec, ast.Attribute)
            and isinstance(dec.value, ast.Attribute)
            and dec.value.attr == "mark"
        ):
            names.add(dec.attr)
        elif (
            isinstance(dec, ast.Call)
            and isinstance(dec.func, ast.Attribute)
            and isinstance(dec.func.value, ast.Attribute)
            and dec.func.value.attr == "mark"
        ):
            names.add(dec.func.attr)
    return names


def _has_module_level_excluded_marker(tree: ast.Module) -> bool:
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name) and target.id == "pytestmark":
                    src = ast.unparse(stmt.value)
                    if any(marker in src for marker in EXCLUDED_TEST_MARKERS):
                        return True
    return False


def test_all_ci_fixtures_and_contracts_are_git_tracked() -> None:
    """Every fixture under tests/fixtures/ and contract under docs/contracts/ must be tracked by Git."""
    if not (REPO_ROOT / ".git").exists():
        pytest.skip("No .git directory in workspace")

    for rel_dir in ("tests/fixtures", "docs/contracts"):
        target_dir = REPO_ROOT / rel_dir
        assert target_dir.is_dir(), f"Missing required CI directory: {rel_dir}"
        disk_files = sorted(p.relative_to(REPO_ROOT).as_posix() for p in target_dir.rglob("*") if p.is_file())
        assert disk_files, f"Expected tracked files under {rel_dir}"

        tracked_out = subprocess.check_output(
            ["git", "ls-files", rel_dir],
            cwd=REPO_ROOT,
            text=True,
            encoding="utf-8",
        )
        tracked = {line.strip() for line in tracked_out.splitlines() if line.strip()}
        untracked = [f for f in disk_files if f not in tracked]
        assert not untracked, f"Files under {rel_dir} are not tracked by Git (risk of CI failure): {untracked}"

        ignored_proc = subprocess.run(
            ["git", "check-ignore", "--stdin"],
            cwd=REPO_ROOT,
            input="\n".join(disk_files) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        ignored = [line.strip() for line in ignored_proc.stdout.splitlines() if line.strip()]
        assert not ignored, f"CI fixture/contract files matched .gitignore: {ignored}"


def test_ci_default_tests_never_reference_gitignored_paths() -> None:
    """Ensure unmarked CI tests (module-level, functions, and classes) never depend on gitignored paths."""
    violations: list[str] = []
    for py_file in sorted(TESTS_DIR.rglob("*.py")):
        rel_posix = py_file.relative_to(REPO_ROOT).as_posix()
        if rel_posix in ALLOWED_EXPLICIT_GITIGNORE_TEST_FILES:
            continue
        source = py_file.read_text(encoding="utf-8")
        lines = source.splitlines()
        tree = ast.parse(source, filename=rel_posix)
        if _has_module_level_excluded_marker(tree):
            continue

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("test_"):
                    continue
                if _decorator_marker_names(node) & EXCLUDED_TEST_MARKERS:
                    continue
                func_src = "\n".join(lines[node.lineno - 1 : (node.end_lineno or node.lineno)])
                for token in FORBIDDEN_CI_GITIGNORED_TOKENS:
                    if token in func_src:
                        violations.append(f"{rel_posix}::{node.name} references gitignored token '{token}'")
            elif isinstance(node, ast.ClassDef):
                if _decorator_marker_names(node) & EXCLUDED_TEST_MARKERS:
                    continue
                for cls_node in node.body:
                    if isinstance(cls_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if not cls_node.name.startswith("test_"):
                            continue
                        if _decorator_marker_names(cls_node) & EXCLUDED_TEST_MARKERS:
                            continue
                        method_src = "\n".join(lines[cls_node.lineno - 1 : (cls_node.end_lineno or cls_node.lineno)])
                        for token in FORBIDDEN_CI_GITIGNORED_TOKENS:
                            if token in method_src:
                                violations.append(
                                    f"{rel_posix}::{node.name}.{cls_node.name} references gitignored token '{token}'"
                                )
                    else:
                        stmt_src = "\n".join(lines[cls_node.lineno - 1 : (cls_node.end_lineno or cls_node.lineno)])
                        for token in FORBIDDEN_CI_GITIGNORED_TOKENS:
                            if token in stmt_src:
                                violations.append(
                                    f"{rel_posix}::{node.name} (class body L{cls_node.lineno}) references gitignored token '{token}'"
                                )
            else:
                stmt_src = "\n".join(lines[node.lineno - 1 : (node.end_lineno or node.lineno)])
                for token in FORBIDDEN_CI_GITIGNORED_TOKENS:
                    if token in stmt_src:
                        violations.append(
                            f"{rel_posix} (module L{node.lineno}) references gitignored token '{token}'"
                        )

    assert not violations, "CI tests must not reference gitignored artifacts:\n" + "\n".join(violations)


def test_github_workflows_never_run_ai_slop_or_gitignore_doc_audits() -> None:
    """Ensure GitHub Actions workflows never invoke local AI-slop, doc-drift, or gitignored artifact scans."""
    workflows_dir = REPO_ROOT / ".github" / "workflows"
    forbidden_workflow_tokens = (
        "detect_ai_slop",
        "audit_doc_drift",
        "check_delivery_package",
        "verify_links",
        ".scratchpad",
        "docs/experiments/data/",
    )
    workflow_files = sorted(list(workflows_dir.glob("*.yml")) + list(workflows_dir.glob("*.yaml")))
    assert workflow_files, "Expected GitHub Actions workflows under .github/workflows/"

    violations: list[str] = []
    for wf_path in workflow_files:
        text = wf_path.read_text(encoding="utf-8")
        for token in forbidden_workflow_tokens:
            if token in text:
                violations.append(f"{wf_path.relative_to(REPO_ROOT).as_posix()} contains forbidden token '{token}'")

    assert not violations, "GitHub Actions workflows must not run local doc/slop/gitignore audits:\n" + "\n".join(
        violations
    )


def _find_top_level_optional_imports(tree: ast.Module) -> list[tuple[int, str]]:
    """Return (lineno, module_name) for top-level imports of optional extras or eager optional acdp modules."""
    hits: list[tuple[int, str]] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                top = alias.name.split(".")[0]
                if top in OPTIONAL_EXTRA_TOP_MODULES or alias.name in EAGER_OPTIONAL_ACDP_MODULES:
                    hits.append((stmt.lineno, alias.name))
        elif isinstance(stmt, ast.ImportFrom) and stmt.module:
            top = stmt.module.split(".")[0]
            if top in OPTIONAL_EXTRA_TOP_MODULES or stmt.module in EAGER_OPTIONAL_ACDP_MODULES:
                hits.append((stmt.lineno, stmt.module))
            else:
                for alias in stmt.names:
                    full_mod = f"{stmt.module}.{alias.name}"
                    if full_mod in EAGER_OPTIONAL_ACDP_MODULES:
                        hits.append((stmt.lineno, full_mod))
    return hits


def _find_importorskip_lines(tree: ast.Module) -> list[int]:
    """Return top-level line numbers where `pytest.importorskip(...)` is invoked."""
    lines: list[int] = []
    for stmt in tree.body:
        if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
            continue
        func = stmt.value.func
        if (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "pytest"
            and func.attr == "importorskip"
        ):
            lines.append(stmt.lineno)
    return lines


def test_ci_default_tests_never_eagerly_import_optional_extras() -> None:
    """Ensure core CI test modules stay importable in lean `uv sync --frozen` without optional extras."""
    violations: list[str] = []
    for py_file in sorted(TESTS_DIR.rglob("*.py")):
        rel_posix = py_file.relative_to(REPO_ROOT).as_posix()
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel_posix)
        optional_hits = _find_top_level_optional_imports(tree)
        if not optional_hits:
            continue

        has_heavy_mark = False
        for stmt in tree.body:
            if isinstance(stmt, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "pytestmark" for t in stmt.targets
            ):
                if "heavy_extras" in ast.unparse(stmt.value):
                    has_heavy_mark = True
                    break

        if not has_heavy_mark:
            mods = ", ".join(f"{mod} (L{ln})" for ln, mod in optional_hits)
            violations.append(f"{rel_posix} eagerly imports optional extras without heavy_extras pytestmark: {mods}")
            continue

        skip_lines = _find_importorskip_lines(tree)
        first_import_line = min(ln for ln, _ in optional_hits)
        if not any(sk < first_import_line for sk in skip_lines):
            violations.append(
                f"{rel_posix} must call pytest.importorskip(...) before top-level optional imports (L{first_import_line})"
            )

    assert not violations, "Lean CI optional-extra import violations:\n" + "\n".join(violations)
