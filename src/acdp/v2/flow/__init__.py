"""Prefect 3.x orchestration package for the ACDP v2 Medallion Lakehouse."""

from __future__ import annotations

from importlib import import_module
from typing import Any

__all__ = [
    "R2_MANIFEST_LATEST_KEY",
    "R2_MANIFEST_PREFIX",
    "medallion_lakehouse_flow",
    "task_build_gold_and_validate",
    "task_discovery_and_bronze",
    "task_emit_run_manifest",
    "task_ingest_qdrant_v2",
    "task_silver_hybrid_and_odcs",
]


def __getattr__(name: str) -> Any:
    """Lazy-load flow symbols so `python -m acdp.v2.flow.medallion_pipeline` avoids runpy warnings."""
    if name in __all__:
        mod = import_module("acdp.v2.flow.medallion_pipeline")
        return getattr(mod, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
