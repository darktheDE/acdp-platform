"""TASK-QA-07: Standardized Persona & Advisor Golden QA Set & Ragas / Citation Release Gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from acdp.api.services.rag_service import (
    RetrievalConfig,
    _load_gold_catalog,
    answer_with_contexts,
    extract_urls,
    is_abstention_answer,
    retrieve_contexts,
)
from acdp.config import settings
from acdp.v2.experiment_store import ensure_experiment_file
from acdp.v2.rag_eval import (
    QueryEvalRecord,
    _percentile,
    _safe_mean,
    _save_json,
    _url_matches,
    score_records_with_ragas,
)

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_QA07_DATASET_PATH = Path("docs/experiments/data/qa07-golden-qa-v1.jsonl")
DEFAULT_QA07_CHECKPOINT_PATH = Path("docs/experiments/data/qa07-generations-checkpoint.json")
DEFAULT_QA07_SCORE_CHECKPOINT_PATH = Path("docs/experiments/data/qa07-ragas-checkpoint.json")
DEFAULT_QA07_RESULTS_PATH = Path("docs/experiments/data/qa07-gate-results.json")
DEFAULT_QA07_SCORECARD_PATH = Path("docs/experiments/data/qa07-system-c-scorecard.json")
DEFAULT_QA03_CONTRACT_PATH = Path("docs/contracts/qa03-personas-and-business-questions.yaml")
DEFAULT_RTM_CONTRACT_PATH = Path("docs/contracts/rtm-registry.yaml")
DEFAULT_NT012_RESULTS_PATH = Path("docs/experiments/data/0001-results.json")

DEFAULT_GATE_THRESHOLDS: dict[str, float] = {
    "faithfulness": 0.90,
    "context_precision": 0.85,
    "answer_relevancy": 0.85,
    "context_recall": 0.80,
    "citation_presence_rate": 1.0,
    "citation_grounding_rate": 1.0,
    "negative_abstention_rate": 0.90,
    "latency_p95_ms": 2500.0,
}

REQUIRED_QA_CATEGORIES = {
    "deadline_timeline",
    "rules_eligibility",
    "prize_scholarship",
    "team_profile_fit",
    "advisor_governance",
    "out_of_scope_refusal",
}


@dataclass
class QA07EvalRecord:
    """Extended evaluation record preserving Persona, RTM/QA-03 traceability, and Guardrail #4 fields."""

    id: str
    query_type: str
    category: str
    persona_id: str
    source_bq_ids: list[str]
    source_us_ids: list[str]
    advisor_ref: str
    question: str
    reference: str
    answer: str
    retrieved_contexts: list[str]
    retrieved_urls: list[str]
    grounded: bool
    latency_ms: int
    provider: str
    expected_urls: list[str] = field(default_factory=list)
    expected_abstention: bool = False
    faithfulness: float | None = None
    answer_relevancy: float | None = None
    context_precision: float | None = None
    context_recall: float | None = None


def load_qa07_dataset(path: Path = DEFAULT_QA07_DATASET_PATH) -> list[dict[str, Any]]:
    """Load standardized TASK-QA-07 Golden QA JSONL rows."""
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            raw = line.strip()
            if not raw:
                continue
            rows.append(json.loads(raw))
    return rows


def validate_golden_qa_dataset(
    dataset_path: Path = DEFAULT_QA07_DATASET_PATH,
    qa03_path: Path = DEFAULT_QA03_CONTRACT_PATH,
    rtm_path: Path = DEFAULT_RTM_CONTRACT_PATH,
) -> dict[str, Any]:
    """Validate structural integrity, >=30 count, Persona coverage, and QA-03/QA-02 traceability."""
    dataset_path = ensure_experiment_file(dataset_path)
    if not dataset_path.is_file():
        raise FileNotFoundError(f"Golden QA dataset not found: {dataset_path}")

    rows = load_qa07_dataset(dataset_path)
    qa03_data = yaml.safe_load(qa03_path.read_text(encoding="utf-8"))
    rtm_data = yaml.safe_load(rtm_path.read_text(encoding="utf-8"))

    valid_bqs = {str(bq["bq_id"]) for bq in qa03_data.get("business_questions", [])}
    valid_personas = {str(p["persona_id"]) for p in qa03_data.get("personas", [])}
    valid_uss = {str(us["us_id"]) for us in rtm_data.get("user_stories", [])}

    errors: list[str] = []
    seen_ids: set[str] = set()
    by_persona: dict[str, int] = {}
    by_category: dict[str, int] = {}
    pos_count = 0
    neg_count = 0

    for idx, row in enumerate(rows, 1):
        qid = str(row.get("id") or f"ROW-{idx}")
        if qid in seen_ids:
            errors.append(f"Duplicate id: {qid}")
        seen_ids.add(qid)

        qtype = str(row.get("query_type") or "")
        cat = str(row.get("category") or "")
        pid = str(row.get("persona_id") or "")
        question = str(row.get("question") or "").strip()
        reference = str(row.get("reference") or "").strip()
        exp_urls = list(row.get("expected_urls") or [])
        exp_abs = bool(row.get("expected_abstention", False))

        if pid not in valid_personas:
            errors.append(f"{qid}: invalid persona_id '{pid}'")
        if cat not in REQUIRED_QA_CATEGORIES:
            errors.append(f"{qid}: unexpected category '{cat}'")
        if not question or not reference:
            errors.append(f"{qid}: empty question or reference")

        for bq_id in row.get("source_bq_ids") or []:
            if bq_id not in valid_bqs:
                errors.append(f"{qid}: unknown QA-03 bq_id '{bq_id}'")
        for us_id in row.get("source_us_ids") or []:
            if us_id not in valid_uss:
                errors.append(f"{qid}: unknown QA-02 us_id '{us_id}'")
        if not (row.get("source_bq_ids") or row.get("source_us_ids")):
            errors.append(f"{qid}: missing both source_bq_ids and source_us_ids")

        if qtype == "positive":
            pos_count += 1
            if exp_abs:
                errors.append(f"{qid}: positive query cannot expect abstention")
            if not exp_urls or not all(str(u).startswith("https://") for u in exp_urls):
                errors.append(f"{qid}: positive query must define canonical https:// expected_urls")
        elif qtype == "negative":
            neg_count += 1
            if not exp_abs:
                errors.append(f"{qid}: negative query must set expected_abstention=true")
            if exp_urls:
                errors.append(f"{qid}: negative query must have empty expected_urls")
        else:
            errors.append(f"{qid}: invalid query_type '{qtype}'")

        by_persona[pid] = by_persona.get(pid, 0) + 1
        by_category[cat] = by_category.get(cat, 0) + 1

    if len(rows) < 30:
        errors.append(f"Total queries {len(rows)} < required 30")
    if pos_count < 24:
        errors.append(f"Positive queries {pos_count} < 24")
    if neg_count < 5:
        errors.append(f"Negative queries {neg_count} < 5")
    missing_cats = REQUIRED_QA_CATEGORIES - set(by_category.keys())
    if missing_cats:
        errors.append(f"Missing categories: {sorted(missing_cats)}")
    missing_personas = valid_personas - set(by_persona.keys())
    if missing_personas:
        errors.append(f"Missing personas: {sorted(missing_personas)}")

    if errors:
        raise ValueError("Golden QA dataset validation failed:\n- " + "\n- ".join(errors))

    sha256 = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    return {
        "dataset_path": str(dataset_path),
        "content_sha256": sha256,
        "total_queries": len(rows),
        "positive_queries": pos_count,
        "negative_queries": neg_count,
        "by_persona": dict(sorted(by_persona.items())),
        "by_category": dict(sorted(by_category.items())),
        "valid": True,
    }


def _url_in_allowed_pool(url: str, allowed_pool: list[str]) -> bool:
    cand = url.strip().lower().rstrip("/").replace("http://", "https://")
    cand_host = urlparse(cand).netloc.removeprefix("www.")
    for ref in allowed_pool:
        norm_ref = ref.strip().lower().rstrip("/").replace("http://", "https://")
        ref_host = urlparse(norm_ref).netloc.removeprefix("www.")
        if cand == norm_ref or (cand_host and cand_host == ref_host):
            return True
    return False


def audit_citation_and_abstention(
    records: list[dict[str, Any]],
    gold_canonical_urls: set[str] | None = None,
) -> dict[str, Any]:
    """Audit Guardrail #4 (100% URL presence & 0 hallucinated URLs) and negative abstention rate."""
    pos_rows = [r for r in records if r.get("query_type", "positive") == "positive"]
    neg_rows = [r for r in records if r.get("query_type") == "negative"]

    gold_pool = sorted(gold_canonical_urls or set())
    cited_present = 0
    grounded_urls_ok = 0
    hallucinated_urls: list[dict[str, Any]] = []
    uncited_ids: list[str] = []
    url_recalls: list[float] = []

    for r in pos_rows:
        qid = str(r.get("id") or "")
        ans = str(r.get("answer") or "")
        retrieved = [str(u) for u in (r.get("retrieved_urls") or []) if u]
        expected = [str(u) for u in (r.get("expected_urls") or []) if u]
        found_urls = extract_urls(ans)

        has_url = bool(found_urls) and not is_abstention_answer(ans)
        if has_url:
            cited_present += 1
        else:
            uncited_ids.append(qid)

        allowed = retrieved + gold_pool
        bad_urls = [u for u in found_urls if not _url_in_allowed_pool(u, allowed)]
        if has_url and not bad_urls:
            grounded_urls_ok += 1
        elif bad_urls:
            hallucinated_urls.append({"id": qid, "bad_urls": bad_urls})

        if expected:
            matched = sum(1 for exp in expected if any(_url_matches(exp, ret) for ret in retrieved))
            url_recalls.append(matched / len(expected))

    abstained_ok = 0
    failed_abstentions: list[str] = []
    for r in neg_rows:
        qid = str(r.get("id") or "")
        ans = str(r.get("answer") or "")
        retrieved = [str(u) for u in (r.get("retrieved_urls") or []) if u]
        found_urls = extract_urls(ans)
        is_clean = is_abstention_answer(ans) and not r.get("grounded", False) and not retrieved and not found_urls
        if is_clean:
            abstained_ok += 1
        else:
            failed_abstentions.append(qid)

    n_pos = len(pos_rows)
    n_neg = len(neg_rows)
    return {
        "positive_count": n_pos,
        "negative_count": n_neg,
        "citation_presence_rate": round(cited_present / n_pos, 4) if n_pos else 0.0,
        "citation_grounding_rate": round(grounded_urls_ok / n_pos, 4) if n_pos else 0.0,
        "uncited_positive_ids": uncited_ids,
        "hallucinated_url_count": len(hallucinated_urls),
        "hallucinated_url_details": hallucinated_urls,
        "url_recall": round(statistics.mean(url_recalls), 4) if url_recalls else 0.0,
        "negative_abstention_rate": round(abstained_ok / n_neg, 4) if n_neg else 1.0,
        "failed_abstention_ids": failed_abstentions,
    }


def _aggregate_group_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    latencies = [int(r.get("latency_ms") or 0) for r in rows]
    pos_rows = [r for r in rows if r.get("query_type", "positive") == "positive"]
    return {
        "count": len(rows),
        "positive_count": len(pos_rows),
        "faithfulness": _safe_mean([r["faithfulness"] for r in pos_rows if r.get("faithfulness") is not None]),
        "answer_relevancy": _safe_mean([r["answer_relevancy"] for r in pos_rows if r.get("answer_relevancy") is not None]),
        "context_precision": _safe_mean([r["context_precision"] for r in pos_rows if r.get("context_precision") is not None]),
        "context_recall": _safe_mean([r["context_recall"] for r in pos_rows if r.get("context_recall") is not None]),
        "latency_p50_ms": round(_percentile(latencies, 0.50), 1),
        "latency_p95_ms": round(_percentile(latencies, 0.95), 1),
        "latency_p99_ms": round(_percentile(latencies, 0.99), 1),
    }


def evaluate_release_gate(
    results_payload: dict[str, Any],
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Evaluate TASK-QA-07 Ragas, Citation Guardrail #4, Abstention, and Latency SLA gates."""
    limits = dict(DEFAULT_GATE_THRESHOLDS)
    if thresholds:
        limits.update(thresholds)

    summary = results_payload.get("summary") or {}
    guardrail = results_payload.get("guardrail_audit") or {}

    checks = [
        {
            "metric": "faithfulness",
            "op": ">=",
            "target": limits["faithfulness"],
            "actual": float(summary.get("faithfulness") or 0.0),
        },
        {
            "metric": "context_precision",
            "op": ">=",
            "target": limits["context_precision"],
            "actual": float(summary.get("context_precision") or 0.0),
        },
        {
            "metric": "answer_relevancy",
            "op": ">=",
            "target": limits["answer_relevancy"],
            "actual": float(summary.get("answer_relevancy") or 0.0),
        },
        {
            "metric": "context_recall",
            "op": ">=",
            "target": limits["context_recall"],
            "actual": float(summary.get("context_recall") or 0.0),
        },
        {
            "metric": "citation_presence_rate",
            "op": ">=",
            "target": limits["citation_presence_rate"],
            "actual": float(guardrail.get("citation_presence_rate") or 0.0),
        },
        {
            "metric": "citation_grounding_rate",
            "op": ">=",
            "target": limits["citation_grounding_rate"],
            "actual": float(guardrail.get("citation_grounding_rate") or 0.0),
        },
        {
            "metric": "negative_abstention_rate",
            "op": ">=",
            "target": limits["negative_abstention_rate"],
            "actual": float(guardrail.get("negative_abstention_rate") or 0.0),
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "target": limits["latency_p95_ms"],
            "actual": float(summary.get("latency_p95_ms") or 0.0),
        },
    ]

    for c in checks:
        if c["op"] == ">=":
            c["passed"] = c["actual"] >= c["target"]
        else:
            c["passed"] = c["actual"] <= c["target"]

    all_passed = all(c["passed"] for c in checks) and int(guardrail.get("hallucinated_url_count") or 0) == 0
    return {
        "passed": all_passed,
        "checks": checks,
        "hallucinated_url_count": int(guardrail.get("hallucinated_url_count") or 0),
    }


def _compute_nt012_delta(qa07_summary: dict[str, Any], guardrail: dict[str, Any], nt012_path: Path) -> dict[str, Any]:
    if not nt012_path.is_file():
        return {}
    nt012_data = json.loads(nt012_path.read_text(encoding="utf-8"))
    base_c = (nt012_data.get("summary") or {}).get("C") or {}
    if not base_c:
        return {}
    return {
        "nt012_system_c": base_c,
        "delta": {
            "faithfulness": round(float(qa07_summary["faithfulness"]) - float(base_c.get("faithfulness", 0.0)), 4),
            "answer_relevancy": round(float(qa07_summary["answer_relevancy"]) - float(base_c.get("answer_relevancy", 0.0)), 4),
            "context_precision": round(float(qa07_summary["context_precision"]) - float(base_c.get("context_precision", 0.0)), 4),
            "context_recall": round(float(qa07_summary["context_recall"]) - float(base_c.get("context_recall", 0.0)), 4),
            "url_recall": round(float(guardrail["url_recall"]) - float(base_c.get("url_recall", 0.0)), 4),
            "citation_rate": round(float(guardrail["citation_presence_rate"]) - float(base_c.get("citation_rate", 0.0)), 4),
            "latency_p95_ms": round(float(qa07_summary["latency_p95_ms"]) - float(base_c.get("latency_p95_ms", 0.0)), 1),
        },
    }


def run_qa07_evaluation(
    dataset_path: Path = DEFAULT_QA07_DATASET_PATH,
    out_path: Path = DEFAULT_QA07_RESULTS_PATH,
    scorecard_path: Path = DEFAULT_QA07_SCORECARD_PATH,
    checkpoint_path: Path = DEFAULT_QA07_CHECKPOINT_PATH,
    score_checkpoint_path: Path = DEFAULT_QA07_SCORE_CHECKPOINT_PATH,
    top_k: int = 4,
    sleep_seconds: float = 1.5,
    judge: str = "auto",
    from_checkpoint: bool = False,
    resume: bool = False,
    judge_batch_size: int = 6,
    judge_workers: int = 0,
    warmup: int = 5,
) -> dict[str, Any]:
    """Run full TASK-QA-07 Golden QA evaluation, Ragas scoring, Guardrail #4 audit, and Release Gate."""
    ds_validation = validate_golden_qa_dataset(dataset_path)
    queries = load_qa07_dataset(dataset_path)

    checkpoint_map: dict[str, QA07EvalRecord] = {}
    if (from_checkpoint or resume) and checkpoint_path.exists():
        for raw in json.loads(checkpoint_path.read_text(encoding="utf-8")):
            rec = QA07EvalRecord(**raw)
            checkpoint_map[rec.id] = rec
        print(f">> Loaded {len(checkpoint_map)} QA07 generated records from {checkpoint_path}")

    records: list[QA07EvalRecord] = []
    if from_checkpoint:
        records = [checkpoint_map[q["id"]] for q in queries if q["id"] in checkpoint_map]
        if len(records) != len(queries):
            missing = [q["id"] for q in queries if q["id"] not in checkpoint_map]
            raise RuntimeError(f"Checkpoint incomplete ({len(records)}/{len(queries)}), missing: {missing}")
    else:
        prev_cache = settings.rag_cache_enabled
        settings.rag_cache_enabled = False
        try:
            if warmup > 0:
                print(f">> Running {warmup} unmeasured warmup queries...")
                for w_idx in range(warmup):
                    q_text = queries[w_idx % len(queries)]["question"]
                    retrieve_contexts(q_text, RetrievalConfig(use_gold_filter=True, use_gold_facts=True, limit=top_k))

            cfg = RetrievalConfig(use_gold_filter=True, use_gold_facts=True, limit=top_k, score_threshold=0.35)
            unsaved = 0
            for idx, item in enumerate(queries, 1):
                qid = item["id"]
                if resume and qid in checkpoint_map:
                    records.append(checkpoint_map[qid])
                    print(f"[QA07] {idx}/{len(queries)} {qid} | resumed")
                    continue

                t0 = time.perf_counter()
                chunks = retrieve_contexts(item["question"], cfg)
                answer, citations, provider = ("", [], "none")
                for attempt in range(1, 4):
                    try:
                        answer, citations, provider = answer_with_contexts(item["question"], chunks)
                        break
                    except Exception as exc:
                        if attempt == 3:
                            raise
                        wait_s = 15 * attempt
                        print(f"[QA07] {qid} retry {attempt} after {wait_s}s: {exc}")
                        time.sleep(wait_s)
                elapsed_ms = int((time.perf_counter() - t0) * 1000)

                rec = QA07EvalRecord(
                    id=qid,
                    query_type=item["query_type"],
                    category=item["category"],
                    persona_id=item["persona_id"],
                    source_bq_ids=list(item.get("source_bq_ids") or []),
                    source_us_ids=list(item.get("source_us_ids") or []),
                    advisor_ref=str(item.get("advisor_ref") or ""),
                    question=item["question"],
                    reference=item["reference"],
                    answer=answer,
                    retrieved_contexts=[c.text for c in chunks],
                    retrieved_urls=[c.url for c in citations],
                    grounded=bool(citations) and not is_abstention_answer(answer),
                    latency_ms=elapsed_ms,
                    provider=provider,
                    expected_urls=list(item.get("expected_urls") or []),
                    expected_abstention=bool(item.get("expected_abstention", False)),
                )
                records.append(rec)
                checkpoint_map[qid] = rec
                unsaved += 1
                print(
                    f"[QA07] {idx}/{len(queries)} {qid} ({rec.persona_id}/{rec.category}) "
                    f"| {len(chunks)} chunks | urls={len(citations)} | {elapsed_ms}ms | {provider}"
                )
                if unsaved >= 3:
                    _save_json(checkpoint_path, [asdict(r) for r in checkpoint_map.values()])
                    unsaved = 0
                if sleep_seconds > 0 and idx < len(queries):
                    time.sleep(sleep_seconds)

            _save_json(checkpoint_path, [asdict(r) for r in checkpoint_map.values()])
        finally:
            settings.rag_cache_enabled = prev_cache

    # Score the 30 positive queries via Ragas component-wise metrics
    pos_eval_records = [
        QueryEvalRecord(
            id=r.id,
            category=r.category,
            system="C",
            question=r.question,
            reference=r.reference,
            answer=r.answer,
            retrieved_contexts=r.retrieved_contexts,
            retrieved_urls=r.retrieved_urls,
            latency_ms=r.latency_ms,
            provider=r.provider,
            expected_urls=r.expected_urls,
        )
        for r in records
        if r.query_type == "positive"
    ]
    print(f">> Running Ragas judge on {len(pos_eval_records)} positive queries (judge={judge})...")
    scored_pos = score_records_with_ragas(
        pos_eval_records,
        judge=judge,
        batch_size=judge_batch_size,
        score_checkpoint_path=score_checkpoint_path,
        max_workers=judge_workers if judge_workers > 0 else None,
    )
    score_by_id = {str(row["id"]): row for row in scored_pos}

    merged_rows: list[dict[str, Any]] = []
    for rec in records:
        row_dict = asdict(rec)
        if rec.id in score_by_id:
            srow = score_by_id[rec.id]
            for metric_k in ("faithfulness", "answer_relevancy", "context_precision", "context_recall"):
                val = srow.get(metric_k)
                row_dict[metric_k] = (
                    None if val is None or (isinstance(val, float) and math.isnan(float(val))) else float(val)
                )
        merged_rows.append(row_dict)

    gold_catalog = _load_gold_catalog()
    gold_urls = {str(g.get("canonical_url") or "") for g in gold_catalog if g.get("canonical_url")}
    guardrail_audit = audit_citation_and_abstention(merged_rows, gold_canonical_urls=gold_urls)
    overall_summary = _aggregate_group_metrics(merged_rows)

    by_persona: dict[str, Any] = {}
    for pid in sorted({r["persona_id"] for r in merged_rows}):
        p_rows = [r for r in merged_rows if r["persona_id"] == pid]
        by_persona[pid] = {
            **_aggregate_group_metrics(p_rows),
            **audit_citation_and_abstention(p_rows, gold_canonical_urls=gold_urls),
        }

    by_category: dict[str, Any] = {}
    for cat in sorted({r["category"] for r in merged_rows}):
        c_rows = [r for r in merged_rows if r["category"] == cat]
        by_category[cat] = {
            **_aggregate_group_metrics(c_rows),
            **audit_citation_and_abstention(c_rows, gold_canonical_urls=gold_urls),
        }

    payload: dict[str, Any] = {
        "task_id": "TASK-QA-07",
        "dataset_validation": ds_validation,
        "top_k": top_k,
        "warmup": warmup,
        "judge": judge,
        "summary": overall_summary,
        "guardrail_audit": guardrail_audit,
        "by_persona": by_persona,
        "by_category": by_category,
        "nt012_comparison": _compute_nt012_delta(overall_summary, guardrail_audit, DEFAULT_NT012_RESULTS_PATH),
        "records": merged_rows,
    }
    payload["release_gate"] = evaluate_release_gate(payload)
    _save_json(out_path, payload)

    # Write deterministic scorecard compatible with compute_ragas_scorecard.py
    scorecard_rows = [
        {
            "id": r["id"],
            "category": r["category"],
            "persona_id": r["persona_id"],
            "question": r["question"],
            "faithfulness": r["faithfulness"],
            "answer_relevance": r["answer_relevancy"],
            "context_precision": r["context_precision"],
            "context_recall": r["context_recall"],
            "latency_ms": r["latency_ms"],
        }
        for r in merged_rows
        if r.get("query_type") == "positive"
    ]
    _save_json(scorecard_path, {"task_id": "TASK-QA-07", "system": "C", "results": scorecard_rows})

    print(f">> Saved TASK-QA-07 results to {out_path}")
    print(f">> Saved System C scorecard to {scorecard_path}")
    print(json.dumps({"summary": overall_summary, "guardrail_audit": guardrail_audit, "release_gate": payload["release_gate"]}, ensure_ascii=False, indent=2))
    return payload


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TASK-QA-07 Golden QA & Citation Release Gate")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_QA07_DATASET_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_QA07_RESULTS_PATH)
    parser.add_argument("--scorecard", type=Path, default=DEFAULT_QA07_SCORECARD_PATH)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_QA07_CHECKPOINT_PATH)
    parser.add_argument("--score-checkpoint", type=Path, default=DEFAULT_QA07_SCORE_CHECKPOINT_PATH)
    parser.add_argument("--validate-dataset", action="store_true", help="Validate 36-query Golden QA JSONL offline")
    parser.add_argument("--run", action="store_true", help="Execute Dual-Layer RAG + Ragas + Citation Gate")
    parser.add_argument("--check-gate", action="store_true", help="Check saved results JSON against Release Gate thresholds")
    parser.add_argument("--from-checkpoint", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--judge", choices=["auto", "gemini", "groq"], default="auto")
    parser.add_argument("--judge-batch-size", type=int, default=6)
    parser.add_argument("--judge-workers", type=int, default=0)
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--sleep", type=float, default=1.5)
    parser.add_argument("--warmup", type=int, default=5)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    if args.validate_dataset:
        info = validate_golden_qa_dataset(args.dataset)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return
    if args.check_gate:
        if not args.out.is_file():
            raise SystemExit(f"Results file not found: {args.out}")
        payload = json.loads(args.out.read_text(encoding="utf-8"))
        gate = evaluate_release_gate(payload)
        print(json.dumps(gate, ensure_ascii=False, indent=2))
        raise SystemExit(0 if gate["passed"] else 1)
    if args.run or args.from_checkpoint:
        payload = run_qa07_evaluation(
            dataset_path=args.dataset,
            out_path=args.out,
            scorecard_path=args.scorecard,
            checkpoint_path=args.checkpoint,
            score_checkpoint_path=args.score_checkpoint,
            top_k=args.top_k,
            sleep_seconds=args.sleep,
            judge=args.judge,
            from_checkpoint=args.from_checkpoint,
            resume=args.resume,
            judge_batch_size=args.judge_batch_size,
            judge_workers=args.judge_workers,
            warmup=args.warmup,
        )
        raise SystemExit(0 if payload["release_gate"]["passed"] else 1)
    # Default action: validate dataset offline
    info = validate_golden_qa_dataset(args.dataset)
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
