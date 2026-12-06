# EXP-0001: Dual-Layer RAG (v2) Baseline Evaluation Protocol (Ragas Framework)

| Field | Value |
| :--- | :--- |
| Experiment ID | `EXP-0001` |
| Related Task | `NT-012` |
| Related Code | `src/acdp/v2/rag_ingest.py`, `src/acdp/v2/rag_eval.py`, `src/acdp/api/services/rag_service.py` |
| Target Phase | Phase 1: TLCN MVP |
| Responsible | Nguyen Van Quang Duy & Do Kien Hung |
| Evaluation Date | `2026-12-06` |

---

## 1. Hypothesis & Objective

We hypothesize that **Dual-Layer RAG** — combining **Silver Clean Markdown** chunks (`SemanticChunker` + Cloudflare Workers AI `@cf/baai/bge-m3`, 1024 dims) with **Gold OBT Metadata Pre-Filtering** (`gold/mart_competition_explorer.parquet` fields such as `domain_groups`, `mode_canonical`, `is_free`, `registration_status`, `team_size_max`) on Qdrant Cloud, synthesized by `gemini-3.5-flash-lite` — outperforms naive dense vector search and lexical BM25 in answering academic competition rules, targeting **Faithfulness $\ge 0.90$**, **Answer Relevance $\ge 0.85$**, **Context Precision $\ge 0.85$**, **Context Recall $\ge 0.80$**, and **Latency $\le 2.5\text{ seconds}$**.

---

## 2. Experimental Setup

### Retrieval Architectures Compared

| System ID | Retrieval Mechanism | Pre-Filtering | Generator |
| :--- | :--- | :--- | :--- |
| **Baseline A (Naive Dense)** | Qdrant Cloud Dense Cosine (`@cf/baai/bge-m3`, `top_k=4`, `score_threshold=0.35`) | None | `gemini-3.5-flash-lite` |
| **Baseline B (Lexical BM25)** | In-memory `BM25Okapi` over the same Qdrant Silver chunk corpus (`top_k=4`) | None | `gemini-3.5-flash-lite` |
| **Proposed C (Dual-Layer + Gold Filter)** | Qdrant Cloud Dense Cosine (`@cf/baai/bge-m3`, `top_k=4`, `score_threshold=0.35`) | Rule-based `infer_gold_filters()` (`is_free`, `mode_canonical`, `registration_status`, `domain_slugs`) with unfiltered fallback | `gemini-3.5-flash-lite` |

### Stratified Benchmark Protocol

From the 20-query ground-truth bank in [`docs/experiments/data/0001-golden-queries.jsonl`](./data/0001-golden-queries.jsonl), `rag_eval.py` selected a balanced stratified subset of **$N = 12$ queries** (`--per-category 3`: `Q01–Q03` `deadline`, `Q06–Q08` `team_size`, `Q11–Q13` `domain_mode`, `Q16–Q18` `prize`) after 2 unmeasured retrieval warm-up queries (`--warmup 2`). All 36 query executions (`12 × 3` systems) completed with `gemini` generation and were scored with zero missing cells (`0/144` nulls) by `RotatingRagasLLM` rotating across 5 independent Google AI Studio project keys (`gemini-3.5-flash-lite`) and Groq (`qwen/qwen3.8-27b`) via Ragas `0.4.4` (`Faithfulness`, `AnswerRelevancy(strictness=1)`, `LLMContextPrecisionWithReference`, `LLMContextRecall`).

---

## 3. Evaluation Metrics & Target Scorecard

| Metric | Scientific Question | Target Score |
| :--- | :--- | :---: |
| **Faithfulness** | Does the answer contain only facts supported by the retrieved context? | $\ge 0.90$ |
| **Answer Relevance** | Is the response directly addressing the user's specific query? | $\ge 0.85$ |
| **Context Precision** | Are the truly relevant rule clauses ranked in the top positions? | $\ge 0.85$ |
| **Context Recall** | Were all necessary conditions retrieved from the rulebook? | $\ge 0.80$ |
| **End-to-End Latency** | Time elapsed from query submission to complete synthesized response | $\le 2500\text{ ms}$ |

---

## 4. Measured Benchmark Results & Analysis

### 4.1. Implemented Evaluation Pipeline & Fixes

Rule-based `infer_gold_filters()` and `build_gold_filter()` in `src/acdp/api/services/rag_service.py` extract `mode_canonical`, `registration_status`, `domain_slugs`, and `is_free` with 0 extra LLM tokens, relaxing automatically to unfiltered search if strict filters return 0 chunks. On Qdrant Cloud, all 7 payload indexes (`metadata.domain`, `metadata.canonical_url`, `metadata.competition_key`, `metadata.domain_slugs`, `metadata.mode_canonical`, `metadata.registration_status`, `metadata.is_free`) are active on `acdp_competitions_bge_m3`. Across `src/acdp/config.py` and `src/acdp/v2/rag_eval.py`, round-robin plus 35-second cooldown rotation spans `GEMINI_API_KEY` and `GEMINI_API_KEY_2..4` alongside Groq fallback, paired with batch-level Ragas checkpoints (`0001-ragas-checkpoint.json`).

### 4.2. Three-System Ablation Scorecard (`N = 12` Stratified, `36` Evaluated Rows)

| System | Faithfulness | Answer Relevance | Context Precision | Context Recall | URL Recall | Citation Rate | Latency P50 / P95 / P99 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline A (Naive Dense)** | **0.6964** | 0.7076 | **0.3750** | **0.2500** | **0.7083** | **1.0000** | 1752.5 / **2099.3** / **2167.1** |
| **Baseline B (BM25)** | 0.6450 | 0.3588 | 0.2083 | 0.1667 | 0.5000 | 0.6667 | **999.5** / 1721.1 / 1891.4 |
| **Proposed C (Dual-Layer + Gold Filter)** | 0.6583 | **0.7124** | 0.3125 | **0.2500** | **0.7083** | **1.0000** | 1724.0 / 2265.1 / 2277.8 |

### 4.3. Per-Category Ragas Breakdown (Baseline A vs BM25 vs Proposed C)

| Category (`n=3` each) | System | Faithfulness | Answer Relevance | Context Precision | Context Recall |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `deadline` (`Q01–Q03`) | A | **0.4667** | 0.6075 | **0.2778** | **0.3333** |
| `deadline` (`Q01–Q03`) | B | 0.4111 | 0.0000 | 0.0000 | 0.0000 |
| `deadline` (`Q01–Q03`) | C | 0.4167 | **0.6099** | **0.2778** | **0.3333** |
| `team_size` (`Q06–Q08`) | A | **0.8333** | 0.6494 | **0.7222** | **0.6667** |
| `team_size` (`Q06–Q08`) | B | **0.8333** | 0.6051 | 0.6667 | **0.6667** |
| `team_size` (`Q06–Q08`) | C | 0.5778 | **0.6565** | 0.6389 | **0.6667** |
| `domain_mode` (`Q11–Q13`) | A | 0.6850 | **0.7425** | 0.0000 | 0.0000 |
| `domain_mode` (`Q11–Q13`) | B | **0.6926** | 0.5385 | 0.0000 | 0.0000 |
| `domain_mode` (`Q11–Q13`) | C | 0.6806 | 0.7224 | 0.0000 | 0.0000 |
| `prize` (`Q16–Q18`) | A | 0.8005 | 0.8312 | **0.5000** | 0.0000 |
| `prize` (`Q16–Q18`) | B | 0.6429 | 0.2916 | 0.1667 | 0.0000 |
| `prize` (`Q16–Q18`) | C | **0.9583** | **0.8607** | 0.3333 | 0.0000 |

### 4.4. Scientific Interpretation & Gap Diagnosis for `TASK-QA-07`

1. Both dense architectures (`A` and `C`) outperform lexical `BM25 (B)` on Answer Relevance (`0.7076` and `0.7124` vs `0.3588`, a `+35.4 pp` margin), URL Recall (`0.7083` vs `0.5000`), and Citation Rate (`1.0000` vs `0.6667`). Lexical BM25 scored `0.0000` across Relevance, Precision, and Recall on `deadline` queries.
2. Proposed System `C` recorded `1724.0 ms` P50 and `2265.1 ms` P95 (`2277.8 ms` P99), staying below the `2500 ms` target SLA.
3. Three root causes explain why Context Precision (`0.3125`) and Context Recall (`0.2500`) fell short of the `0.85` / `0.80` targets. In `prize` (`Q16`, `Q18`), System `C` reached `0.9583` Faithfulness and `1.0` URL Recall (`qvic.vn`, `challenge.zalo.ai`) yet scored `0.0000` Context Recall because ground-truth references express normalized VND (`2.540.000.000 VNĐ`, `304.800.000 VNĐ`) from Gold OBT while Silver Markdown chunks state raw USD (`$100,000`, `$12,000`). In `domain_mode` (`Q11–Q13`), semantic retrieval at `top_k=4` cannot exhaustively list all qualifying competitions without querying DuckDB Gold SQL (`mart_competition_explorer`). Finally, `infer_gold_filters()` lacks `competition_key` extraction (causing `RMIT Hackathon 2026` vs `RMIT Hack-A-Venture 2026` overlap in `Q03`), and valid DIR-004 abstentions (`Q01`, `Q08`) score `0.0` Answer Relevance in Ragas.
4. For `TASK-QA-07` and Phase 2 `TASK-SRV-04`, the pipeline should inject Gold OBT structured facts (`total_prize_vnd`, `registration_deadline_raw`, `team_size_min/max`, `registration_status`) directly into synthesis prompts, add `competition_key` entity matching to `infer_gold_filters()`, and evaluate positive vs negative-abstention queries under separate gates.

---

## 5. Search Provenance & References (DIR-020)

| Search Query | Reference Title | Canonical Source URL |
| :--- | :--- | :--- |
| `Ragas 0.4 evaluate faithfulness context_precision context_recall answer_relevancy 2026` | Ragas Evaluation Framework Documentation | <https://docs.ragas.io/> |
| `Qdrant payload indexing and filtering concepts` | Qdrant Payload Indexing & Filtering Documentation | <https://qdrant.tech/documentation/concepts/indexing/> |
| `Google AI Studio Gemini API free tier rate limits RPM RPD 2026 flash lite` | Gemini API Rate Limits Documentation | <https://ai.google.dev/gemini-api/docs/rate-limits> |
| `Cloudflare Workers AI bge-m3 embedding model 1024 dimensions` | Cloudflare Workers AI `@cf/baai/bge-m3` Model Card | <https://developers.cloudflare.com/workers-ai/models/bge-m3/> |
