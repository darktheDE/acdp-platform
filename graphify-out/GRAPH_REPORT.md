# Graph Report - acdp-platform  (2026-11-29)

## Corpus Check
- 272 files · ~391,381 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 13 file(s) not represented in the graph (top: (none) 6, .example 1, .api 1)

## Summary
- 2922 nodes · 5776 edges · 192 communities (150 shown, 42 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 326 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `83f6b258`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- discovery.py
- Analytics API Router
- silver_transform.py
- Ollama Validation Bridge
- JWT Auth & Seeding
- data_contracts.py
- gold_star_schema.py
- routers/admin.py
- Cloud Environment Config
- V2 Pydantic Schemas
- Next.js Web Dependencies
- Student Profile Router
- Deliverable: Entity Resolution & Khử trùng Cuộc thi Đa nguồn, Đa mùa giải (`TASK-DQ-04`)
- config.py
- crawl_urls_to_bronze
- RAG Chat Router
- Bronze Storage Evaluation
- rag_eval.py
- qa03_validation.py
- Web App Layout & Fonts
- RFC-0001 & BI Boundary
- Admin UI & API Client
- Web Portal Pages
- build_gold_star_schema
- cloud_ops.py
- _retrieve_context_points
- build_async_engine
- re
- Doc Drift Auditor
- Two-Tier Gold & RAG
- CompetitionExtractionResult
- test_gold_star_schema.py
- Competition Cards & Detail
- Analytics Dashboard Page
- test_profile.py
- R2 CV PDF Storage
- Qdrant Vector Store
- bronze_validate.py
- re
- re
- V1 LLM Extraction
- duckdb_client.py
- TypeScript Compiler Config
- TLCN Thesis Report
- test_app_config_qdrant_resolution_and_env_example
- build_gold_star_schema
- test_g4_llm_max_output_tokens_capped_at_600
- Silver Progress Presentation
- TASK-SLV-01: Hybrid DE vs LLM Extraction Study
- Prefect Medallion Flow
- CloudflareWorkersAIEmbeddings
- sync_tasks.py
- R2 & Backup Env Vars
- middleware/security.py
- test_qa01_tech_decision_audit.py
- Deliverable: Data Contract & Quality Gate Tự động giữa Các Layer (`TASK-DQ-03`)
- Academic Research Skill
- validate_delivery_package
- Deliverable: Xây dựng Golden Dataset & Đo Độ chính xác Trích xuất Lớp Bạc theo Từng Field
- test_bronze_validation_dq01.py
- dependencies.py
- upload_to_bronze_with_result
- run_silver_transform
- Docker Compose Services
- Cloudflare Workers Embeddings
- test_bronze_storage.py
- Competitions Explorer Page
- Deliverable: Validate Lớp Đồng (Bronze) — Tính đầy đủ, Bất biến, Truy vết Nguồn gốc & Idempotent Re-crawl
- SPEC-0003: Gold Layer Kimball Star Schema & Data Marts
- Profile Request Validation
- evaluate_predictions
- test_qa03_persona_validation.py
- rag_ingest.py
- test_silver_schema.py
- Anti-Slop Scientific Skill
- Docker Build & Profiles
- Web Container Env Config
- test_silver_eval_dq02.py
- test_silver_schema.py
- Postgres Container Env
- main.py
- Thesis Formatting Validator
- Prefect Container Config
- Architecture Diagram Core
- GitHub Actions Steps
- PercentileSemanticChunker
- Weekly pg_dump Workflow
- httpx
- RetrievedChunk
- Container Resource Limits
- Metabase Container Env
- Qdrant Container Config
- Medallion Layer Deliverables
- Keep-Alive & DQ Workflow
- Deliverable: Xác thực nhu cầu và schema theo Persona, đối chuẩn nền tảng và tham vấn GVHD (`TASK-QA-03`)
- TASK-DQ-01-bronze-validation-report.md
- Full Cloud Stack Summary
- ADR-0002 Free-Tier Cloud
- Security Gates & HF-01
- Literature & SOTA Matrix
- test_health_and_analytics.py
- Container Healthchecks
- compute_cases_sha256
- VectorRAG & GraphRAG
- _attach_crawler_patches
- test_rag_eval.py
- Feasibility & T01 Review
- NT-014 Academic Competition Landscape Survey & Adaptive Ingestion
- 4_analytics_gold.py
- NT-012-dual-layer-rag-and-ragas-harness.md
- AGENTS.md Universal AI Agent Operating Contract
- Web Sprint 02 Deliverables
- test_rag_and_openapi.py
- test_data_contracts_dq03.py
- Deliverable Template & Runbook
- Local Dev & Admin Docs
- get_admin_openapi
- Cloud & Infra Deliverables
- Workflow Input Parameters
- Weekly Backup Job Config
- _attach_crawler_patches
- Vercel Proxy & TTL Cache
- Gemini Workspace Directives
- api_client
- .analyze_text
- _sync_query_rag
- Academic & Ops Layer
- test_keep_alive_workflow_pg_dump_url_and_backup
- silver_eval.py
- extract_deterministic_signals
- _deduplicate_competition_payloads
- health.py
- Claude Code Guardrails
- PostCSS Configuration
- Web Favicon SVG
- Team Role Matching
- ACDP Architecture Diagram
- R2 & DuckDB Core
- Deliverables Ledger Sync
- datetime
- quality
- ADR-0001 Inception Stack
- ADR-0002 Cloud Defense
- TLCN vs KLTN Phases
- 3-Tier Discovery Layer
- personas
- DIR-011 Tabula Rasa
- DIR-012 Temporal Anchor
- DIR-015 Lean TLCN Scope
- DIR-017 Zero Doc Drift
- DIR-023 TLCN-KLTN Tiering
- ACDP Package Stub
- _InMemoryR2Stub
- bronze_crawl.py
- refresh_admin_caches
- competitor_field_benchmark
- metadata
- parse_date_value
- RuleResult
- chatbot_ollama_integration.py
- acdp-silver-competition.odcs.yaml
- business_questions
- properties
- EntityResolutionReport
- evaluate_from_r2
- servers
- AppConfig
- _select_bronze_snapshots
- schema
- slaProperties
- get_gold_mart_cache_stats
- description
- team
- advisor_consultation_log
- qa03-personas-and-business-questions.yaml
- run_gold_pipeline
- .get_storage_options
- html_to_clean_markdown
- user_journey
- test_duckdb_native_similarity_audit_and_end_to_end_silver_gold
- test_star_schema_bridge_allocation_and_edge_cases

## God Nodes (most connected - your core abstractions)
1. `User` - 49 edges
2. `environment` - 48 edges
3. `AppConfig` - 46 edges
4. `Competition` - 43 edges
5. `build_gold_star_schema()` - 27 edges
6. `parse_date_value()` - 24 edges
7. `run_silver_transform()` - 23 edges
8. `build_gold_star_schema()` - 22 edges
9. `validate_silver_records_pydantic()` - 22 edges
10. `normalize_canonical_url()` - 21 edges

## Surprising Connections (you probably didn't know these)
- `3.2. Kết quả kiểm chứng Re-crawl 2 lần liên tiếp & Khóa bất biến R2 (`codetour.org`)` --references--> `upload_to_bronze_with_result()`  [INFERRED]
  docs/deliverables/TASK-DQ-01-bronze-validation-report.md → src/acdp/v2/bronze_crawl.py
- `3.1. Kết quả Khử trùng trên Fixture Chuẩn & Dữ liệu Live Cloudflare R2 (Phương án A — Chỉ đọc)` --references--> `audit_local_source()`  [INFERRED]
  docs/deliverables/TASK-DQ-04-entity-resolution-and-dedup.md → src/acdp/v2/data_contracts.py
- `2.2. Quy ước Tính điểm cho Trường Nullable & Dữ liệu Lồng nhau` --references--> `score_bipartite_array()`  [INFERRED]
  docs/deliverables/TASK-DQ-02-silver-golden-dataset-accuracy.md → src/acdp/v2/silver_eval.py
- `2.2. Luật So khớp 5 Tầng & Cơ chế Chống Gộp Nhầm` --references--> `_SeasonConsistentUnionFind`  [INFERRED]
  docs/deliverables/TASK-DQ-04-entity-resolution-and-dedup.md → src/acdp/v2/entity_resolution.py
- `_dirty_extract()` --calls--> `CompetitionExtractionResult`  [INFERRED]
  tests/test_data_contracts_dq03.py → src/acdp/v2/schemas.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **ACDP v2 Medallion Lakehouse & Serving Flow** — readme_three_tier_discovery, readme_bronze_layer, readme_silver_layer, readme_gold_layer, readme_dual_layer_rag, readme_serving_web_oltp, readme_cloud_ops [EXTRACTED 1.00]
- **ACDP Agent Governance & Prompt Execution Standards** — docs_frameworks_agent_skill_engineering_spec_doc, docs_frameworks_prompt_execution_framework_doc, docs_frameworks_team_directives_doc [EXTRACTED 1.00]
- **AI Agent Governance & Workspace Contracts** — agents_operating_contract, claude_standing_brief, gemini_workspace_rules, agents_skills_readme_registry [EXTRACTED 1.00]
- **Cycle 06 Medallion v2 Pipeline (Discovery -> Silver -> Two-Tier Gold -> Dual-Layer RAG)** — docs_deliverables_task_ing_03_three_tier_discovery_implementation_discovery_v2_module, docs_deliverables_task_slv_01_hybrid_de_vs_llm_extraction_study_deterministic_sandwich, docs_deliverables_task_slv_02_silver_schema_and_parquet_validation_visual_dossier_dossier, docs_deliverables_task_gld_02_two_tier_gold_and_dual_layer_rag_implementation_v2_gold_star_schema, docs_deliverables_task_gld_01_kimball_star_schema_audit_and_alternatives_dual_layer_rag [EXTRACTED 1.00]
- **Pre-Deployment OWASP Security, RBAC Admin & Student UX Cleanup** — docs_deliverables_task_sec_00_pre_deployment_security_and_owasp_report_gates_g1_g8, docs_deliverables_task_sec_02_rbac_admin_api_and_portal_implementation_admin_router, docs_deliverables_task_hf_01_fe_ux_cleanup_and_root_sync_deliverable [EXTRACTED 1.00]
- **Core Team Standing Directives** — agents_dir_011_tabula_rasa, agents_dir_012_temporal_grounding, agents_dir_015_lean_tlcn_stack, agents_dir_016_oltp_olap_split, agents_dir_017_atomic_decision_sync, agents_dir_018_in_repo_tasks, agents_dir_022_v2_pipeline_scope, agents_dir_023_tlcn_kltn_tiering, agents_dir_024_delivery_gate [EXTRACTED 1.00]
- **DIR-018 In-Repo Task Synchronization Artifacts** — docs_tasks_task_registry_in_repo_task_registry, docs_tasks_task_registry_tasks_data_json, docs_tasks_task_registry_index_html, agents_skills_repo_task_manager_scripts_sync_tasks [EXTRACTED 1.00]
- **GraphRAG Extraction Pipeline** — docs_assets_arch_chunking, docs_assets_arch_llm_gliner, docs_assets_arch_ontology_triples, docs_assets_arch_knowledge_graph [EXTRACTED 1.00]
- **Medallion Data Pipeline Flow** — docs_assets_arch_competition_sources, docs_assets_arch_bronze_layer, docs_assets_arch_silver_layer, docs_assets_arch_gold_layer, docs_assets_arch_serving_layer [EXTRACTED 1.00]
- **Bronze Object Storage Candidates Evaluated** — docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_local_posix, docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_seaweedfs, docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_minio, docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_cloudflare_r2 [EXTRACTED 1.00]
- **Open Table Format Candidates Evaluated** — docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_delta_lake, docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_apache_iceberg, docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_lance_format, docs_deliverables_nt_018_bronze_storage_and_table_format_evaluation_apache_hudi [EXTRACTED 1.00]
- **Silver v2 Deterministic Sandwich, Schema v2 (G1-G8), Explicit ZSTD Parquet & RAG Ingest** — docs_deliverables_task_slv_02_silver_schema_and_parquet_validation_doc, docs_deliverables_task_slv_03_hybrid_sandwich_and_rag_silver_implementation_doc, docs_deliverables_task_slv_04_silver_schema_v2_and_parquet_implementation_doc, docs_experiments_0001_rag_baseline_evaluation_doc [EXTRACTED 1.00]
- **Traditional VectorRAG Pipeline** — docs_assets_arch_chunking, docs_assets_arch_embedding, docs_assets_arch_vectordb, docs_assets_arch_llm [EXTRACTED 1.00]
- **Cycle 07 Full Cloud Free-Tier Infrastructure Tasks** — docs_tasks_task_registry_task_cld_04, docs_tasks_task_registry_task_cld_05, docs_tasks_task_registry_task_cld_06, docs_tasks_task_registry_task_cld_07 [INFERRED 0.95]
- **Cycle 06 v2 Medallion Pipeline Tasks** — docs_tasks_task_registry_task_ing_03, docs_tasks_task_registry_task_brz_02, docs_tasks_task_registry_task_slv_03, docs_tasks_task_registry_task_slv_04, docs_tasks_task_registry_task_gld_02 [INFERRED 0.95]

## Communities (192 total, 42 thin omitted)

### Community 0 - "discovery.py"
Cohesion: 0.06
Nodes (32): apply_conditional_http_checks(), build_seed_candidates(), canonicalize_url(), compute_relevance_score(), _contains_keyword(), deduplicate_and_rank(), DiscoveredCandidate, DiscoveryManifest (+24 more)

### Community 1 - "Analytics API Router"
Cohesion: 0.08
Nodes (26): get_duckdb(), get_analytics_overview(), get_analytics_seasonality(), get_competition_detail(), list_competitions(), AnalyticsDashboardDTO, DomainMetricDTO, KpiOverviewDTO (+18 more)

### Community 2 - "silver_transform.py"
Cohesion: 0.16
Nodes (10): apply_post_llm_guards(), _canonical_domain(), _contains_tech_term(), evaluate_pre_llm_scope(), _has_school_only_audience(), is_media_or_aggregator_url(), main(), _parse_args() (+2 more)

### Community 3 - "Ollama Validation Bridge"
Cohesion: 0.08
Nodes (14): check_cli(), check_endpoint(), main(), run_all_tests(), test_dns_resolution(), test_single_url_verification(), test_url_cleaning(), generate_markdown_report() (+6 more)

### Community 4 - "JWT Auth & Seeding"
Cohesion: 0.09
Nodes (17): UserSession, get_me(), login(), logout(), refresh_tokens(), register(), _set_refresh_cookie(), _to_profile() (+9 more)

### Community 5 - "data_contracts.py"
Cohesion: 0.10
Nodes (21): _arrow_tables_to_raw_dicts(), audit_local_source(), audit_r2_silver_and_gold(), _build_arrow_tables_from_raw_dicts(), _build_gate_report(), _check_anti_noise_url_c03(), _check_official_url_c02(), _check_scope_c08() (+13 more)

### Community 6 - "gold_star_schema.py"
Cohesion: 0.09
Nodes (19): _audit_downstream_traceability(), build_metabase_r2_init_sql(), build_motherduck_r2_init_sql(), _competition_richness_score(), _compute_competition_total_prize_vnd(), _deduplicate_competition_payloads(), export_gold_parquet_and_sync_r2(), export_silver_parquet() (+11 more)

### Community 7 - "routers/admin.py"
Cohesion: 0.24
Nodes (8): _to_admin_user_dto(), update_admin_user(), AdminCacheRefreshDTO, AdminCacheRefreshRequest, AdminTelemetryDTO, AdminUserDTO, AdminUsersSummaryDTO, AdminUserUpdateRequest

### Community 8 - "Cloud Environment Config"
Cohesion: 0.05
Nodes (40): environment, ADMIN_EMAILS, BRONZE_STORAGE_BACKEND, CHAT_MODEL, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN, CORS_ORIGIN_REGEX, CORS_ORIGINS (+32 more)

### Community 9 - "V2 Pydantic Schemas"
Cohesion: 0.11
Nodes (7): resolve_date_sk(), clean_placeholder(), _clean_string_list(), parse_date_value(), PrizeTier, TimelineStage, _make_valid_comp()

### Community 10 - "Next.js Web Dependencies"
Cohesion: 0.07
Nodes (37): dependencies, lucide-react@^0.511.0, next@^16.4.0, react@^19.1.0, react-dom@^19.1.0, react-is@^19.1.0, recharts@^2.15.3, devDependencies (+29 more)

### Community 11 - "Student Profile Router"
Cohesion: 0.12
Nodes (15): User, UserProfile, _compute_completeness(), delete_my_cv_pdf(), download_student_cv_pdf(), get_my_profile(), _get_or_create_profile(), get_public_profile() (+7 more)

### Community 12 - "Deliverable: Entity Resolution & Khử trùng Cuộc thi Đa nguồn, Đa mùa giải (`TASK-DQ-04`)"
Cohesion: 0.09
Nodes (18): 1. Tóm tắt điều hành & Ma trận Kiểm chứng 3 Trục, 2.1. Quy chuẩn Khóa Tự nhiên (`natural_key`) & Khóa Thực thể (`competition_key`), 2.2. Luật So khớp 5 Tầng & Cơ chế Chống Gộp Nhầm, 2. Thiết kế Khóa Tự nhiên & Pipeline Entity Resolution 5 Bước, 3.1. Kết quả Khử trùng trên Fixture Chuẩn & Dữ liệu Live Cloudflare R2 (Phương án A — Chỉ đọc), 3.2. Benchmark Mở rộng Theo Quy mô (`10` $\rightarrow$ `500` bản ghi): Temporal Blocking vs Naive vs DuckDB SQL, 3. Benchmark & Kết quả Kiểm chứng Thực nghiệm, 4. Quyết định Kiến trúc & Điểm Nhấn Phản biện Hội đồng (+10 more)

### Community 13 - "config.py"
Cohesion: 0.07
Nodes (11): seed_local_users(), SavedCompetition, utc_now(), get_db_session(), require_admin(), require_lecturer_or_admin(), delete_bookmark(), list_bookmarks() (+3 more)

### Community 14 - "crawl_urls_to_bronze"
Cohesion: 0.22
Nodes (6): crawl_urls_to_bronze(), extract_primary_http_status(), package_bronze_html(), _resolve_embedding_provider(), _resolve_query_provider(), _single_page_fallback()

### Community 15 - "RAG Chat Router"
Cohesion: 0.11
Nodes (16): ChatMessage, ChatSession, delete_chat_session(), _handle_rag_chat(), list_chat_sessions(), list_session_messages(), rag_chat(), rag_query_alias() (+8 more)

### Community 16 - "Bronze Storage Evaluation"
Cohesion: 0.07
Nodes (26): Planned ADR-0003 (Bronze Storage & Table Format), Apache Hudi (Rejected, JVM/Spark Dependent), Apache Iceberg (pyiceberg), ACDP Bronze Layer, Cloudflare R2 (Zero Egress Fees), Crawl4AI + Playwright Web Crawler, Data Swamp Risk, Delta Lake (delta-rs / deltalake 0.25+ & delta-kernel-rs) (+18 more)

### Community 17 - "rag_eval.py"
Cohesion: 0.13
Nodes (13): docs/experiments/data/0001-golden-queries.jsonl, RetrievalConfig, retrieve_contexts(), _build_ragas_evaluators(), load_golden_dataset(), main(), _parse_args(), _percentile() (+5 more)

### Community 18 - "qa03_validation.py"
Cohesion: 0.09
Nodes (18): _create_data_marts(), _create_star_schema_ddl(), verify_analytics(), AdvisorConsultationEntry, AdvisorConsultationLog, AdvisorSignOffItem, audit_r2_benchmarked_fill_rates(), BusinessQuestionSpec (+10 more)

### Community 19 - "Web App Layout & Fonts"
Cohesion: 0.15
Nodes (17): beVietnam, jakarta, jetbrainsMono, metadata, RootLayout(), LogoFull(), LogoMark(), LogoMonochrome() (+9 more)

### Community 20 - "RFC-0001 & BI Boundary"
Cohesion: 0.07
Nodes (24): PercentileSemanticChunker (Pure Python, 0 DeprecationWarnings), Qdrant v1.20.2 & PG 17+/18.7 Compatibility, RFC-0001 Implementation Report (TASK-QA-01), Offline Unit Tests (61/61 Passed) & Zero Doc Drift (116 Files), Core Profile RAM Budget (1,408 MB, -26.7% vs 1,920 MB), Qdrant Failover Rebuild from R2 (RTO < 60s via acdp.v2.rag_ingest), TASK-CLD-01 Visual Dossier (HTML), Tier 3: Metabase Docker (--profile bi, On-Demand Local Only, 0 MB Default) (+16 more)

### Community 21 - "Admin UI & API Client"
Cohesion: 0.08
Nodes (30): buildCompetitionScopes(), CopilotPage(), dynamic, metadata, CompetitionScopeOption, CopilotWorkspace(), SAMPLE_PROMPTS, UiMessage (+22 more)

### Community 22 - "Web Portal Pages"
Cohesion: 0.12
Nodes (25): AdminPage(), OpenApiPreview, RateLimitBlockEvent, BookmarksPage(), LoginPage(), formatBytes(), HCMUTE_MAJORS, ProfilePage() (+17 more)

### Community 23 - "build_gold_star_schema"
Cohesion: 0.13
Nodes (8): build_gold_star_schema(), classify_competition_domains(), classify_team_profile(), _create_data_marts_and_aliases(), _create_star_schema_ddl(), export_gold_parquet_and_sync_r2(), is_participation_free(), normalize_mode()

### Community 24 - "cloud_ops.py"
Cohesion: 0.16
Nodes (8): _async_keep_alive_and_check_supabase(), check_r2_gold_data_quality(), format_markdown_summary(), keep_alive_and_check_qdrant(), keep_alive_and_check_supabase(), main(), ping_serving_api(), run_oltp_pg_dump_backup()

### Community 25 - "_retrieve_context_points"
Cohesion: 0.21
Nodes (7): build_gold_filter(), _get_embeddings(), infer_gold_filters(), _query_qdrant_with_fallback(), _retrieve_context_points(), test_build_gold_filter_constructs_qdrant_must_conditions(), test_infer_gold_filters_extracts_structured_intents()

### Community 27 - "re"
Cohesion: 0.12
Nodes (14): build_natural_key(), canonicalize_organizers(), compute_competition_key(), extract_edition_number(), extract_season_month(), extract_season_year(), fold_vietnamese(), normalize_canonical_url() (+6 more)

### Community 28 - "Doc Drift Auditor"
Cohesion: 0.16
Nodes (22): AuditFinding, check_canonical_fact_drift(), check_directive_sync(), check_internal_markdown_links(), check_skill_registry_parity(), _classify_tier(), compute_blast_radius(), discover_skills() (+14 more)

### Community 29 - "Two-Tier Gold & RAG"
Cohesion: 0.12
Nodes (16): TASK-GLD-01: Kimball Star Schema Audit & Alternatives, Dual-Layer RAG (Silver Text + Gold Metadata), Two-Tier Gold Architecture (Kimball Core + OBT Marts), TASK-GLD-01 Visual Dossier (HTML), TASK-GLD-02: Two-Tier Gold & Dual-Layer RAG Implementation, v2/gold_star_schema.py (Two-Tier Gold Builder), TASK-GLD-02 Visual Dossier (HTML), TASK-ING-01: Search Pattern & Free-Tier Crawling Study (+8 more)

### Community 30 - "CompetitionExtractionResult"
Cohesion: 0.10
Nodes (8): CompetitionExtractionResult, InMemoryR2Client, test_deterministic_extraction_jsonld_og_official_links_and_regex(), test_dir022_scope_gate_and_media_partner_dedup(), test_end_to_end_silver_transform_and_rag_ingest_from_silver(), _fake_extract(), test_post_llm_guards_enforce_canonical_url(), test_split_bronze_pages_and_in_ram_clean_markdown()

### Community 31 - "test_gold_star_schema.py"
Cohesion: 0.11
Nodes (6): test_currency_normalization_edge_cases(), test_date_resolution_and_academic_terms(), test_expired_open_status_normalizes_to_closed(), test_fee_and_team_and_domain_classification(), test_motherduck_cli_sql_output(), test_r2_end_to_end_silver_to_gold_zero_local_disk()

### Community 32 - "Competition Cards & Detail"
Cohesion: 0.16
Nodes (18): CompetitionDetailPage(), dynamic, extractHost(), metadata, dynamic, HomePage(), QUICK_FILTERS, BookmarkButton() (+10 more)

### Community 33 - "Analytics Dashboard Page"
Cohesion: 0.20
Nodes (15): CompetitionCardProps, DashboardPage(), dynamic, metadata, ChartCard(), ChartCardProps, DomainBarChart(), MODE_COLORS (+7 more)

### Community 34 - "test_profile.py"
Cohesion: 0.21
Nodes (5): FakeCvStorageService, _register_and_login(), test_profile_pdf_upload_download_delete_and_privacy(), test_profile_requires_auth_and_defaults_for_new_student(), test_profile_upsert_syncs_user_normalizes_skills_and_validates_urls()

### Community 36 - "Qdrant Vector Store"
Cohesion: 0.12
Nodes (8): build_chunker(), chunk_single_document(), clean_markdown(), ensure_collection(), get_vector_store(), ingest(), list_latest_bronze_snapshots(), load_competition_documents()

### Community 37 - "bronze_validate.py"
Cohesion: 0.13
Nodes (17): sanitize_s3_meta_value(), audit_bronze_bucket(), backfill_v2_bronze_metadata(), BronzeObjectAudit, BronzeValidationReport, _classify_bronze_key(), _count_domain_html_objects(), DownstreamTraceabilityAudit (+9 more)

### Community 38 - "re"
Cohesion: 0.10
Nodes (24): audit_near_duplicates_duckdb(), _build_profile(), canonicalize_official_url(), classify_url_authority(), _count_non_null_scalars(), EntityMatchDecision, _EntityProfile, _extract_competitions_from_json_payload() (+16 more)

### Community 39 - "re"
Cohesion: 0.09
Nodes (13): main(), validate_benchmark(), main(), validate_slides(), compute_scorecard(), main(), main(), validate_component() (+5 more)

### Community 40 - "V1 LLM Extraction"
Cohesion: 0.21
Nodes (5): clean_markdown_content(), extract_competition_from_markdown(), parse_bronze_key(), process_bronze_bucket(), upload_to_silver()

### Community 41 - "duckdb_client.py"
Cohesion: 0.16
Nodes (5): _get_or_init_shared_connection(), _hydrate_gold_entities_from_r2(), refresh_duckdb_r2_connection(), reset_duckdb_connection(), invalidate_gold_mart_cache()

### Community 42 - "TypeScript Compiler Config"
Cohesion: 0.11
Nodes (18): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+10 more)

### Community 43 - "TLCN Thesis Report"
Cohesion: 0.13
Nodes (19): BronzeRecord Schema, Four Student Competition Bottlenecks, Gold Dimensional Data Marts, Modular Hybrid RAG & Ragas Evaluation, 4-Layer Lean Medallion Lakehouse Architecture, Báo cáo Tiểu luận Chuyên ngành KTDL, 7 Sample Competitions Bronze Benchmark, SilverCompetitionRecord Schema (+11 more)

### Community 45 - "build_gold_star_schema"
Cohesion: 0.09
Nodes (11): DataContractViolationError, build_gold_star_schema(), _register_date(), _register_organizer(), classify_competition_domains(), classify_organizer_tier(), classify_team_profile(), is_participation_free() (+3 more)

### Community 46 - "test_g4_llm_max_output_tokens_capped_at_600"
Cohesion: 0.16
Nodes (9): answer_with_contexts(), _build_openai_messages(), _fallback_duckdb_gold_search(), _generate_answer_with_fallback(), _generate_with_litellm_router(), _generate_with_openai_compatible(), _get_genai(), _RetrievedPoint (+1 more)

### Community 47 - "Silver Progress Presentation"
Cohesion: 0.11
Nodes (14): Bronze Delta Lake (delta-rs + Zstd L3), Báo Cáo Tiến Độ Lớp Bạc (Silver Layer) Presentation, generate_fingerprint() Deduplication, Lean Medallion Lakehouse Architecture, SilverCompetitionRecord (11 Core Fields, Pydantic v2), Zstandard L3 Compression Benchmark (80.2% Savings), src/acdp/1_crawl_to_bronze.py (upload_to_bronze), src/acdp/2_instruction.py (push_silver_records_to_r2) (+6 more)

### Community 48 - "TASK-SLV-01: Hybrid DE vs LLM Extraction Study"
Cohesion: 0.18
Nodes (9): Vietnam Dedicated Competition Landing Pages Expansion Report (15 Verified URLs), TASK-SLV-02: Silver Schema & Parquet Validation Audit, Normalized Silver Parquet Tables (competitions, prizes, timeline_stages) with Explicit PyArrow Schema, TASK-SLV-04: Silver Schema v2 (G1-G8) & PyArrow Explicit ZSTD Parquet, R2 Silver ZSTD Parquet Outputs (competitions 24x43, prizes 90x10, timeline_stages 89x9), TASK-SLV-04 Visual Dossier (HTML), TASK-SRV-01: Student Mini-CV Profile (/profile) & R2 PDF CV Storage, PostgreSQL OLTP user_profiles Table & Dual CV Support (https:// URL + R2 PDF <= 2MB) (+1 more)

### Community 49 - "Prefect Medallion Flow"
Cohesion: 0.18
Nodes (6): _list_r2_keys(), medallion_lakehouse_flow(), task_build_gold_r2(), task_extract_silver(), task_ingest_bronze(), task_ingest_qdrant()

### Community 50 - "CloudflareWorkersAIEmbeddings"
Cohesion: 0.19
Nodes (3): CloudflareWorkersAIEmbeddings, EmbeddingRateLimitError, _is_rate_limit_error()

### Community 51 - "sync_tasks.py"
Cohesion: 0.11
Nodes (15): embed_json_in_html(), load_tasks_data(), main(), render_task_registry_md(), validate_tasks_data(), TestSyncTasks, Sample Manual Test & Advisor Demo Runbook, Standard Delivery Gate Skill (+7 more)

### Community 52 - "R2 & Backup Env Vars"
Cohesion: 0.17
Nodes (17): AWS_ACCESS_KEY_ID, AWS_ENDPOINT_URL, AWS_REGION, AWS_SECRET_ACCESS_KEY, BUCKET_NAME, OLTP_BACKUP_R2_PREFIX, OLTP_BACKUP_RETENTION_DAYS, POSTGRES_MODE (+9 more)

### Community 53 - "middleware/security.py"
Cohesion: 0.05
Nodes (18): apply_security_headers(), enforce_ai_rate_limit(), extract_client_ip(), get_rate_limit_stats(), _masked_internal_error_response(), MultiTierRateLimiter, RateLimitDecision, register_security_exception_handlers() (+10 more)

### Community 54 - "test_qa01_tech_decision_audit.py"
Cohesion: 0.12
Nodes (6): test_config_r2_exclusive_and_llm_guardrails(), test_deliverable_covers_all_eight_decisions_and_seven_core_components(), test_dir024_and_standard_delivery_gate_synced(), test_docker_compose_zero_latest_and_ram_budget(), test_keep_alive_workflow_daily_and_weekly_backup(), test_rfcs_exist_with_valid_lifecycle_status()

### Community 55 - "Deliverable: Data Contract & Quality Gate Tự động giữa Các Layer (`TASK-DQ-03`)"
Cohesion: 0.12
Nodes (17): 1. Tóm tắt điều hành & Ma trận Kiểm chứng 3 Trục, 2.1. Phân tách 19 Quy tắc Chốt chặn (`14 CRITICAL` vs `5 WARNING`), 2. Kiến trúc Hợp đồng Dữ liệu (ODCS v3.2) & Cơ chế WAP Circuit Breaker, 3.1. Đối chứng Fixture Hợp lệ vs Fixture Vi phạm & Kiểm định Live R2 (Phương án A — Chỉ đọc), 3.2. Chi tiết 5 Bản ghi Vi phạm Lịch sử Phát hiện trên Live Cloudflare R2 (`s3://acdp-lakehouse/silver/`), 3.3. Benchmark Tốc độ Thực thi Tier A (Pydantic v2) vs Tier B (DuckDB SQL), 3. Benchmark & Kết quả Kiểm chứng Thực nghiệm, 4. Luận cứ Phản biện Hội đồng & Quyết định Kiến trúc (+9 more)

### Community 56 - "Academic Research Skill"
Cohesion: 0.14
Nodes (11): Academic Researcher Skill, 4-Step Scientific Execution Protocol, Information Extraction, Lakehouse Architectures, docs/academic/literature-review.md, Retrieval-Augmented Generation (RAG), docs/academic/references.bib, examples/sample_sota_matrix.md (+3 more)

### Community 57 - "validate_delivery_package"
Cohesion: 0.19
Nodes (3): _extract_section(), validate_delivery_package(), TestStandardDeliveryGate

### Community 58 - "Deliverable: Xây dựng Golden Dataset & Đo Độ chính xác Trích xuất Lớp Bạc theo Từng Field"
Cohesion: 0.11
Nodes (17): 1. Tóm tắt điều hành & Ma trận Kiểm chứng 3 Trục, 2.1. Phân tầng 10 Cuộc thi Golden (Scope TLCN 5–10 cuộc thi), 2.2. Quy ước Tính điểm cho Trường Nullable & Dữ liệu Lồng nhau, 2. Thiết kế Golden Dataset, Quy ước Tính điểm & Kiến trúc Đánh giá, 3.1. Bảng Điểm Chi tiết theo Từng Field (21 Trường × 10 Cuộc thi), 3.2. Đối chiếu Deterministic Parser vs Hybrid Silver Pipeline (7 Trường giao nhau), 3.3. Kết quả Cải thiện Before vs After (Phương án A — Vá lỗi Tất định, Không ghi đè R2), 3.4. Bảng Phân loại Nguyên nhân Lỗi (Error Taxonomy `E1–E5`) (+9 more)

### Community 59 - "test_bronze_validation_dq01.py"
Cohesion: 0.08
Nodes (21): _FakeBody, FakeR2Client, _parquet_bytes(), test_bronze_audit_detects_invalid_utf8_and_missing_boundary(), test_bronze_audit_detects_missing_metadata_and_hash_tampering(), test_bronze_audit_detects_uncontrolled_duplicate_and_dangling_silver(), test_bronze_audit_passes_for_compliant_v2_and_downstream_silver_gold(), test_bronze_backfill_preserves_exact_bytes_and_populates_provenance() (+13 more)

### Community 60 - "dependencies.py"
Cohesion: 0.23
Nodes (4): get_current_user(), get_optional_user(), _sync_admin_role_if_listed(), decode_access_token()

### Community 61 - "upload_to_bronze_with_result"
Cohesion: 0.18
Nodes (6): BronzeUploadResult, find_latest_bronze_snapshot(), _normalize_url_for_compare(), _upload_benchmark_report(), upload_to_bronze(), upload_to_bronze_with_result()

### Community 62 - "run_silver_transform"
Cohesion: 0.15
Nodes (8): build_bounded_llm_markdown(), build_llm_user_prompt(), _create_instructor_client(), DeterministicSignals, extract_competition_hybrid(), run_silver_transform(), _upload_silver_extraction(), _upload_silver_markdown()

### Community 63 - "Docker Compose Services"
Cohesion: 0.13
Nodes (14): container_name, image, ports, profiles, restart, user, volumes, services (+6 more)

### Community 64 - "Cloudflare Workers Embeddings"
Cohesion: 0.17
Nodes (3): CloudflareWorkersAIEmbeddings, EmbeddingRateLimitError, _is_rate_limit_error()

### Community 65 - "test_bronze_storage.py"
Cohesion: 0.11
Nodes (7): test_bronze_r2_key_generation_logic(), test_empty_content_check_logic(), test_local_backend_rejected_under_r2_exclusive_policy(), test_markdown_utf8_storage_and_sha256_integrity(), test_upload_to_bronze_r2_and_empty_skip(), test_v2_package_bronze_html_with_boundaries(), test_v2_upload_to_bronze_raw_html_r2_and_empty_skip()

### Community 66 - "Competitions Explorer Page"
Cohesion: 0.18
Nodes (12): CompetitionsPage(), dynamic, FILTER_LABELS, metadata, VALUE_LABELS, DOMAIN_OPTIONS, FilterForm(), FilterSidebar() (+4 more)

### Community 67 - "Deliverable: Validate Lớp Đồng (Bronze) — Tính đầy đủ, Bất biến, Truy vết Nguồn gốc & Idempotent Re-crawl"
Cohesion: 0.12
Nodes (16): 1. Tóm tắt điều hành & Ma trận Kiểm chứng 3 Trục, 2.1. Đặc tả 10 trường Metadata Nguồn gốc trên Cloudflare R2, 2.2. Xử lý tương thích với dữ liệu lịch sử (Phương án A), 2. Thiết kế Siêu dữ liệu Nguồn gốc, Bất biến & Idempotent Re-crawl, 3.1. Bảng đo đạc Trước và Sau Backfill (`s3://acdp-lakehouse/bronze/`), 3.2. Kết quả kiểm chứng Re-crawl 2 lần liên tiếp & Khóa bất biến R2 (`codetour.org`), 3. Benchmark & Kết quả Kiểm chứng Thực nghiệm trên Cloudflare R2, 4. Luận cứ Phản biện Hội đồng & So sánh Open Table Format (Iceberg / Delta Lake) (+8 more)

### Community 68 - "SPEC-0003: Gold Layer Kimball Star Schema & Data Marts"
Cohesion: 0.13
Nodes (26): DIR-022 Student Tech Scope, Official Site Resolution & v2 Pipeline, TASK-HF-01: Frontend UX Cleanup & Root Docs Sync, TASK-HF-01 Visual Dossier (HTML), TASK-QA-01: 3-Axis Technical Decision Audit, TASK-QA-01 Visual Dossier (HTML), ACDP R&D Tasks Hub & 4-Stage Research Lifecycle, T01: Business Analysis, Technical Feasibility & Lean Stack Alignment, T02: Competition Survey & 4-Pillar Generalized Adaptive Ingestion Architecture (+18 more)

### Community 69 - "Profile Request Validation"
Cohesion: 0.26
Nodes (4): _clean_optional_str(), _normalize_tag_list(), ProfileUpdateRequest, _validate_https_url()

### Community 70 - "evaluate_predictions"
Cohesion: 0.19
Nodes (8): classify_error_cause(), _compute_prf(), ErrorInstance, evaluate_deterministic_vs_hybrid(), evaluate_predictions(), FieldMetricSummary, _is_missing_field_value(), score_bipartite_array()

### Community 71 - "test_qa03_persona_validation.py"
Cohesion: 0.09
Nodes (12): test_admin_frontend_security_and_swagger_route(), test_frontend_use_case_ux_enhancements(), test_root_openapi_env_compose_and_readme_are_synced(), _parse_mem_mb(), test_docker_compose_version_pinning_and_profiles(), test_dockerignore_and_dockerfile_api_hardening(), test_cli_verify_writes_json_report(), test_competitor_coverage_thresholds() (+4 more)

### Community 72 - "rag_ingest.py"
Cohesion: 0.16
Nodes (9): enrich_document_with_gold_metadata(), ensure_collection(), ingest(), list_latest_silver_markdown_snapshots(), load_competition_documents_from_silver(), load_gold_explorer_metadata(), load_silver_extraction_index(), main() (+1 more)

### Community 73 - "test_silver_schema.py"
Cohesion: 0.10
Nodes (9): clean_placeholder(), Competition, CompetitionExtractionResult, PrizeTier, TimelineStage, test_competition_creation_and_normalization(), test_competition_extraction_result_container(), test_json_roundtrip_integrity() (+1 more)

### Community 74 - "Anti-Slop Scientific Skill"
Cohesion: 0.18
Nodes (13): detect_ai_slop.py Deterministic Linter, anti-slop-scientific-writer Skill, Hybrid Retrieval Architecture Specification Example, DuckDB vs SQLite Parquet Comparison Example, Catalog of 25 AI Structural Tropes & Anti-Patterns, Scientific Writing & Technical Documentation Style Guide, Banned AI Vocabulary & Scientific Alternatives Lexicon, doc-decision-sync Skill (+5 more)

### Community 75 - "Docker Build & Profiles"
Cohesion: 0.17
Nodes (13): build, container_name, depends_on, extra_hosts, ports, profiles, restart, context (+5 more)

### Community 76 - "Web Container Env Config"
Cohesion: 0.15
Nodes (13): condition, api, INTERNAL_API_URL, NEXT_PUBLIC_API_URL, NODE_OPTIONS, web, container_name, depends_on (+5 more)

### Community 77 - "test_silver_eval_dq02.py"
Cohesion: 0.15
Nodes (6): _make_minimal_dataset(), test_bipartite_array_f1_is_order_insensitive(), test_error_taxonomy_classifier_e1_to_e5(), test_golden_dataset_v1_schema_and_sha256_integrity(), test_nullable_ie_metrics_tp_fp_fn_tn_and_exact_match(), test_option_a_date_parser_and_sidebar_noise_regression()

### Community 78 - "test_silver_schema.py"
Cohesion: 0.11
Nodes (8): test_clean_placeholder(), test_competition_extraction_result_coercion(), test_empty_document_handling(), test_prize_tier_validation(), test_silver_schema_v2_gap_g1_g8_resolved(), test_silver_v2_explicit_pyarrow_zstd_and_timeline_stages(), test_silver_v2_schema_validation_and_g7_rejection(), test_timeline_stage_validation()

### Community 79 - "Postgres Container Env"
Cohesion: 0.17
Nodes (12): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, command, container_name, environment, image, ports (+4 more)

### Community 81 - "Thesis Formatting Validator"
Cohesion: 0.33
Nodes (6): ACDP 4-Tier System Architecture Sample, FIT-HCMUTE Thesis & TLCN Guideline, Thesis Writer Skill, Bug Report Issue Template, Feature Request Issue Template, Pull Request Template

### Community 82 - "Prefect Container Config"
Cohesion: 0.18
Nodes (11): PREFECT_SERVER_API_HOST, PREFECT_UI_API_URL, command, container_name, environment, image, ports, profiles (+3 more)

### Community 83 - "Architecture Diagram Core"
Cohesion: 0.22
Nodes (11): Bronze Layer (n post, plain text), Chatbot (VectorRAG, GraphRAG), Competition Sources (Eureka, ICPC, Hackathon, CTF, Mastering IT, AI Challenge), Dashboard, Gold Layer (metrics), Graph RAG, Serving Layer, Silver Layer (list, metadata, vector matrix) (+3 more)

### Community 84 - "GitHub Actions Steps"
Cohesion: 0.24
Nodes (11): steps, name, run, uses, with, steps, enable-cache, if-no-files-found (+3 more)

### Community 85 - "PercentileSemanticChunker"
Cohesion: 0.31
Nodes (3): build_chunker(), chunk_single_document(), PercentileSemanticChunker

### Community 86 - "Weekly pg_dump Workflow"
Cohesion: 0.20
Nodes (10): run_pg_dump, on, schedule, workflow_dispatch, default, description, required, type (+2 more)

### Community 87 - "httpx"
Cohesion: 0.18
Nodes (3): test_auth_register_login_refresh_rotation_and_reuse_detection(), test_bookmarks_idempotency_and_cross_user_isolation(), test_openapi_31_contract_is_valid()

### Community 88 - "RetrievedChunk"
Cohesion: 0.33
Nodes (4): RetrievedChunk, BM25CorpusRetriever, _tokenize_bm25(), test_bm25_corpus_retriever_ranks_relevant_chunk_first()

### Community 89 - "Container Resource Limits"
Cohesion: 0.22
Nodes (9): deploy, resources, cpus, memory, deploy, deploy, deploy, deploy (+1 more)

### Community 90 - "Metabase Container Env"
Cohesion: 0.22
Nodes (9): AWS_ACCESS_KEY_ID, AWS_ENDPOINT_URL, AWS_REGION, AWS_SECRET_ACCESS_KEY, BUCKET_NAME, JAVA_TOOL_OPTIONS, MB_ANON_TRACKING_ENABLED, MB_DB_FILE (+1 more)

### Community 91 - "Qdrant Container Config"
Cohesion: 0.22
Nodes (9): QDRANT__STORAGE__PERFORMANCE__MAX_SEARCH_THREADS, container_name, environment, image, ports, profiles, restart, volumes (+1 more)

### Community 92 - "Medallion Layer Deliverables"
Cohesion: 0.22
Nodes (9): Bronze Layer, Gold Layer, Silver Layer, NT-012: Dual-Layer RAG (v2) & Ragas Baseline Scorecard, NT-024: Gold Layer Kimball Star Schema & Analytical Data Marts Design, TASK-BRZ-02: Raw Rendered HTML Bronze Implementation (v2/bronze_crawl.py), TASK-GLD-02: Two-Tier Gold (A1-A4) & Dual-Layer RAG Metadata Ingestion, TASK-SLV-03: Hybrid Deterministic Sandwich & Clean Markdown Silver Implementation (+1 more)

### Community 93 - "Keep-Alive & DQ Workflow"
Cohesion: 0.22
Nodes (8): jobs, keep-alive-and-dq-audit, name, runs-on, timeout-minutes, name, permissions, contents

### Community 94 - "Deliverable: Xác thực nhu cầu và schema theo Persona, đối chuẩn nền tảng và tham vấn GVHD (`TASK-QA-03`)"
Cohesion: 0.12
Nodes (16): 1. Tóm tắt điều hành và ma trận kiểm chứng 3 trục, 2. Hồ sơ 3 Persona chuẩn hóa tại HCM-UTE, 3. Ma trận đối chuẩn trường dữ liệu (Devpost vs Unstop vs YBox.vn vs ACDP), 4.1. Độ phủ cấu trúc trường dữ liệu so với 3 nền tảng đối thủ, 4.2. Tỷ lệ điền thực tế của các trường đối chuẩn trên Live Cloudflare R2 (Chỉ đọc, $N = 24$), 4. Benchmark độ phủ đối chuẩn và kiểm toán dữ liệu Live R2, 5. Biên bản tổng hợp tham vấn GVHD (ThS. Trần Quang Khải), 6. Danh mục 24 câu hỏi nghiệp vụ ưu tiên (`BQ-01`..`BQ-24`) (+8 more)

### Community 95 - "TASK-DQ-01-bronze-validation-report.md"
Cohesion: 0.10
Nodes (19): TASK-SLV-01: Hybrid DE vs LLM Extraction Study, TASK-SLV-01 Visual Dossier (HTML), TASK-SLV-03: Hybrid Deterministic Sandwich & Silver RAG Implementation, 4-Step Hybrid Deterministic Sandwich (Extract, Scope Gate DIR-022, Bounded Instructor LLM, Validate & Load), Silver-to-Qdrant RAG Ingest (26 Clean Markdown -> 648 bge-m3 Chunks), TASK-SLV-03 Visual Dossier (HTML), EXP-0001: Dual-Layer RAG (v2) Baseline Evaluation Protocol (Ragas), Dual-Layer RAG (Silver Markdown bge-m3 + Gold OBT Metadata Pre-Filtering + gemini-3.5-flash-lite) (+11 more)

### Community 96 - "Full Cloud Stack Summary"
Cohesion: 0.25
Nodes (8): DIR-016 Web & OLTP/OLAP Split Stack, Bronze Layer (Raw Rendered HTML on Cloudflare R2), Cloud Ops & Weekly pg_dump Backups (GitHub Actions), Dual-Layer RAG & Ragas Evaluation (Qdrant + bge-m3 + Gemini 3.5 Flash Lite), Gold Layer (Two-Tier Kimball Star Schema & DuckDB httpfs), Serving & Web Portal (FastAPI + PostgreSQL 18 + Next.js 16), Silver Layer (Hybrid Deterministic Sandwich & Pydantic/Arrow Schema), 3-Tier Discovery (Sitemap/RSS/GDELT + Search APIs + ETag)

### Community 97 - "ADR-0002 Free-Tier Cloud"
Cohesion: 0.25
Nodes (3): 100% Cloud Free-Tier Stack Matrix, Keep-Alive Automation, Backup & Demo Day Protocol, 3-Tier BI Architecture & MotherDuck Lite

### Community 98 - "Security Gates & HF-01"
Cohesion: 0.40
Nodes (5): TASK-SEC-00: Pre-Deployment Security & OWASP Blueprint, TASK-SEC-00 Visual Dossier (HTML), src/acdp/api/routers/admin.py & SecurityHardeningMiddleware, TASK-SEC-02: RBAC, Admin API & /admin Portal, TASK-SEC-02 Visual Dossier (HTML)

### Community 99 - "Literature & SOTA Matrix"
Cohesion: 0.29
Nodes (7): Armbrust et al. (2021) Medallion Lakehouse, Gao et al. (2023) Modular RAG Survey, Lappas et al. (2009) Expert Team Formation, Lewis et al. (2020) DPR RAG, Sample Literature Review & SOTA Matrix, Xu et al. (2024) LLM Web Extraction, SOTA Academic Venues & Search Protocols

### Community 100 - "test_health_and_analytics.py"
Cohesion: 0.46
Nodes (4): test_analytics_overview_and_seasonality_match_gold_star_schema(), test_competitions_explorer_filters_detail_and_sql_injection_safety(), test_gold_mart_ttl_cache_reduces_repeated_queries_over_95_pct(), test_health_endpoint_reports_db_and_gold_count()

### Community 101 - "Container Healthchecks"
Cohesion: 0.57
Nodes (7): healthcheck, interval, retries, test, timeout, healthcheck, healthcheck

### Community 102 - "compute_cases_sha256"
Cohesion: 0.14
Nodes (7): compute_cases_sha256(), GoldenCase, GoldenDataset, GoldenGroundTruth, GoldenPrize, GoldenStage, load_golden_dataset()

### Community 103 - "VectorRAG & GraphRAG"
Cohesion: 0.29
Nodes (7): Chunking, Embedding, Knowledge Graph, LLM, LLM / GLiNER, Ontology / Triples, VectorDB

### Community 104 - "_attach_crawler_patches"
Cohesion: 0.29
Nodes (3): _attach_crawler_patches(), _resilient_map_query_semantic_space(), _extract_query_list()

### Community 105 - "test_rag_eval.py"
Cohesion: 0.29
Nodes (5): test_golden_dataset_has_20_valid_queries(), test_percentile_semantic_chunker_splits_on_topic_shift_without_deprecation(), embed_documents(), embed_query(), test_summarize_system_scores_aggregates_metrics_and_percentiles()

### Community 106 - "Feasibility & T01 Review"
Cohesion: 0.29
Nodes (5): NT-013 Business & Technical Feasibility Review (T01 Review), Hybrid Ingestion & Silver Entity Resolution, Seed Knowledge First & Aspect-Based Sentiment Analysis (ABSA), docs/rd-tasks/T01.md, Unstructured-to-Structured ELT (5 OLAP Dimensions)

### Community 107 - "NT-014 Academic Competition Landscape Survey & Adaptive Ingestion"
Cohesion: 0.16
Nodes (13): Bảng đăng ký Đề tài Tiểu luận Chuyên ngành, Master Specification & Initialization Prompt, 8-Dimension Survey Matrix of 18 Student Competitions, 4 Student Bottlenecks & ACDP Technical Countermeasures, Academic Grounding (Cho & Garcia-Molina, Chakrabarti, West & Dragut), NT-014 Academic Competition Landscape Survey & Adaptive Ingestion, 4-Pillar Adaptive Ingestion Architecture, 4-Stage Geographic Expansion Roadmap (+5 more)

### Community 108 - "4_analytics_gold.py"
Cohesion: 0.13
Nodes (10): _register_organizer(), build_metabase_r2_init_sql(), classify_organizer_tier(), compute_competition_key(), _compute_competition_total_prize_vnd(), export_silver_parquet(), normalize_canonical_url(), _parse_number_token() (+2 more)

### Community 109 - "NT-012-dual-layer-rag-and-ragas-harness.md"
Cohesion: 0.29
Nodes (6): src/acdp/config.py (Groq qwen3.8-27b & OpenRouter gemma-4-31b), src/acdp/api/services/rag_service.py (Gold OBT Pre-Filtering), NT-012 Dual-Layer RAG & Ragas Harness Visual Dossier, EXP-0001 3-System RAG Ablation (Naive Dense, BM25, Dual-Layer), Qdrant Cloud Vector Index (acdp_competitions_bge_m3, 778 points), EXP-0001 Ragas Target Scorecard

### Community 110 - "AGENTS.md Universal AI Agent Operating Contract"
Cohesion: 0.08
Nodes (33): AGENTS.md Universal AI Agent Operating Contract, competitor-benchmark Skill, UVP Differentiation Matrix, Competitor Profiles & Landscape Teardowns, defense-pitch-builder Skill, ACDP HTML5 Defense Slide Template, ACDP Design Tokens, Frontend Designer Skill (+25 more)

### Community 111 - "Web Sprint 02 Deliverables"
Cohesion: 0.33
Nodes (6): Serving & Web Layer, NT-025: FastAPI Serving Gateway & PostgreSQL 18 OLTP, NT-029: Web Sprint 02 Full-Stack Implementation, TASK-HF-01: Frontend UX Cleanup & Root Docs Sync, TASK-SEC-02: RBAC (Admin/Lecturer/Student), Admin API & /admin Portal, TASK-SRV-01: Student Mini-CV Profile Page (/profile)

### Community 112 - "test_rag_and_openapi.py"
Cohesion: 0.13
Nodes (5): CloudflareBgeM3Embedder, _embed_with_fastembed_fallback(), _is_recoverable_rate_or_server_error(), test_cloudflare_bge_m3_rag_pipeline_and_config(), test_rag_litellm_router_fallback_mode()

### Community 113 - "test_data_contracts_dq03.py"
Cohesion: 0.09
Nodes (11): test_benchmark_runner_outputs_valid_timings(), test_bronze_to_silver_handoff_gate_c12_pass_and_fail(), test_cli_exit_codes_and_json_report_export(), test_gold_pre_publish_gate_c13_c14_catches_row_mismatch_and_bridge_drift(), test_invalid_silver_fixture_trips_all_expected_critical_rules_c01_to_c11(), test_odcs_v32_contract_yaml_valid_and_synced(), test_silver_parquet_dir_audit_pass_and_fail_via_duckdb(), test_valid_silver_fixture_passes_all_critical_rules_with_zero_false_positives() (+3 more)

### Community 114 - "Deliverable Template & Runbook"
Cohesion: 0.40
Nodes (3): Manual Test, CLI Deployment & Advisor Demo Runbook, 7-Section Deliverable Template Structure, docs/tasks/task-registry.md

### Community 115 - "Local Dev & Admin Docs"
Cohesion: 0.40
Nodes (4): Protected Admin Swagger UI (/api/v1/admin/docs), Local (.env.dev) vs Production Environment Separation, React Error #31 Fix (apps/web/lib/api-client.ts), scripts/seed_local_users.py (@acdp.dev Accounts)

### Community 116 - "get_admin_openapi"
Cohesion: 0.18
Nodes (4): get_admin_openapi(), get_admin_swagger_docs(), get_admin_telemetry(), list_admin_users()

### Community 117 - "Cloud & Infra Deliverables"
Cohesion: 0.40
Nodes (5): Cloud & Infra Layer, TASK-CLD-04: Supabase OLTP & DuckDB Direct-on-R2 (s3://), TASK-CLD-05: Cloud Serving API & Vercel Hobby TTL Cache, TASK-CLD-06: GitHub Actions Keep-Alive, pg_dump Backup & LLM/Vector Fallback, TASK-SEC-01: OWASP Top 10 (2025/2026) Hardening & AI Quota Protection

### Community 118 - "Workflow Input Parameters"
Cohesion: 0.40
Nodes (5): public_api_url, default, description, required, type

### Community 119 - "Weekly Backup Job Config"
Cohesion: 0.40
Nodes (5): weekly-oltp-pg-dump-backup, if, name, runs-on, timeout-minutes

### Community 120 - "_attach_crawler_patches"
Cohesion: 0.20
Nodes (5): _attach_crawler_patches(), _resilient_map_query_semantic_space(), _extract_query_list(), main(), upload_to_bronze()

### Community 121 - "Vercel Proxy & TTL Cache"
Cohesion: 0.40
Nodes (5): Dockerfile.api Low-Footprint (UID 1000, PORT=7860, DUCKDB_MEMORY_LIMIT=256MB), GoldMartsTTLCache (TTL=600s, 98.27% Hit Rate, 0.34 ms Overview), TASK-CLD-05 Cloud Serving API, Vercel Proxy & GoldMartsTTLCache, Vercel Hobby Same-Origin Proxy (next.config.ts rewrites() for HttpOnly Cookies), TASK-CLD-05 Visual Dossier (HTML)

### Community 122 - "Gemini Workspace Directives"
Cohesion: 0.50
Nodes (4): 4 Adaptive Execution Pathways (Pathway A/B/C/D), DIR-018 In-Repo Task & Deliverables Management, DIR-024 7-Pillar Standard Delivery & Demo-Ready Gate, GEMINI.md Antigravity-Specific Operational Directives

### Community 125 - ".analyze_text"
Cohesion: 0.17
Nodes (6): AuditReport, main(), print_text_report(), SlopDetector, SlopViolation, TestSlopDetector

### Community 126 - "_sync_query_rag"
Cohesion: 0.28
Nodes (3): RagResponseTTLCache, RagResult, _sync_query_rag()

### Community 127 - "Academic & Ops Layer"
Cohesion: 0.50
Nodes (4): Academic & Ops Layer, RFC-0001: Spec v2 and Cloud Parity Realignment, RFC-0002: KLTN Scale Evolution Triggers, TASK-QA-01: Tech Decision Theory x Practice x Scope Audit

### Community 129 - "silver_eval.py"
Cohesion: 0.23
Nodes (11): compare_scalar_field(), FieldSpec, _items_similar(), _norm_fee_bucket(), _normalize_date_str(), _normalize_tokens(), _normalize_url_key(), _prize_similarity() (+3 more)

### Community 130 - "extract_deterministic_signals"
Cohesion: 0.16
Nodes (7): extract_deterministic_signals(), _extract_json_ld_summary(), _extract_links_from_soup(), _extract_regex_hints(), _is_competition_rules_link(), normalize_url(), _prune_layout_noise()

### Community 131 - "_deduplicate_competition_payloads"
Cohesion: 0.15
Nodes (7): _competition_richness_score(), _deduplicate_competition_payloads(), _extract_batch_sort_key(), load_silver_competitions(), load_silver_competitions_from_r2(), load_silver_competitions_with_source(), parse_silver_key()

### Community 132 - "health.py"
Cohesion: 0.16
Nodes (6): get_duckdb_conn(), health_check(), HealthResponse, check_qdrant_health(), _get_backup_qdrant(), _get_qdrant()

### Community 141 - "datetime"
Cohesion: 0.15
Nodes (5): test_drop_without_official_website_guard(), test_multi_source_and_multi_season_fixture_100_percent_accuracy(), test_rfc3986_url_normalization_and_authority_classification(), test_silver_transform_season_aware_media_partner_dedup(), test_transitive_chaining_across_seasons_is_blocked()

### Community 142 - "quality"
Cohesion: 0.18
Nodes (11): quality, description, engine, id, layer, mustBe, mustBeGreaterThanOrEqualTo, name (+3 more)

### Community 148 - "personas"
Cohesion: 0.18
Nodes (11): personas, key_filters_needed, name, pain_points, persona_id, primary_goals, representative_profile, required_schema_attributes (+3 more)

### Community 161 - "_InMemoryR2Stub"
Cohesion: 0.20
Nodes (3): _InMemoryR2Stub, test_silver_transform_strict_gate_blocks_dirty_record(), _dirty_extract()

### Community 162 - "bronze_crawl.py"
Cohesion: 0.16
Nodes (5): compute_content_sha256(), _load_urls_from_r2_discovery(), main(), _merge_unique_urls(), _parse_args()

### Community 163 - "refresh_admin_caches"
Cohesion: 0.20
Nodes (4): refresh_admin_caches(), get_rag_cache_stats(), invalidate_rag_cache(), test_rag_llm_fallback_chain_and_ttl_cache()

### Community 164 - "competitor_field_benchmark"
Cohesion: 0.20
Nodes (10): competitor_field_benchmark, acdp_status, acdp_targets, category, devpost, field_id, label, persona_ids (+2 more)

### Community 165 - "metadata"
Cohesion: 0.20
Nodes (10): metadata, advisor, authors, downstream_tasks, institution, kltn_survey_handoff, reference_year, scope (+2 more)

### Community 166 - "parse_date_value"
Cohesion: 0.24
Nodes (5): _register_date(), map_academic_term(), parse_date_value(), resolve_date_sk(), resolve_effective_registration_status()

### Community 167 - "RuleResult"
Cohesion: 0.27
Nodes (5): ContractViolation, RuleResult, _run_sql_rule(), validate_bronze_to_silver_handoff(), validate_silver_to_gold_gate()

### Community 169 - "acdp-silver-competition.odcs.yaml"
Cohesion: 0.22
Nodes (8): apiVersion, dataProduct, domain, id, kind, name, status, version

### Community 170 - "business_questions"
Cohesion: 0.22
Nodes (9): business_questions, acceptance_signal, bq_id, downstream_tasks, persona_id, priority, question_vi, target_layers (+1 more)

### Community 171 - "properties"
Cohesion: 0.25
Nodes (8): description, enum, logicalType, name, physicalType, primaryKey, required, properties

### Community 173 - "evaluate_from_r2"
Cohesion: 0.28
Nodes (6): evaluate_from_r2(), main(), _parse_args(), print_report_summary(), _save_report_to_r2(), SilverEvaluationReport

### Community 174 - "servers"
Cohesion: 0.33
Nodes (6): servers, description, format, location, server, type

### Community 176 - "_select_bronze_snapshots"
Cohesion: 0.25
Nodes (5): _extract_det_dict_from_bronze(), is_html_payload(), parse_bronze_key(), _select_bronze_snapshots(), split_bronze_pages()

### Community 177 - "schema"
Cohesion: 0.40
Nodes (5): schema, description, name, physicalName, physicalType

### Community 178 - "slaProperties"
Cohesion: 0.40
Nodes (5): slaProperties, description, property, unit, value

### Community 180 - "description"
Cohesion: 0.50
Nodes (4): description, limitations, purpose, usage

### Community 181 - "team"
Cohesion: 0.50
Nodes (4): team, name, role, username

### Community 182 - "advisor_consultation_log"
Cohesion: 0.29
Nodes (7): advisor_consultation_log, consult_id, feedback_summary, schema_and_architecture_impact, source_ref, status, topic

### Community 183 - "qa03-personas-and-business-questions.yaml"
Cohesion: 0.33
Nodes (5): sign_off_checklist, item_id, statement, status, target_artifacts

### Community 184 - "run_gold_pipeline"
Cohesion: 0.33
Nodes (3): run_gold_pipeline(), verify_analytics(), verify_analytics_from_r2()

### Community 187 - "user_journey"
Cohesion: 0.40
Nodes (5): user_journey, action, expected_outcome, screen, step

## Knowledge Gaps
- **208 isolated node(s):** `acdp`, `Knowledge Graph`, `LLM`, `Hybrid Ingestion & Silver Entity Resolution`, `Seed Knowledge First & Aspect-Based Sentiment Analysis (ABSA)` (+203 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1351 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **42 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppConfig` connect `AppConfig` to `test_keep_alive_workflow_pg_dump_url_and_backup`, `test_bronze_storage.py`, `refresh_admin_caches`, `test_app_config_qdrant_resolution_and_env_example`, `config.py`, `test_g4_llm_max_output_tokens_capped_at_600`, `test_rag_and_openapi.py`, `test_qa01_tech_decision_audit.py`, `cloud_ops.py`, `.get_storage_options`, `build_async_engine`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Are the 36 inferred relationships involving `User` (e.g. with `get_current_user()` and `get_optional_user()`) actually correct?**
  _`User` has 36 INFERRED edges - model-reasoned connections that need verification._
- **What connects `acdp`, `Knowledge Graph`, `LLM` to the rest of the system?**
  _208 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `discovery.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06241519674355495 - nodes in this community are weakly interconnected._
- **Why does `AGENTS.md Universal AI Agent Operating Contract` connect `AGENTS.md Universal AI Agent Operating Contract` to `Thesis Formatting Validator`, `Anti-Slop Scientific Skill`, `sync_tasks.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Should `Analytics API Router` be split into smaller, more focused modules?**
  _Cohesion score 0.07740112994350283 - nodes in this community are weakly interconnected._
- **Why does `SPEC-0002: Lean Data Ingestion & Bronze-to-Silver Extraction` connect `SPEC-0003: Gold Layer Kimball Star Schema & Data Marts` to `TASK-SLV-01: Hybrid DE vs LLM Extraction Study`, `Deliverable: Entity Resolution & Khử trùng Cuộc thi Đa nguồn, Đa mùa giải (`TASK-DQ-04`)`, `Two-Tier Gold & RAG`, `TASK-DQ-01-bronze-validation-report.md`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._