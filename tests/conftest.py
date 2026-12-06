"""Root pytest hooks for pre-import exclusion of deselected module-level markers (DIR-026)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

_NOT_MARKER_RE = re.compile(r"^not\s+([A-Za-z_][A-Za-z0-9_]*)$")


def _parse_excluded_markers(markexpr: str) -> set[str]:
    """Extract simple negated marker names from conjunction-only `-m` expressions."""
    expr = markexpr.strip()
    if not expr or " or " in f" {expr} " or "(" in expr or ")" in expr:
        return set()
    excluded: set[str] = set()
    for part in expr.split(" and "):
        match = _NOT_MARKER_RE.match(part.strip())
        if match:
            excluded.add(match.group(1))
    return excluded


def _extract_module_level_markers(file_path: Path) -> set[str]:
    """Parse top-level `pytestmark = ...` via AST without importing the test module."""
    try:
        tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    except (OSError, SyntaxError):
        return set()

    markers: set[str] = set()
    for stmt in tree.body:
        if not isinstance(stmt, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in stmt.targets):
            continue
        for node in ast.walk(stmt.value):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Attribute)
                and isinstance(node.value.value, ast.Name)
                and node.value.value.id == "pytest"
                and node.value.attr == "mark"
            ):
                markers.add(node.attr)
    return markers


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Ignore test modules whose top-level `pytestmark` is excluded by `-m` before importing them."""
    if collection_path.suffix != ".py" or collection_path.name == "conftest.py":
        return None
    markexpr = (getattr(config.option, "markexpr", "") or "").strip()
    excluded = _parse_excluded_markers(markexpr)
    if not excluded:
        return None
    module_markers = _extract_module_level_markers(collection_path)
    if module_markers & excluded:
        return True
    return None
