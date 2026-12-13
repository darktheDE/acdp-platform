# Active Sprint & Context Memory

This document maintains the immediate context, active tasks, and session state for the ACDP project at **Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)**. **AI agents must review this document at the start of every session and update it upon task completion.**

---

## Current Sprint: Cycle 11 — Delta Lake Integration & Data Versioning

TLCN (Phase 1), ưu tiên cao trước nghiệm thu. Cycle 11 độc lập với Cycle 09–10. Theo dõi trạng thái trong [registry](./task-registry.md).

- TASK-DLT-01 (Hưng & Duy) đang soạn [RFC-0003](../rfc/RFC-0003-delta-lake-silver-integration.md). Chờ thống nhất, ADR và SPEC trước khi thay dependency hoặc pipeline.
- TASK-DLT-02 → TASK-DLT-03 → TASK-DLT-04 lần lượt kiểm chứng commit R2, di chuyển Silver và kiểm tra MERGE.
- TASK-DLT-05 và TASK-DLT-06 cùng phụ thuộc TASK-DLT-04, phụ trách Gold và phục hồi theo phiên bản.
- TASK-DLT-07 kiểm thử cả hai nhánh trước TASK-DLT-08 (báo cáo và demo). Giữ Parquet làm mặc định đến khi đạt tiêu chí chuyển đổi.

## Cycle 06–08 (Medallion Theory Audit, Cloud-Native Unification & Team Builder)

> **TLCN Final Closure Plan (Step-by-Step)**: See [`docs/tasks/tlcn-final-closure-plan.md`](./tlcn-final-closure-plan.md) for the complete 13-step roadmap covering **Production** (`TASK-OPS-05`, `NT-012`, `TASK-QA-07`, `TASK-QA-08`, `TASK-CLD-08`, `TASK-TST-01`), **Docs** (`TASK-DOC-03`, `TASK-DOC-01`, `TASK-DOC-04`, `TASK-DOC-05`, `NT-021` with [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) as the primary TLCN report), and **Slides** (`TASK-ACD-02`, `TASK-ACD-01`).

- **Interactive Task Portal**: Open [`docs/tasks/index.html`](./index.html) in a browser to filter `TLCN` vs `KLTN` cycles, inspect deliverables, or edit tasks directly.
- **Master Task Registry**: [`docs/tasks/task-registry.md`](./task-registry.md) (synced from [`tasks-data.json`](./tasks-data.json) per **DIR-018**).
- **Backlog Highlights (from `.scratchpad/22112026.md`)**:
  - **Cycle 06 (TLCN)**: `TASK-ING-01` (Search Pattern & Free-Tier Crawl), `TASK-BRZ-01` (Bronze Raw vs `.md` Purity), `TASK-SLV-01` (Hybrid DE vs LLM), `TASK-SLV-02` (Silver Schema Fit), `TASK-GLD-01` (Kimball Star Schema Audit).
  - **Cycle 07 (TLCN -> KLTN)**: `TASK-CLD-01` (Qdrant Cloud Unification), `TASK-CLD-02` (Web Dashboard vs Metabase), `TASK-CLD-03` & `TASK-CLD-07` (`ADR-0002` + MotherDuck Lite), `TASK-CLD-04` (Supabase OLTP & DuckDB Direct-on-R2 Done).
  - **Cycle 08 (TLCN)**: `TASK-SRV-01` (`/profile` Mini-CV), `TASK-SRV-02` (Non-AI OLTP Team Creation/Join), `TASK-SRV-03` (Team & Contest Summary Screen for Advisor).
  - **Cycle 09–10 (KLTN)**: `TASK-SRV-04` (RAG Personal Fit), `TASK-ING-02` (GitHub Actions Crawl), `TASK-SRV-05` (Mail Notification), `TASK-OPS-01` (Branding & Fanpage), `TASK-OPS-02` (External No-Code Feedback/Ticket Form).

---

## Previous Sprint: Web Sprint 01 / Sprint 05 (Weeks 11–12) - Research, Gold Star Schema & Web Architecture Inception
- **Sprint Goal**: Research and document 2026–2027 tech benchmarks, Kimball Star Schema for Gold Layer (18 competitions), FastAPI + PostgreSQL 18 (OLTP) Spec-Driven Architecture, Next.js 16 + Tailwind v4 UI/UX design system, Docker resource budget (`<= 2.0 GB` core profile), and 4-tier testing procedures before coding the Web application.
- **Master Playbook**: [`docs/tasks/sprint-web-01-research-plan.md`](./sprint-web-01-research-plan.md)
- **Master Product Spec**: [`docs/specs/SPEC.md`](../specs/SPEC.md) (Business value, user personas, dashboard ROI, and end-to-end user flows)

### Web Sprint 01 Task Board (Research & Architecture Only)
- [x] **TASK-W101 (`NT-023`)**: Nghiên cứu đối sánh & bảo vệ lựa chọn Tech Stack 2026–2027 (`Next.js 16`, `Recharts`, `FastAPI`, `PostgreSQL 18`, `DuckDB`) $\rightarrow$ [`docs/rd-tasks/T14_web_and_gold_stack_evaluation.md`](../rd-tasks/T14_web_and_gold_stack_evaluation.md).
- [x] **TASK-W102 (`NT-024`)**: Thiết kế chuẩn hóa Kimball Star Schema Lớp Vàng (`4 dim_*`, `3 fact_*`, `2 bridge_*`, `6 mart_*`) khắc phục 5 lỗi của `4_analytics_gold.py` $\rightarrow$ [`docs/specs/0003-gold-dimensional-modeling-spec.md`](../specs/0003-gold-dimensional-modeling-spec.md).
- [x] **TASK-W103 (`NT-025`)**: Đặc tả Backend FastAPI, PostgreSQL 18 OLTP schema và luồng Spec-Driven Development (`OpenAPI 3.1` $\rightarrow$ `openapi-typescript`) $\rightarrow$ [`docs/specs/0004-serving-api-and-oltp-spec.md`](../specs/0004-serving-api-and-oltp-spec.md).
- [x] **TASK-W104 (`NT-026`)**: Nghiên cứu Logo SVG (3 biến thể), bảng màu Tailwind CSS v4 WCAG 2.2 AA, bố cục 3 phân hệ UI/UX và bộ Skills Frontend $\rightarrow$ [`docs/specs/0005-frontend-design-system-and-ux-spec.md`](../specs/0005-frontend-design-system-and-ux-spec.md).
- [x] **TASK-W105 (`NT-027`)**: Thiết kế Hạ tầng Docker (khóa tag phiên bản, Docker Compose profiles `core`/`bi`/`pipeline`, giới hạn RAM/CPU cho máy 16GB RAM) $\rightarrow$ [`docs/specs/0006-docker-infrastructure-and-resource-spec.md`](../specs/0006-docker-infrastructure-and-resource-spec.md).
- [x] **TASK-W106 (`NT-028`)**: Chuẩn hóa quy trình kiểm thử tự động 4 tầng, 8 edge cases bắt buộc, hướng dẫn Manual Test & sổ tay lệnh CLI $\rightarrow$ [`docs/tasks/sprint-web-01-research-plan.md`](./sprint-web-01-research-plan.md).

---

## Previous Sprint: Sprint 04 (Weeks 9–10) - Lean MVP Scope Alignment & Bronze-to-Silver Extraction
- **Sprint Goal**: Verify end-to-end feasibility on the curated 5–10 competition dataset (7 sample competitions) using the minimalist tech stack (`Crawl4AI` $\rightarrow$ `Cloudflare R2 / Local` raw Markdown $\rightarrow$ `Instructor + LiteLLM` + `Pydantic v2 SilverCompetitionRecord` $\rightarrow$ `DuckDB`).
- **Target Completion**: Week 10 (November 8, 2026)

---

## Task Board

### Completed & Code Refactoring Updates (Đợt 1 - DIR-015 / SPEC-0003)
- [x] **TODO-CODE-02 (Unify R2 Storage Config)**: Synchronized `BUCKET_NAME`, `BRONZE_STORAGE_URI`, `SILVER_STORAGE_URI`, `GOLD_STORAGE_URI`, and app/JWT/DB config across `.env.example`, `src/acdp/config.py`, `src/acdp/1_crawl_to_bronze.py`, and `src/acdp/2_instruction.py`.
- [x] **TODO-CODE-03 & Gold Star Schema (SPEC-0003)**: Added Silver Parquet export (`--save-parquet`) to `src/acdp/2_instruction.py`, removed deprecated `src/acdp/2-1_instruction.py` and `zstandard`/`deltalake` packages, and refactored `src/acdp/4_analytics_gold.py` to Kimball Star Schema + 6 `mart_*` marts (`tests/test_gold_star_schema.py`).

### Next Up (Backlog for Upcoming Weeks)
- [ ] **TASK-0502** *(Duy)*: Run formal Ragas evaluation over `src/acdp/3_ingest_to_qdrant.py` (faithfulness, answer relevancy, context precision) and document results in `docs/experiments/0001-rag-baseline-evaluation.md`.

### Completed (Web Sprint 02 - Serving API, PostgreSQL 18 & Next.js 16 Portal)
- [x] **TASK-HF-01 (Hotfix)**: Removed internal tech-stack/DB/directive copy from `apps/web/`, upgraded student discovery UX (instant search hero, status/sort filters, active chips, challenge brief, contextual `/copilot` deep-link), synced `README.md` / `openapi.json` / `.env.*` / `docker-compose.yml`, and added `tests/test_frontend_ux_and_root_sync.py` $\rightarrow$ [`TASK-HF-01-fe-ux-cleanup-and-root-sync.md`](../deliverables/TASK-HF-01-fe-ux-cleanup-and-root-sync.md).
- [x] **TASK-0601 (`NT-029`)**: Implemented & hardened Docker infrastructure pinning (`SPEC-0006`, `postgres:18.7-alpine3.23`, `qdrant:v1.13.4`, `985 MB` slim `acdp-platform-api` image, `235.38 MiB` core RAM, Metabase BI `:3001` verified), FastAPI + PostgreSQL 18 OLTP + DuckDB RO + OpenAPI 3.1 gateway (`src/acdp/api/`, `tests/api/`), Gold expired `"open"` normalization (`2/18` open), and Next.js 16 + Tailwind v4 + Recharts portal (`apps/web/`, `23/23` UI component checks, `32/32` pytest passed, `ruff` 0 errors).

### Completed
- [x] **TASK-0001**: Initialize GitHub repository (`acdp-platform`) with `.gitignore`, `LICENSE` (MIT), and `.env.example`.
- [x] **TASK-0002**: Relocate thesis proposal and registration documents into `docs/academic/`.
- [x] **TASK-0003**: Formulate ADR-0001 and SPEC-0001 (System Foundation and Lean Configuration Standards).
- [x] **TASK-0101**: Finalize multi-agent harness (`AGENTS.md`, `GEMINI.md`, `CLAUDE.md`, `.cursorrules`, and 9 skills in `.agents/skills/`).
- [x] **TASK-0102**: Organize `docs/` taxonomy (`academic/`, `adr/`, `specs/`, `tasks/`, `rd-tasks/`, `deliverables/`).
- [x] **TASK-0103**: Author `docs/specs/0002-data-ingestion-and-schema-spec.md` for the 5–10 competition Lean MVP pipeline.
- [x] **TASK-0104**: Setup Python environment management (`pyproject.toml` and `uv.lock`) with `crawl4ai`, `instructor`, `litellm`, `duckdb`, `pydantic`.
- [x] **TASK-0105**: Resolve business dilemmas & technical feasibility review for [`docs/rd-tasks/T01.md`](../rd-tasks/T01.md) (Deliverable `NT-013`).
- [x] **TASK-0106**: Complete academic competition survey for [`docs/rd-tasks/T02.md`](../rd-tasks/T02.md) (Deliverable `NT-014`).
- [x] **TASK-0107**: Implement Silver Layer Competition Schema & Data Contracts (Pydantic v2 `src/acdp/schemas.py`, Deliverable `NT-020`).
- [x] **TASK-0108**: Author & update FIT-HCMUTE Specialized Topic Project Report Manuscript (`BaoCao_TieuLuan_ChuyenNganh_KTDL.md`, Deliverable `NT-021`).
- [x] **TASK-0400**: Implement `src/acdp/1_crawl_to_bronze.py` (`Crawl4AI AdaptiveCrawler` uploading raw UTF-8 Markdown of 7 competitions to Cloudflare R2).
- [x] **TODO-CODE-01**: Remove `zstandard` overhead and prune deprecated `src/acdp/lakehouse/` folder in favor of clean `src/acdp/schemas.py`.
- [x] **TASK-0401**: Implement `src/acdp/2_instruction.py` using `instructor` + Pydantic v2 `CompetitionExtractionResult` with few-shot extraction and offline fallback.
- [x] **TASK-0403**: Implement `src/acdp/3_ingest_to_qdrant.py` featuring RAG Chatbot MVP with Gradio ChatInterface, Qdrant vector store, `SemanticChunker`, Ollama embeddings, and Gemini generation.
- [x] **TASK-0404**: Realign unit test suite (`tests/test_silver_schema.py` and `tests/test_bronze_storage.py`) with `src/acdp/schemas.py` and Lean Bronze storage (14/14 tests passed, 100% ruff clean).
- [x] **TASK-0402**: Implement Gold Layer DuckDB Analytics & Parquet persistence (`src/acdp/4_analytics_gold.py`) materializing analytical views (`gold_category_summary`, `gold_mode_distribution`, `gold_seasonality`, `gold_top_prizes`).
- [x] **TASK-0501**: Implement Prefect 3.x Medallion workflow pipeline (`src/acdp/flows/medallion_pipeline.py`) and configure Metabase with MotherDuck DuckDB driver in `docker-compose.yml`.

---

## Session Memory & Context Notes
- **Lean TLCN Scope (`DIR-015`)**: Phase 1 (TLCN) strictly uses **5–10 curated competition links** crawled on-demand to simulate the data system and verify feasibility. High-volume crawling and automated batch/realtime scheduling belong to Phase 2 (Khóa luận tốt nghiệp - KLTN).
- **Minimalist Stack**: `Crawl4AI` $\rightarrow$ raw UTF-8 Markdown on `Cloudflare R2` / `Local` $\rightarrow$ `Instructor` + `Pydantic v2` $\rightarrow$ `Parquet/JSON` queried by `DuckDB`. Code cleanup tasks (`TODO-CODE-01`, `TODO-CODE-02`) are tracked above to remove legacy `zstandard` compression from `src/acdp/lakehouse/`.
