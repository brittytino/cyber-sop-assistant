"""Retrieval metrics. Pure functions, no I/O, so they can be tested without a vector store."""
from __future__ import annotations

from typing import Dict, Iterable, List, Sequence


def hit_at_k(relevance: Sequence[bool], k: int) -> float:
    """1.0 if any of the top-k results is relevant, else 0.0."""
    return 1.0 if any(relevance[:k]) else 0.0


def reciprocal_rank(relevance: Sequence[bool]) -> float:
    """1/rank of the first relevant result, 0.0 if none is relevant."""
    for rank, is_relevant in enumerate(relevance, start=1):
        if is_relevant:
            return 1.0 / rank
    return 0.0


def precision_at_k(relevance: Sequence[bool], k: int) -> float:
    """Share of the top-k slots that are relevant. Divides by k, so short result lists are penalised."""
    if k < 1:
        raise ValueError("k must be >= 1")
    return sum(relevance[:k]) / k


def aggregate(per_question: Iterable[Dict[str, float]]) -> Dict[str, float]:
    """Mean of every metric across questions."""
    rows: List[Dict[str, float]] = list(per_question)
    if not rows:
        return {}
    return {name: sum(row[name] for row in rows) / len(rows) for name in rows[0]}
