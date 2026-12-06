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


def _decorator_marker_names(node: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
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
    """Ensure unmarked CI tests never depend on gitignored paths (.scratchpad, docs/experiments/data/, .env.dev)."""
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
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith("test_"):
                continue
            if _decorator_marker_names(node) & EXCLUDED_TEST_MARKERS:
                continue
            func_src = "\n".join(lines[node.lineno - 1 : (node.end_lineno or node.lineno)])
            for token in FORBIDDEN_CI_GITIGNORED_TOKENS:
                if token in func_src:
                    violations.append(f"{rel_posix}::{node.name} references gitignored token '{token}'")

    assert not violations, "CI tests must not reference gitignored artifacts:\n" + "\n".join(violations)
