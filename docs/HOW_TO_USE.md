# ACDP Direction & AI Prompting Guide
> **A Handbook for Humans & AI Agents Working in the ACDP Workspace**

This document serves as the primary onboarding manual for the **Academic Competition Discovery Platform (ACDP)** at **Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)**. It outlines the repository structure, clarifies the **Phase 1 (TLCN Current Implemented Scope)** vs. **Phase 2 (KLTN Full Scale)** boundaries, and provides a Prompt Cookbook for AI agents.

---

## 1. What is ACDP? (Repository Overview & Scope Boundary)

The **Academic Competition Discovery Platform (ACDP)** is an end-to-end data engineering and AI system built for the Faculty of Information Technology (FIT-HCMUTE).

### Phase 1: TLCN Implemented Scope (`DIR-015`..`DIR-028` — Current Active Phase)
During the 15-week Special Topic Project (*Tiểu luận chuyên ngành*), the team implemented and deployed a full cloud-native Medallion platform currently serving **`45` standardized Gold competitions** (`25` real + `20` derived 2027 demo, `7.84B VND`, `93%` free):
| Layer | Implemented Capability |
| :--- | :--- |
| **3-Tier Discovery & Immutable Bronze** | Discovers competition URLs across `18` curated seeds, `5` Vietnam hubs (`ybox`, `khoahoctre`, `vnoi`, `topdev`, `luma`), `2` RSS feeds, and optional search APIs with stdlib `HTMLParser` fallback (`src/acdp/v2/discovery.py`). Captures lossless Raw Rendered HTML (`Crawl4AI`) partitioned by date on **Cloudflare R2** (`38` HTML files, `HTTP 412` immutability lock). |
| **Silver Hybrid ETL, ER & Delta Lake** | Transforms Bronze HTML to clean Markdown and a 65-column schema (`src/acdp/v2/silver_transform.py`, `src/acdp/v2/schemas.py`), runs 5-stage Entity Resolution with DuckDB SQL blocking (`n >= 100`, `blocking_engine="auto"`), enforces ODCS v3.2.0 contracts, and commits ACID/Time Travel versions via **`delta-rs`** (`s3://acdp-lakehouse/silver/delta/competitions`, `v0 -> v2`). |
| **Gold Kimball Star Schema & OLAP** | Builds `15` Gold Parquets (`9` core Star Schema + `6` analytical marts) on Cloudflare R2 via **DuckDB `1.5.6` `httpfs`** (`src/acdp/v2/gold_star_schema.py`), supporting ISO `deadline_asc` sorting (`dim_date.full_date`) and the **`22–22–4` week academic calendar** (`HK1 · HK2 · Hè`). |
| **Online Hybrid RAG & Copilot** | Indexes Silver Markdown + Gold metadata into **Qdrant Cloud** (`acdp_competitions_bge_m3`, `488` points, `45/45` parity) via `src/acdp/v2/rag_ingest.py`. Online serving (`src/acdp/api/services/rag_service.py`) combines dense `@cf/baai/bge-m3`, pure-Python BM25 RRF fusion, Cloudflare Workers AI `@cf/baai/bge-reranker-base` Cross-Encoder Reranker, and `Gemini 3.5 Flash Lite -> Groq -> OpenRouter :free` fallback. |
| **Web Portal, OLTP & Team Matching** | **FastAPI** OpenAPI 3.1 gateway on **Render Free** + **PostgreSQL 18 / Supabase** OLTP (`8` tables) + **Next.js 16** portal on **Vercel Hobby** (`apps/web/`), including neutral public UI branding (`DIR-027`), `8` Silver detail metadata fields, Mini-CV, A4 team summary sheet, RBAC `/admin`, and deterministic Skill-Vector Team Matching (`src/acdp/api/services/team_matching.py`). |

### Phase 2: KLTN Full-Scale Scope (Graduation Thesis)
`URL-to-Extract` with Human-in-the-Loop manual DQ review (`TASK-ING-04`), complete Competition CRUD synced via Silver Delta Lake (`TASK-SRV-07`), scaling to `100–500` competitions with Gold SCD Type 2, backend migration from Render Free to **Cloudflare Workers (`*.workers.dev`)**, Delta Lake benchmarks (`TASK-DLT-01..08`), design system polish (`TASK-FE-02`), and live student-club SUS surveys (`TASK-USR-01`) are scheduled for Phase 2 (*Khóa luận tốt nghiệp*).

---

## 2. Directory Navigation Map

```text
acdp-platform/
├── AGENTS.md                 <-- Master operating contract for all AI agents
├── GEMINI.md / CLAUDE.md     <-- Tool-specific configuration loaders
├── FINAL-REPORT.MD           <-- Comprehensive TLCN manuscript
├── pyproject.toml            <-- Python dependencies managed via uv
├── .agents/skills/           <-- 13 specialized skills (Research, Thesis, Doc Sync, Anti-Slop, Delivery Gate, etc.)
├── .github/workflows/        <-- 4 main-only workflows (ci-validation, deploy-production, keep-alive, pipeline-discovery-refresh)
├── apps/web/                 <-- Next.js 16 + Tailwind CSS v4 + Recharts portal (Student UI + /admin)
├── report-diagrams/          <-- Architecture, Medallion, ERD & RAG diagrams (PNG + Excalidraw)
├── src/acdp/
│   ├── v2/                   <-- Production pipeline (discovery, bronze, silver, delta, gold, rag, cloud_ops, flow, prod_verify)
│   ├── api/                  <-- FastAPI gateway (PG18 OLTP, DuckDB R2 httpfs, Hybrid RAG, Team Matching, RBAC /admin)
│   ├── 1..4_*.py             <-- Preserved legacy v1 scripts (DIR-022)
│   ├── config.py             <-- Pydantic v2 unified AppConfig
│   └── schemas.py            <-- v1 Pydantic v2 data contracts
├── tests/                    <-- 240 pytest tests (unit, pipeline v2, contracts, security, CI guards, FastAPI)
└── docs/
    ├── README.md             <-- Central documentation index
    ├── HOW_TO_USE.md         <-- THIS FILE: Direction & prompt cookbook
    ├── frameworks/           <-- Prompt Execution Framework, TEAM_DIRECTIVES.md (DIR-001 to DIR-028)
    ├── academic/             <-- Slide_BaoVe_TLCN.pptx/.html, KichBan_Va_QA_BaoVe_TLCN.md, references.bib
    ├── research/             <-- Competitor analysis (Devpost, Unstop, Ybox)
    ├── experiments/          <-- Empirical benchmarks (Ragas scorecards, query latency)
    ├── deliverables/         <-- Project task outputs & living visual dossiers
    ├── adr/                  <-- Architecture Decision Records (ADR-0001, ADR-0002)
    ├── specs/                <-- SPEC.md + SPEC-0001 to SPEC-0006
    ├── rd-tasks/             <-- R&D research dossiers
    ├── tasks/                <-- Interactive task portal (index.html), task-registry.md, roadmap & active sprint
    └── rfc/                  <-- Change management protocol (RFC process)
```

---

## 3. In-Repo Task Synchronization & Quality Verification

- **In-Repo Task Registry**: Consult [`docs/tasks/task-registry.md`](./tasks/task-registry.md), [`docs/tasks/index.html`](./tasks/index.html), and [`docs/tasks/active-sprint.md`](./tasks/active-sprint.md) before starting work.
- **Automated Verification Commands**:
  ```bash
  # 1. Run unit & integration test suites
  uv run pytest -v

  # 2. Verify documentation drift & task registry sync
  uv run python .agents/skills/doc-decision-sync/scripts/audit_doc_drift.py --strict
  uv run python .agents/skills/repo-task-manager/scripts/sync_tasks.py --sync --validate

  # 3. Run Anti-Slop scientific writing linter on documentation
  uv run python .agents/skills/anti-slop-scientific-writer/scripts/detect_ai_slop.py <path-to-doc> --strict

  # 4. Verify external URL reachability
  uv run python .agents/skills/url-link-verifier/scripts/verify_links.py --path <path-to-doc>

  # 5. Verify live cloud deployment (Render API + Vercel Web + 8 OWASP gates)
  uv run python -m acdp.v2.prod_verify --api-url https://acdp-api.onrender.com --web-url https://acdp-platform.vercel.app
  ```

---

## 4. AI Agent Prompt Cookbook (Copy & Paste)

### Mode 1: Academic Literature & SOTA Research
```text
@AGENTS.md Hãy tìm kiếm và tổng hợp các bài báo khoa học gần đây (2023 - 2026) về chủ đề "LLM Information Extraction from Unstructured Web Data" và "Hybrid Search in Administrative RAG". 
Trích xuất: Phương pháp cốt lõi, tập dữ liệu kiểm thử, hạn chế còn tồn đọng và điểm khác biệt của đề tài ACDP. 
Sau đó tạo mục trích dẫn BibTeX chuẩn và cập nhật vào docs/academic/references.bib.
```

### Mode 2: Competitor & Strategic Analysis
```text
@AGENTS.md Hãy tiến hành phân tích và so sánh đối thủ giữa ACDP với nền tảng Devpost và Unstop.
Lập ma trận so sánh 5 chiều: Cơ chế thu thập dữ liệu, Khả năng tra cứu thể lệ, Thuật toán ghép đội, Kênh kết nối giảng viên, và Bảng điều khiển phân tích cho trường đại học. 
Lưu kết quả phân tích vào docs/research/competitor-benchmarks.md.
```

### Mode 3: Drafting Thesis Chapters (FIT-HCMUTE Standard)
```text
@AGENTS.md Dựa trên SPEC-0001..0006 và tài liệu trong docs/academic/, hãy rà soát hoặc tinh gọn nội dung trong FINAL-REPORT.MD bằng văn phong học thuật tiếng Việt tự nhiên chuẩn Khoa CNTT - Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE), tuân thủ giới hạn <= 100 trang và phạm vi đóng băng TLCN (DIR-027).
```

### Mode 4: Slide Decks & Visual Dossiers
```text
@AGENTS.md Hãy tạo một báo cáo trực quan Single-File HTML (Tailwind CSS + Mermaid.js + Chart.js) tổng hợp kết quả thực nghiệm Medallion v2 trên 45 cuộc thi chuẩn hóa (25 thật + 20 mô phỏng 2027) để nhóm báo cáo với GVHD ThS. Trần Quang Khải.
```
