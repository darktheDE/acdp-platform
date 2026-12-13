"""ACDP v2 Medallion Pipeline (Cycle 06+).

Preserves legacy v1 scripts under ``src/acdp/`` while implementing
3-tier URL discovery, raw HTML Bronze storage, hybrid Silver extraction,
and Two-Tier Gold Star Schema refinements.

Lineage:
- Nguyen Van Quang Duy (``@QuangDuyReal``) contributed the v1 crawler,
  Instructor/Pydantic extraction, schema, Qdrant ingestion, and cloud embedding
  foundations retained by selected v2 modules.
- Do Kien Hung (``@darktheDE``) implemented the v2 quality gates, validation,
  lineage, production orchestration, and serving extensions.
- The evidence-based symbol map is maintained in
  ``docs/academic/PHAN_CONG_DONG_GOP_QUANG_DUY_V1_V2.md``.
"""
