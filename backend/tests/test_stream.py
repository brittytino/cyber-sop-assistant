import json

import pytest

from app.services import llm_client, rag

CHUNK = {"id": "c1", "content": "x" * 300, "metadata": {"source": "NCRP"}, "distance": 0.1}


def events(gen):
    return [json.loads(line) for line in gen]


@pytest.fixture
def pipeline(monkeypatch):
    captured = {}

    def fake_retrieve(query, top_k=5):
        captured["query"] = query
        return [CHUNK]

    monkeypatch.setattr(rag, "retrieve_relevant_chunks", fake_retrieve)
    monkeypatch.setattr(
        llm_client, "generate_streaming_response", lambda prompt, language="English": iter(["Hel", "lo"])
    )
    return captured


def test_streams_meta_then_sources_then_content(pipeline):
    out = events(rag.answer_query_stream("how to report", chat_id=7))
    assert [e["type"] for e in out] == ["meta", "sources", "content", "content"]
    assert out[0]["chat_id"] == 7
    assert "".join(e["data"] for e in out if e["type"] == "content") == "Hello"


def test_omits_meta_event_without_chat_id(pipeline):
    out = events(rag.answer_query_stream("how to report"))
    assert [e["type"] for e in out][0] == "sources"


def test_source_previews_are_truncated_but_full_metadata_is_kept(pipeline):
    sources = events(rag.answer_query_stream("q"))[0]["data"]
    assert sources[0]["content"] == "x" * 200 + "..."
    assert sources[0]["source"] == "NCRP"
    assert sources[0]["metadata"] == {"source": "NCRP"}


def test_short_message_with_screenshot_text_widens_the_retrieval_query(pipeline):
    list(rag.answer_query_stream("is this real", extra_context="You won a prize, pay fee"))
    assert pipeline["query"].startswith("is this real You won a prize")


def test_long_message_is_used_as_is_for_retrieval(pipeline):
    message = "my bank account was drained through a fake upi collect request yesterday"
    list(rag.answer_query_stream(message, extra_context="ocr text"))
    assert pipeline["query"] == message


def test_pipeline_errors_are_reported_as_an_error_event(pipeline, monkeypatch):
    """Regression: the error path used `json` before it was imported, hiding the real error."""

    def boom(*args, **kwargs):
        raise RuntimeError("prompt exploded")

    monkeypatch.setattr(rag, "build_prompt", boom)
    out = events(rag.answer_query_stream("q"))
    assert out == [{"type": "error", "error": "prompt exploded"}]
