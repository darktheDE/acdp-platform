"""Static checks for evidence-based V1-to-V2 contribution attribution."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRIBUTION_DOC = "docs/academic/PHAN_CONG_DONG_GOP_QUANG_DUY_V1_V2.md"

ATTRIBUTED_SYMBOLS: dict[str, tuple[str, ...]] = {
    "src/acdp/v2/bronze_crawl.py": (
        "upload_to_bronze",
        "_extract_query_list",
        "_attach_crawler_patches",
    ),
    "src/acdp/v2/silver_transform.py": (
        "parse_bronze_key",
        "clean_markdown_text",
        "extract_competition_hybrid",
    ),
    "src/acdp/v2/schemas.py": (
        "clean_placeholder",
        "PrizeTier",
        "TimelineStage",
        "Competition",
        "CompetitionExtractionResult",
    ),
    "src/acdp/v2/rag_ingest.py": (
        "EmbeddingRateLimitError",
        "CloudflareWorkersAIEmbeddings",
        "build_chunker",
        "chunk_single_document",
        "ensure_collection",
        "ingest",
    ),
    "src/acdp/v2/gold_star_schema.py": (
        "load_silver_competitions_from_r2",
        "export_silver_parquet",
        "export_gold_parquet_and_sync_r2",
        "build_gold_star_schema",
    ),
    "src/acdp/v2/flow/medallion_pipeline.py": ("medallion_lakehouse_flow",),
    "src/acdp/api/services/rag_service.py": (
        "CloudflareBgeM3Embedder",
        "_get_embeddings",
    ),
}

MODULE_ONLY_ATTRIBUTION = (
    "src/acdp/v2/__init__.py",
    "src/acdp/v2/discovery.py",
)

NET_NEW_V2_MODULES = (
    "src/acdp/v2/data_contracts.py",
    "src/acdp/v2/entity_resolution.py",
    "src/acdp/v2/gold_validate.py",
    "src/acdp/v2/rag_eval.py",
    "src/acdp/v2/rag_qa07_gate.py",
    "src/acdp/v2/ci_data_gate.py",
    "src/acdp/v2/security_audit.py",
)


def _parse(relative_path: str) -> ast.Module:
    return ast.parse((ROOT / relative_path).read_text(encoding="utf-8"))


def _symbol_docstrings(tree: ast.Module) -> dict[str, str]:
    return {
        node.name: ast.get_docstring(node) or ""
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }


def test_attributed_modules_link_to_canonical_contribution_document() -> None:
    paths = (*ATTRIBUTED_SYMBOLS.keys(), *MODULE_ONLY_ATTRIBUTION)
    for relative_path in paths:
        module_doc = ast.get_docstring(_parse(relative_path)) or ""
        assert "lineage:" in module_doc.lower(), relative_path
        assert CONTRIBUTION_DOC in module_doc, relative_path


def test_inherited_symbols_have_explicit_v1_lineage() -> None:
    for relative_path, expected_symbols in ATTRIBUTED_SYMBOLS.items():
        docs = _symbol_docstrings(_parse(relative_path))
        missing = [name for name in expected_symbols if "V1 lineage:" not in docs.get(name, "")]
        assert not missing, f"{relative_path}: missing V1 lineage for {missing}"


def test_net_new_v2_module_docstrings_do_not_claim_duy_implementation() -> None:
    for relative_path in NET_NEW_V2_MODULES:
        module_doc = ast.get_docstring(_parse(relative_path)) or ""
        assert "QuangDuyReal" not in module_doc, relative_path


def test_contribution_document_exists() -> None:
    contribution_path = ROOT / CONTRIBUTION_DOC
    assert contribution_path.is_file()
    text = contribution_path.read_text(encoding="utf-8")
    assert "## 4. Ma trận rollover từ V1 sang V2" in text
    assert "## 7. Phạm vi Duy cần học cho báo cáo" in text
