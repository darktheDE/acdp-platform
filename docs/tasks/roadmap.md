# ACDP Implementation Roadmap: 15-Week Special Topic Project (TLCN)

This roadmap outlines the milestones for the **Special Topic Project (Tiểu luận chuyên ngành - TLCN)** at **Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)**, leading up to the final defense in January 2027.

Phase 1 (TLCN) now runs a complete cloud-native Medallion platform on Cloudflare R2 (`$0/month`) serving **`45` standardized Gold competitions** (`25` real + `20` derived 2027 demo). Scope expansion, high-volume crawling, and Human-in-the-Loop governance are scheduled for Phase 2 (Khóa luận tốt nghiệp - KLTN) per **DIR-027**.

---

## Milestone Schedule (Phase 1: TLCN 15-Week Project)

| Phase | Duration | Focus Area | Key Deliverables | Status |
| :--- | :---: | :--- | :--- | :---: |
| **M1: Foundation & Governance** | Weeks 1–3 | Architecture, R&D feasibility (`T01`, `T02`, `T08_v2`), and repository setup | Proposal, Thesis Registration, SPEC-0001, Agent Operating Contract | ✅ Completed |
| **M2: 3-Tier Discovery & Bronze R2** | Weeks 4–6 | `18` seeds, `5` hubs, `2` RSS feeds (`v2/discovery.py`) + `Crawl4AI` lossless Raw HTML on Cloudflare R2 (`HTTP 412`) | `38` Bronze HTML files, `src/acdp/v2/bronze_crawl.py`, `DQ-01` validation | ✅ Completed |
| **M3: Silver Delta Lake & Gold OLAP** | Weeks 7–10 | Hybrid ETL, 5-stage ER (DuckDB SQL blocking), ODCS v3.2.0, `delta-rs` Silver Delta (`v0 -> v2`), 15 Gold Parquets & `22–22–4` week academic calendar | `src/acdp/v2/silver_transform.py`, `delta_storage.py`, `gold_star_schema.py`, `mock_seed.py` | ✅ Completed |
| **M4: Dual-Layer Online Hybrid RAG** | Weeks 11–12 | Qdrant Cloud (`@cf/baai/bge-m3`, `488` points), pure-Python BM25 RRF + `@cf/baai/bge-reranker-base`, Markdown rendering & Ragas evaluation | `src/acdp/v2/rag_ingest.py`, `src/acdp/api/services/rag_service.py`, `TASK-QA-07` | ✅ Completed |
| **M5: Serving, Web Portal & Cloud Deploy** | Weeks 13–14 | FastAPI (Render Free, PostgreSQL 18 / Supabase OLTP, DuckDB `httpfs`), Next.js 16 (Vercel Hobby), Skill-Vector Team Matching & neutral UI (`DIR-027`) | `src/acdp/api/`, `apps/web/`, `team_matching.py`, `TASK-CLD-08` (`8/8` OWASP gates) | ✅ Completed |
| **M6: Testing, Report Closure & Defense** | Week 15 | Thesis-code alignment (`TASK-FIN-06`), defense slides (`Slide_BaoVe_TLCN.pptx/.html`), `FINAL-REPORT.MD` closure (`<= 100` pages) & live demo rehearsal | `TASK-FIN-06` (done), `TASK-ACD-01` (done), `FINAL-REPORT.MD` (`NT-021`, `TASK-DOC-04/05`), `TASK-FIN-05`, `TASK-TST-01` | 🔄 In Progress (Final Closure) |

---

## Phase 2 Outlook: Graduation Thesis (Khóa luận tốt nghiệp - KLTN)
- **HITL Ingestion & CRUD**: `URL-to-Extract` with Human-in-the-Loop manual DQ review (`TASK-ING-04`) and full Competition CRUD synced via Silver Delta Lake (`TASK-SRV-07`).
- **Scale & Delta Benchmarks**: `100–500` competitions, Gold SCD Type 2, and Delta Lake scale evaluation (`TASK-DLT-01..08`, `TASK-GLD-03`, `TASK-DQ-11..14`).
- **Cloudflare Workers Migration & Gateway**: Planned backend migration from Render Free to **Cloudflare Workers (`*.workers.dev`)**, shared Redis/KV cache, multi-provider free AI gateway (`TASK-AI-01..02`), and email alerts (`TASK-SRV-05..06`).
- **UX Polish & Student Rollout**: Full WCAG 2.2 AA design system (`TASK-FE-02`) and live student-club SUS survey (`TASK-USR-01`).
- Interactive task tracking across all cycles: [`docs/tasks/index.html`](./index.html) and [`docs/tasks/task-registry.md`](./task-registry.md).
