# Deliverable NT-012: Dual-Layer RAG (v2) & Ragas Baseline Scorecard

| Field | Value |
| :--- | :--- |
| **Task ID** | `NT-012` |
| **Cycle / Scope** | `Cycle 03` \| `TLCN (Phase 1)` \| `Serving & Web` |
| **Status** | `Done` |
| **Date** | `2026-12-06` |
| **Companion HTML Dossier** | [`NT-012-dual-layer-rag-and-ragas-harness-visual-dossier.html`](./NT-012-dual-layer-rag-and-ragas-harness-visual-dossier.html) |

---

## 1. Summary of Implemented Changes

### 1.1. Gold OBT Pre-Filtering in Serving RAG (`src/acdp/api/services/rag_service.py`)

Added `RetrievalConfig` and `RetrievedChunk` dataclasses to decouple retrieval from response generation and caching for both production serving and Ragas ablation. Implemented rule-based `infer_gold_filters(message)` (0 extra LLM tokens) extracting structured Gold intents (`is_free`, `mode_canonical`, `registration_status`, `domain_slugs`) and `build_gold_filter()` constructing Qdrant `Filter(must=...)` clauses. If a strict Gold pre-filter returns 0 chunks, `retrieve_contexts()` relaxes automatically to unfiltered vector search while preserving `domain_filter`.

### 1.2. Qdrant Cloud Payload Indexes, Multi-Key Gemini Rotation & Fallback Chain (`src/acdp/config.py`)

Created all 7 payload indexes (`metadata.domain`, `metadata.canonical_url`, `metadata.competition_key`, `metadata.domain_slugs`, `metadata.mode_canonical`, `metadata.registration_status`, `metadata.is_free`) on the live Qdrant Cloud collection `acdp_competitions_bge_m3` (`778` points, `@cf/baai/bge-m3`, 1024 dims). Replaced deprecated Tier-2/Tier-3 models (`qwen/qwen3.8-27b` on Groq and `google/gemma-4-31b-it:free` on OpenRouter) and added `AppConfig.get_gemini_api_keys()` supporting `GEMINI_API_KEY`, `GEMINI_API_KEY_2..4`, and `GEMINI_API_KEYS`. In `rag_service.py`, Tier-1 generation rotates round-robin across configured Gemini keys with a 35-second per-key cooldown on `429` before falling back to Groq and OpenRouter.

### 1.3. Ragas Evaluation Pipeline, Stratified Sampling & Checkpointing (`src/acdp/v2/rag_eval.py`)

Implemented an end-to-end 3-system ablation pipeline comparing **Baseline A** (Naive Dense), **Baseline B** (Lexical BM25 via `rank_bm25` over Qdrant Silver chunks), and **Proposed C** (Dual-Layer Dense + Gold Pre-Filter). Added `RotatingRagasLLM(BaseRagasLLM)` (`--judge auto`) to rotate sync and async Ragas evaluation calls across all configured Gemini keys and Groq, stratified sampling (`--per-category 3` yielding 12 balanced queries across 4 categories), incremental generation checkpointing (`0001-generations-checkpoint.json`), batch-level Ragas scoring checkpoints (`0001-ragas-checkpoint.json`), and deterministic URL recall, citation rate, and P50/P95/P99 latency aggregation (`0001-system-c-scorecard.json`).

---

## 2. Quantitative Benchmarks & Ragas Scorecard

Executed on `2026-12-06` against live Qdrant Cloud (`acdp_competitions_bge_m3`), Cloudflare Workers AI (`@cf/baai/bge-m3`), and `gemini-3.5-flash-lite` over **$N = 12$ stratified queries** (3 per category: `deadline`, `team_size`, `domain_mode`, `prize`; `top_k=4`, `warmup=2`; `36/36` evaluated rows with `0/144` missing metric cells). Full experiment logs are stored in [`docs/experiments/0001-rag-baseline-evaluation.md`](../experiments/0001-rag-baseline-evaluation.md) and [`docs/experiments/data/0001-results.json`](../experiments/data/0001-results.json).

### 2.1. Three-System Ablation Summary (`EXP-0001`)

| System | Faithfulness | Answer Relevance | Context Precision | Context Recall | URL Recall | Citation Rate | Latency P50 / P95 / P99 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline A (Naive Dense)** | **0.6964** | 0.7076 | **0.3750** | **0.2500** | **0.7083** | **1.0000** | 1752.5 / **2099.3** / **2167.1** |
| **Baseline B (Lexical BM25)** | 0.6450 | 0.3588 | 0.2083 | 0.1667 | 0.5000 | 0.6667 | **999.5** / 1721.1 / 1891.4 |
| **Proposed C (Dual-Layer + Gold Filter)** | 0.6583 | **0.7124** | 0.3125 | **0.2500** | **0.7083** | **1.0000** | 1724.0 / 2265.1 / 2277.8 |
| **EXP-0001 Target Threshold** | $\ge 0.90$ | $\ge 0.85$ | $\ge 0.85$ | $\ge 0.80$ | — | $1.0000$ | $\le 2500\text{ ms}$ (P95) |

### 2.2. Per-Category Ragas Breakdown (Proposed System C vs Baselines)

| Category (`n=3` each) | System A (F / AR / CP / CR) | System B (F / AR / CP / CR) | System C (F / AR / CP / CR) | Key Diagnostic Finding |
| :--- | :---: | :---: | :---: | :--- |
| `deadline` (`Q01–Q03`) | 0.4667 / 0.6075 / 0.2778 / 0.3333 | 0.4111 / 0.0000 / 0.0000 / 0.0000 | 0.4167 / **0.6099** / 0.2778 / 0.3333 | BM25 misses date semantics; `Q03` needs `competition_key` slug filter (`RMIT Hackathon` vs `Hack-A-Venture`). |
| `team_size` (`Q06–Q08`) | **0.8333** / 0.6494 / **0.7222** / **0.6667** | **0.8333** / 0.6051 / 0.6667 / **0.6667** | 0.5778 / **0.6565** / 0.6389 / **0.6667** | Valid DIR-004 abstention on `Q08` lowers Ragas `AnswerRelevancy` to `0.0`. |
| `domain_mode` (`Q11–Q13`) | 0.6850 / **0.7425** / 0.0000 / 0.0000 | **0.6926** / 0.5385 / 0.0000 / 0.0000 | 0.6806 / 0.7224 / 0.0000 / 0.0000 | Multi-contest enumeration requires Gold SQL routing rather than `top_k=4` prose chunks. |
| `prize` (`Q16–Q18`) | 0.8005 / 0.8312 / **0.5000** / 0.0000 | 0.6429 / 0.2916 / 0.1667 / 0.0000 | **0.9583** / **0.8607** / 0.3333 / 0.0000 | System C reaches `0.9583` Faithfulness; `0.0` Recall stems from VND Gold reference vs USD raw Silver text. |

### 2.3. Verification & Quality Metrics Summary

| Gate / Suite | Scope | Measured Result |
| :--- | :--- | :--- |
| `tests/test_rag_eval.py` | Gold filter inference, BM25 ranking, stratified sampling, `RotatingRagasLLM`, `AppConfig.get_gemini_api_keys()`, percentile/URL recall math | `10 passed, 1 warning in 6.03s` |
| `tests/api/test_rag_and_openapi.py` (offline) | BGE-M3 config, multi-key Gemini 429 rotation, Groq/OpenRouter fallback, TTL cache, LiteLLM router, OpenAPI 3.1 | `6 passed` (offline suite) |
| `ruff check` | `config.py`, `rag_service.py`, `rag_eval.py`, `test_rag_eval.py`, `test_rag_and_openapi.py` | `All checks passed!` (`0` warnings/errors) |
| Citation Grounding (System C) | Live 12-query output verification against DIR-004 | `100%` (`12/12` responses include source URLs; `0` uncited outputs) |

---

## 3. Manual Test, CLI Deployment & Advisor Demo Runbook

Execute the commands below from the repository root (`D:\Code\final-thesis\acdp-platform`) to verify the offline test suite, inspect the deterministic System C scorecard, or re-run the live Ragas evaluation pipeline.

### Step 1: Run Offline Ragas & Multi-Key Rotation Tests

```powershell
uv run pytest tests/test_rag_eval.py -q
```

Captured terminal output:

```text
..........                                                               [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\ragas\llms\base.py:32
  D:\Code\final-thesis\acdp-platform\.venv\Lib\site-packages\ragas\llms\base.py:32: DeprecationWarning: `langchain-community` is being sunset and is no longer actively maintained. See https://github.com/langchain-ai/langchain-community/issues/674 for details and migration guidance toward standalone integration packages.
    from langchain_community.chat_models.vertexai import ChatVertexAI

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
10 passed, 1 warning in 6.03s
```

### Step 2: Run Live 12-Query Stratified Ablation (or Score From Checkpoint)

```powershell
uv run python -u -m acdp.v2.rag_eval --systems A B C --per-category 3 --top-k 4 --sleep 1.5 --warmup 2 --judge auto --judge-batch-size 6 --resume
# Re-score incomplete rows from saved checkpoint:
uv run python -u -m acdp.v2.rag_eval --from-checkpoint --systems A B C --per-category 3 --top-k 4 --judge auto --judge-batch-size 6
```

Captured terminal output (final `--from-checkpoint` convergence to `36/36` complete rows):

```text
>> Loaded 36 generated records from checkpoint: docs\experiments\data\0001-generations-checkpoint.json
>> Running Ragas judge scoring (judge=auto, batch_size=6)...
>> Loaded 35 scored rows from docs\experiments\data\0001-ragas-checkpoint.json
>> Scored batch 1/1 (saved 36 total scored rows to docs\experiments\data\0001-ragas-checkpoint.json)
>> Saved evaluation results to docs\experiments\data\0001-results.json
{
  "A": {
    "count": 12,
    "faithfulness": 0.6964,
    "answer_relevancy": 0.7076,
    "context_precision": 0.375,
    "context_recall": 0.25,
    "url_recall": 0.7083,
    "citation_rate": 1.0,
    "latency_p50_ms": 1752.5,
    "latency_p95_ms": 2099.3,
    "latency_p99_ms": 2167.1
  },
  "B": {
    "count": 12,
    "faithfulness": 0.645,
    "answer_relevancy": 0.3588,
    "context_precision": 0.2083,
    "context_recall": 0.1667,
    "url_recall": 0.5,
    "citation_rate": 0.6667,
    "latency_p50_ms": 999.5,
    "latency_p95_ms": 1721.1,
    "latency_p99_ms": 1891.4
  },
  "C": {
    "count": 12,
    "faithfulness": 0.6583,
    "answer_relevancy": 0.7124,
    "context_precision": 0.3125,
    "context_recall": 0.25,
    "url_recall": 0.7083,
    "citation_rate": 1.0,
    "latency_p50_ms": 1724.0,
    "latency_p95_ms": 2265.1,
    "latency_p99_ms": 2277.8
  }
}
```

### Step 3: Compute Deterministic System C Scorecard

```powershell
uv run python .agents/skills/experiment-evaluator/scripts/compute_ragas_scorecard.py --input docs/experiments/data/0001-system-c-scorecard.json
```

Captured terminal output (exit code `1` expected because baseline metrics identify gaps for `TASK-QA-07`):

```text
=== RAG Evaluation Scorecard (12 test queries) ===
| Metric | Target | Achieved Mean | Std Dev | Status |
| :--- | :---: | :---: | :---: | :---: |
| **faithfulness** | $\ge 0.90$ | **0.6583** | $\pm 0.2690$ | FAIL [BELOW TARGET] |
| **answer_relevance** | $\ge 0.85$ | **0.7124** | $\pm 0.3505$ | FAIL [BELOW TARGET] |
| **context_precision** | $\ge 0.85$ | **0.3125** | $\pm 0.4635$ | FAIL [BELOW TARGET] |
| **context_recall** | $\ge 0.80$ | **0.2500** | $\pm 0.4523$ | FAIL [BELOW TARGET] |

Overall Status: ATTENTION NEEDED
```

---

## 4. Search Provenance & References (DIR-020)

| Search Query | Resource Title | Canonical Source URL |
| :--- | :--- | :--- |
| `Ragas 0.4 evaluate faithfulness context_precision context_recall answer_relevancy custom LLM embeddings LangchainLLMWrapper 2026` | Ragas Evaluation Framework Documentation | <https://docs.ragas.io/> |
| `Qdrant payload indexing and filtering concepts` | Qdrant Payload Indexing & Filtering Documentation | <https://qdrant.tech/documentation/concepts/indexing/> |
| `Google AI Studio Gemini API free tier rate limits RPM RPD 2026 flash lite` | Google Gemini API Rate Limits Documentation | <https://ai.google.dev/gemini-api/docs/rate-limits> |
| `Cloudflare Workers AI bge-m3 embedding model 1024 dimensions` | Cloudflare Workers AI `@cf/baai/bge-m3` Model Card | <https://developers.cloudflare.com/workers-ai/models/bge-m3/> |
