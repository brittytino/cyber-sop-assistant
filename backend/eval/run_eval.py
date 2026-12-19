"""
Retrieval evaluation against the live vector store.

    python -m eval.run_eval --questions eval/questions.jsonl --k 5 --out eval/report.json
    python -m eval.run_eval --questions eval/questions.jsonl --min-hit-rate 0.8   # exit 1 if it drops

Each line of the questions file is one JSON object:

    {"question": "...", "relevant": {"sources": ["NCRP"], "keywords": ["1930"]}}

A retrieved chunk counts as relevant when its metadata `source`/`title` contains any listed source,
or its text contains any listed keyword (both case-insensitive).

Run it from the backend folder, with the index built and the embedding model available.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Dict, List

from eval.metrics import aggregate, hit_at_k, precision_at_k, reciprocal_rank


def is_relevant(chunk: Dict, relevant: Dict) -> bool:
    meta = chunk.get("metadata") or {}
    haystack_meta = f"{meta.get('source', '')} {meta.get('title', '')}".lower()
    text = (chunk.get("content") or "").lower()
    if any(s.lower() in haystack_meta for s in relevant.get("sources", [])):
        return True
    return any(kw.lower() in text for kw in relevant.get("keywords", []))


def load_questions(path: Path) -> List[Dict]:
    questions = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = json.loads(line)
        if "question" not in item or not item.get("relevant"):
            raise ValueError(f"{path}:{number}: needs 'question' and a non-empty 'relevant'")
        questions.append(item)
    return questions


def evaluate(questions: List[Dict], k: int, retrieve) -> Dict:
    per_question, latencies, misses = [], [], []
    for item in questions:
        started = time.perf_counter()
        chunks = retrieve(item["question"], top_k=k)
        latencies.append((time.perf_counter() - started) * 1000)
        relevance = [is_relevant(c, item["relevant"]) for c in chunks]
        row = {
            f"hit@{k}": hit_at_k(relevance, k),
            "mrr": reciprocal_rank(relevance),
            f"precision@{k}": precision_at_k(relevance, k),
        }
        per_question.append(row)
        if row[f"hit@{k}"] == 0.0:
            misses.append(item["question"])
    ordered = sorted(latencies)
    return {
        "questions": len(questions),
        "k": k,
        "metrics": aggregate(per_question),
        "latency_ms": {
            "mean": statistics.fmean(latencies),
            "p95": ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))],
        },
        "missed_questions": misses,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--min-hit-rate", type=float, help="exit with status 1 if hit@k falls below this")
    args = parser.parse_args(argv)

    from app.services.rag import retrieve_relevant_chunks  # imported late: needs the index and model

    report = evaluate(load_questions(args.questions), args.k, retrieve_relevant_chunks)

    print(f"questions: {report['questions']}  k: {report['k']}")
    for name, value in report["metrics"].items():
        print(f"  {name:<14} {value:.3f}")
    print(f"  latency mean {report['latency_ms']['mean']:.0f} ms, p95 {report['latency_ms']['p95']:.0f} ms")
    for question in report["missed_questions"]:
        print(f"  MISS: {question}")
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    hit_rate = report["metrics"].get(f"hit@{args.k}", 0.0)
    if args.min_hit_rate is not None and hit_rate < args.min_hit_rate:
        print(f"FAIL: hit@{args.k} {hit_rate:.3f} is below {args.min_hit_rate}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
