# ACDP: Academic Competition Discovery Platform

An end-to-end data engineering platform that automates student technology competition discovery, stores versioned Medallion layers on Cloudflare R2 (`$0/month`), serves DuckDB Gold OLAP analytics, and provides a source-cited rulebook Q&A portal.

- **Production Web Portal**: [https://acdp-platform.vercel.app](https://acdp-platform.vercel.app) *(Vercel Hobby)*
- **Production API Health**: [https://acdp-api.onrender.com/api/v1/health](https://acdp-api.onrender.com/api/v1/health) *(Render Free)*
- **Current TLCN Snapshot**: `38` Bronze HTML files (`~18 MB`) | `45` standardized Gold competitions (`25` real + `20` derived 2027 demo, `7.84B VND`, `93%` free) | `3` Silver Delta Lake versions (`v0 -> v2`) | `15` Gold Parquets | `488` Qdrant points (`45/45` parity) | `240` pytest | `8/8` OWASP gates

---

## 1. Overview and problem statement

Academic hackathons, AI/Data challenges, cybersecurity CTFs, and coding contests are scattered across organizer websites, university newsrooms, and social media. Each source formats deadlines, prize currencies, and team eligibility differently, forcing students to read unstructured rulebooks manually while advisors lack quantitative trends across academic terms.

ACDP consolidates competition data through a Cloudflare R2 Medallion Lakehouse (`v2`) with Silver Delta Lake (`delta-rs`), serves dimensional marts via DuckDB `httpfs` and FastAPI, isolates transactional user features on PostgreSQL 18 (Supabase), and grounds rulebook answers in Qdrant with direct official-source URL citations.

---

## 2. System architecture and latest diagrams

![ACDP End-to-End Architecture](report-diagrams/acdp_pipeline_v2.png)

**Cloud-Native Full-Stack Topology (`ADR-0002`, `DIR-027`):**

| Layer | Role & Implementation | Reference |
| :--- | :--- | :--- |
| **Lakehouse Storage (`DIR-021`)** | Cloudflare R2 (`bronze/`, `silver/`, `silver/delta/competitions`, `gold/`, `backups/oltp/`) with zero local disk persistence | [`src/acdp/config.py`](src/acdp/config.py) |
| **Serving & Auth (`SPEC-0004`)** | FastAPI OpenAPI 3.1 gateway on **Render Free** reading Gold Parquet via DuckDB `httpfs` (TTL cached) + `silver_competitions_meta` enrichment (`8` Silver fields on detail/one-pager) + Skill-Vector Team Matching ([`team_matching.py`](src/acdp/api/services/team_matching.py)) + Supabase / PostgreSQL 18 OLTP | [`src/acdp/api/main.py`](src/acdp/api/main.py), [`render.yaml`](render.yaml) |
| **Dual-Layer RAG (`TASK-QA-07`, `TASK-FIN-06`)** | Qdrant Cloud Online Hybrid Retrieval (dense `@cf/baai/bge-m3` 1024-dim + pure-Python BM25 RRF + Cloudflare Workers AI `@cf/baai/bge-reranker-base` Cross-Encoder Reranker + Gold metadata pre-filtering) and Gemini 3.5 Flash Lite -> Groq -> OpenRouter `:free` fallback | [`src/acdp/api/services/rag_service.py`](src/acdp/api/services/rag_service.py) |
| **Web Portal (`SPEC-0005`)** | Next.js 16 (`apps/web/`, **Vercel Hobby**) with Tailwind CSS v4, Recharts analytics (`HK1/HK2/Hè`), explorer, bookmarks, Mini-CV, teams with skill-match scoring, A4 print sheet, assistant, and `/admin` | [`apps/web/`](apps/web/) |
| **CI/CD & Cloud Ops (`DIR-025`)** | Main-only GitHub Actions (`4` workflows): 0-secret CI Data Gate, production deploy verification, weekly Discovery refresh, daily keep-alive/DQ checks, and weekly `pg_dump` backup to R2 (Sunday UTC when `SUPABASE_DIRECT_URL` is configured) | [`ci-validation.yml`](.github/workflows/ci-validation.yml), [`deploy-production.yml`](.github/workflows/deploy-production.yml), [`keep-alive.yml`](.github/workflows/keep-alive.yml), [`pipeline-discovery-refresh.yml`](.github/workflows/pipeline-discovery-refresh.yml) |

<details>
<summary><strong>View layer-by-layer architecture diagrams (`report-diagrams/`)</strong></summary>

#### 3-Tier Discovery & Immutable Bronze Layer
![Bronze Discovery Pipeline](report-diagrams/ch2_bronze_discovery_pipeline.png)

#### Silver Hybrid ETL, Entity Resolution & ODCS Gate
![Silver Hybrid Pipeline](report-diagrams/ch2_silver_hybrid_pipeline.png)

#### Gold Kimball Star Schema (4 Dimensions, 3 Facts, 2 Bridges)
![Gold Star Schema ERD](report-diagrams/ch2_gold_star_schema_erd.png)

#### Dual-Layer Semantic RAG Pipeline
![Dual-Layer RAG Pipeline](report-diagrams/ch2_rag_dual_layer_pipeline.png)

#### Serving Gateway & PostgreSQL 18 OLTP ERD (8 Tables)
![Serving & OLTP ERD](report-diagrams/ch2_serving_oltp_erd.png)

#### Orchestration & Automated Operations
![Orchestration & Ops Pipeline](report-diagrams/ch2_orchestration_ops_pipeline.png)

</details>

---

## 3. Medallion pipeline (`v2`) and tech stack

| Lakehouse Tier | Processing Scope & Target | Core Technology | Source Module |
| :--- | :--- | :--- | :--- |
| **3-Tier Discovery** | `18` curated seeds, `5` Vietnam hubs (`ybox`, `khoahoctre`, `vnoi`, `topdev`, `luma`), `2` RSS feeds, stdlib `HTMLParser` fallback + Tavily/Exa/Serper Free Tier + ETag gatekeeper | `httpx` + `defusedxml` + `Pydantic v2` | [`src/acdp/v2/discovery.py`](src/acdp/v2/discovery.py), [`v2/discovery_sources.py`](src/acdp/v2/discovery_sources.py) |
| **Bronze Layer** | Lossless Raw Rendered HTML capture (`*.html` + `ACDP_PAGE_BOUNDARY`) & `DQ-01` immutability checks | `Crawl4AI` + `Cloudflare R2` (`HTTP 412`) | [`src/acdp/v2/bronze_crawl.py`](src/acdp/v2/bronze_crawl.py), [`v2/bronze_validate.py`](src/acdp/v2/bronze_validate.py) |
| **Silver Layer & Delta Lake** | Hybrid deterministic sandwich, clean Markdown, 65-column schema (`8` detail fields enriched in API), 5-stage ER with DuckDB SQL blocking (`n >= 100`, `blocking_engine="auto"`), ODCS v3.2.0 gate & ACID/Time Travel | `Instructor` + `Pydantic v2` + `PyArrow` + `delta-rs` | [`src/acdp/v2/silver_transform.py`](src/acdp/v2/silver_transform.py), [`v2/schemas.py`](src/acdp/v2/schemas.py), [`v2/entity_resolution.py`](src/acdp/v2/entity_resolution.py), [`v2/data_contracts.py`](src/acdp/v2/data_contracts.py), [`v2/delta_storage.py`](src/acdp/v2/delta_storage.py) |
| **Gold Layer (OLAP)** | Two-Tier Kimball Star Schema (`9` core + `6` mart Parquets), dynamic status, ISO `deadline_asc` ordering (`dim_date.full_date`), `22–22–4` week academic seasonality (`HK1 · HK2 · Hè`), `DQ-05` reconciliation & derived demo seed | **DuckDB** (`httpfs` over R2 Parquet) | [`src/acdp/v2/gold_star_schema.py`](src/acdp/v2/gold_star_schema.py), [`v2/gold_validate.py`](src/acdp/v2/gold_validate.py), [`v2/mock_seed.py`](src/acdp/v2/mock_seed.py) |
| **Dual-Layer RAG & Eval** | Clean Markdown + Gold metadata indexing, orphan pruning, Online Hybrid BM25 RRF + `@cf/baai/bge-reranker-base`, Ragas & citation gate | `Qdrant` + `@cf/baai/bge-m3` + `Ragas` | [`src/acdp/v2/rag_ingest.py`](src/acdp/v2/rag_ingest.py), [`v2/rag_eval.py`](src/acdp/v2/rag_eval.py), [`v2/rag_qa07_gate.py`](src/acdp/v2/rag_qa07_gate.py) |
| **Orchestration, Security & CI** | Prefect 3 `v2` flow, run manifests, OWASP `G1–G8` scanner, offline CI gate & live prod verifier | `Prefect 3` + `pytest` + GitHub Actions | [`v2/flow/medallion_pipeline.py`](src/acdp/v2/flow/medallion_pipeline.py), [`v2/run_manifest.py`](src/acdp/v2/run_manifest.py), [`v2/security_audit.py`](src/acdp/v2/security_audit.py), [`v2/ci_data_gate.py`](src/acdp/v2/ci_data_gate.py), [`v2/prod_verify.py`](src/acdp/v2/prod_verify.py) |
| **Serving & Web (OLTP + UI)** | Transactional App DB (accounts, Mini-CV, Skill-Vector Team Matching, A4 print sheet), RBAC `/admin`, neutral public UI branding (`DIR-027`) | `FastAPI` + `PostgreSQL 18` + `Next.js 16` | [`src/acdp/api/services/team_matching.py`](src/acdp/api/services/team_matching.py), [`SPEC-0004`](docs/specs/0004-serving-api-and-oltp-spec.md), [`SPEC-0005`](docs/specs/0005-frontend-design-system-and-ux-spec.md) |
| **Cloud Ops** | Keep-alive pings, Gold/Vector/OLTP DQ checks, weekly Discovery refresh & weekly `pg_dump` backup | `httpx` + `pg_dump` + GitHub Actions | [`src/acdp/v2/cloud_ops.py`](src/acdp/v2/cloud_ops.py), [`.github/workflows/keep-alive.yml`](.github/workflows/keep-alive.yml), [`.github/workflows/pipeline-discovery-refresh.yml`](.github/workflows/pipeline-discovery-refresh.yml) |

*(Legacy `v1` modules [`src/acdp/1_crawl_to_bronze.py`](src/acdp/1_crawl_to_bronze.py), [`2_instruction.py`](src/acdp/2_instruction.py), [`3_ingest_to_qdrant.py`](src/acdp/3_ingest_to_qdrant.py), and [`4_analytics_gold.py`](src/acdp/4_analytics_gold.py) remain preserved per `DIR-022`.)*

---

## 4. Repository layout

```text
acdp-platform/
├── .github/workflows/        # ci-validation.yml, deploy-production.yml, keep-alive.yml, pipeline-discovery-refresh.yml (main-only)
├── apps/web/                 # Next.js 16 + Tailwind CSS v4 + Recharts portal (Student UI + /admin)
├── report-diagrams/          # Architecture, Medallion, ERD & RAG diagrams (PNG + Excalidraw)
├── scripts/                  # seed_local_users.py, build_tlcn_slides.py, export_slides_to_pptx.py
├── src/acdp/
│   ├── api/                  # FastAPI gateway (PG18 OLTP, DuckDB R2 httpfs, Qdrant RAG, RBAC /admin)
│   ├── flows/                # Legacy v1 Prefect 3.x flow (preserved)
│   ├── v2/                   # Production pipeline (discovery, bronze, silver, delta, gold, rag, cloud_ops, flow)
│   ├── 1..4_*.py             # Legacy v1 pipeline scripts (preserved)
│   ├── config.py             # Unified Pydantic v2 AppConfig (R2, PG18, Qdrant, LLM fallback, Rate Limits)
│   └── schemas.py            # v1 Pydantic v2 data contracts
├── tests/                    # Unit, pipeline v2, contracts, security, CI guards & FastAPI integration tests
├── docs/
│   ├── academic/             # Slide_BaoVe_TLCN.pptx, Slide_BaoVe_TLCN.html, KichBan_Va_QA_BaoVe_TLCN.md
│   ├── tasks/                # tasks-data.json, task-registry.md, interactive index.html
│   └── ...                   # Specs (SPEC-0001..0006), ADRs (0001..0002), RFCs, experiments, deliverables
├── FINAL-REPORT.MD           # Comprehensive TLCN manuscript
├── docker-compose.yml        # Local profiles: core (Web+API+PG18), local-backup (Qdrant), pipeline (Prefect)
├── Dockerfile.api            # Slim FastAPI production image (Python 3.13, pre-installed DuckDB httpfs)
├── render.yaml               # Render Free backend service config (main-only auto-deploy)
├── openapi.json              # Exported OpenAPI 3.1 contract for Frontend TypeScript codegen
├── pyproject.toml            # Python dependencies & optional extras (uv)
└── README.md
```

---

## 5. Quickstart

### Step 1: Install dependencies
```bash
# Core API + Runtime + Dev test tools
uv sync

# Full host environment (adds Crawl4AI, Instructor, Delta Lake, Prefect, Ragas)
uv sync --all-extras
```

### Step 2: Configure environment (local dev vs production)
Copy `.env.example` to `.env` for local development (sets `POSTGRES_MODE=local`, `ENVIRONMENT=development`, and `http://localhost:3000` CORS):
```bash
cp .env.example .env
```
For production, never commit secrets locally. Configure `SUPABASE_DATABASE_URL`, `SUPABASE_DIRECT_URL`, `QDRANT_CLUSTER_ENDPOINT`, `QDRANT_API_KEY`, `JWT_SECRET_KEY`, `ADMIN_EMAILS`, and `ENVIRONMENT=production` in **Render Environment Variables** (Backend) and **Vercel Environment Variables** (Frontend).

*(Cloudflare R2 & Workers AI variables: `BUCKET_NAME`, `AWS_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`; LLM fallback: `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`; optional Tier-2 Discovery: `TAVILY_API_KEY`, `EXA_API_KEY`, `SERPER_API_KEY`.)*

### Step 3: Run local stack (Docker or native)

#### Option A: Full-stack via Docker
```powershell
docker compose --profile core up -d --build --pull always --remove-orphans

# Optional: include local Qdrant (:6333)
docker compose --profile core --profile local-backup up -d --build
```

#### Option B: Native local dev (hot-reload)
```powershell
docker compose --profile core up -d postgres
uv run python scripts/seed_local_users.py
uv run uvicorn acdp.api.main:app --reload --host 0.0.0.0 --port 8000
npm --prefix apps/web run dev
```

### Step 4: Verification, `v2` pipeline, Delta Lake CLI & defense slides
```powershell
# 1. Lint, tests & frontend build
uv run ruff check src tests scripts
uv run pytest -v
uv run python -m acdp.api.export_openapi --output openapi.json
npm --prefix apps/web run gen:api
npm --prefix apps/web run typecheck
npm --prefix apps/web run build

# 2. Run ACDP v2 Medallion pipeline (Cloudflare R2)
uv run python -m acdp.v2.discovery --include-seeds --check-http
uv run python -m acdp.v2.bronze_crawl --all-sources
uv run python -m acdp.v2.silver_transform --extract
uv run python -m acdp.v2.gold_star_schema --export-silver-r2 --build-gold-r2 --verify
uv run python -m acdp.v2.gold_star_schema --silver-delta-uri s3://acdp-lakehouse/silver/delta/competitions --verify
uv run python -m acdp.v2.rag_ingest

# 3. Inspect Silver Delta Lake history, Time Travel & live cloud verification
uv run python -m acdp.v2.delta_storage history --limit 5
uv run python -m acdp.v2.delta_storage compare --from-version 1 --to-version 2
uv run python -m acdp.v2.prod_verify --api-url https://acdp-api.onrender.com --web-url https://acdp-platform.vercel.app

# 4. Rebuild TLCN defense slides (HTML source + native editable PPTX)
uv run python scripts/build_tlcn_slides.py
uv run --with python-pptx python scripts/export_slides_to_pptx.py
```

---

## 6. Phase 2 roadmap (Graduation Thesis / KLTN)

Full task tracking lives in [`docs/tasks/task-registry.md`](docs/tasks/task-registry.md) and [`docs/tasks/index.html`](docs/tasks/index.html).

| Pillar | Planned Scope | Key Task IDs |
| :--- | :--- | :--- |
| **HITL Ingestion & CRUD** | URL-to-Extract draft review workflow, Competition CRUD synced via Silver Delta Lake | `TASK-ING-04`, `TASK-SRV-07` |
| **Multimodal Extraction** | OCR/Vision extraction for poster images and PDF rulebooks | `TASK-ING-05` |
| **Scale, Delta & SCD Type 2** | 100–500 competitions, Delta Lake benchmarks, Gold SCD Type 2, orchestration & observability | `TASK-DLT-01..08`, `TASK-GLD-03`, `TASK-DQ-11..14`, `TASK-EVL-01` |
| **Recommendation & Knowledge** | Deterministic Skill-Vector matching baseline is live in TLCN (`TASK-FIN-06`); ML/embedding ranking, advisor suggestion & past-contest archive remain in KLTN | `TASK-REC-01`, `TASK-KNW-01`, `TASK-SRV-04` |
| **Cloud Cache, AI Gateway & Mail** | Planned backend migration from Render Free to Cloudflare Workers (`*.workers.dev`), shared cloud cache (Redis/KV), quota-aware AI router, OTP auth & deadline email alerts | `TASK-CLD-09..10`, `TASK-AI-01..02`, `TASK-SRV-05..06`, `TASK-OPS-03` |
| **UX, Rollout & SUS Survey** | Production design system (WCAG 2.2 AA), student club pilot & quantitative SUS evaluation | `TASK-FE-01..02`, `TASK-USR-01`, `TASK-DOC-02`, `TASK-KLT-01` |

---

## 7. Contributors and scientific advisor

### Core authors
- Đỗ Kiến Hưng (`23133030@student.hcmute.edu.vn`), Data Engineering, FIT, HCM-UTE ([@darktheDE](https://github.com/darktheDE))
- Nguyễn Văn Quang Duy (`23110086@student.hcmute.edu.vn`), Data Engineering, FIT, HCM-UTE ([@QuangDuyReal](https://github.com/QuangDuyReal))

### Scientific advisor
- ThS. Trần Quang Khải (`khaitq@hcmute.edu.vn`), Bộ môn Hệ Thống Thông Tin, Khoa Công nghệ Thông tin, Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)

---

## 8. License

This repository is licensed under the [MIT License](LICENSE).
