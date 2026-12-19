import json

import pytest

from eval.metrics import aggregate, hit_at_k, precision_at_k, reciprocal_rank
from eval.run_eval import evaluate, is_relevant, load_questions


def test_hit_at_k_only_looks_at_the_top_k():
    assert hit_at_k([False, False, True], 2) == 0.0
    assert hit_at_k([False, False, True], 3) == 1.0
    assert hit_at_k([], 5) == 0.0


def test_reciprocal_rank_uses_the_first_relevant_result():
    assert reciprocal_rank([True, True]) == 1.0
    assert reciprocal_rank([False, False, True]) == pytest.approx(1 / 3)
    assert reciprocal_rank([False, False]) == 0.0


def test_precision_divides_by_k_so_short_lists_are_penalised():
    assert precision_at_k([True, False], 4) == 0.25
    with pytest.raises(ValueError):
        precision_at_k([True], 0)


def test_aggregate_is_the_mean_per_metric():
    assert aggregate([{"a": 1.0, "b": 0.0}, {"a": 0.0, "b": 0.5}]) == {"a": 0.5, "b": 0.25}
    assert aggregate([]) == {}


def test_relevance_matches_source_title_or_keyword_case_insensitively():
    chunk = {"content": "Call 1930 immediately", "metadata": {"source": "NCRP", "title": "Guide"}}
    assert is_relevant(chunk, {"sources": ["ncrp"]})
    assert is_relevant(chunk, {"keywords": ["1930"]})
    assert is_relevant(chunk, {"sources": ["guide"]})
    assert not is_relevant(chunk, {"sources": ["RBI"], "keywords": ["freeze"]})


def test_evaluate_scores_a_fake_retriever():
    corpus = {
        "q1": [{"content": "x", "metadata": {"source": "NCRP"}}, {"content": "y", "metadata": {"source": "RBI"}}],
        "q2": [{"content": "x", "metadata": {"source": "RBI"}}, {"content": "y", "metadata": {"source": "RBI"}}],
    }
    questions = [
        {"question": "q1", "relevant": {"sources": ["NCRP"]}},
        {"question": "q2", "relevant": {"sources": ["NCRP"]}},
    ]
    report = evaluate(questions, k=2, retrieve=lambda q, top_k: corpus[q][:top_k])
    assert report["metrics"]["hit@2"] == 0.5
    assert report["metrics"]["mrr"] == 0.5
    assert report["missed_questions"] == ["q2"]
    assert report["questions"] == 2


def test_load_questions_skips_comments_and_validates(tmp_path):
    good = tmp_path / "q.jsonl"
    good.write_text('# comment\n\n' + json.dumps({"question": "a", "relevant": {"sources": ["S"]}}) + "\n")
    assert len(load_questions(good)) == 1

    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps({"question": "a"}) + "\n")
    with pytest.raises(ValueError):
        load_questions(bad)
