import pytest

from app.services import rag


class FakeCollection:
    def __init__(self, docs=None, fail=False):
        self.docs = docs or []
        self.fail = fail
        self.query_calls = []

    def count(self):
        if self.fail:
            raise RuntimeError("chroma down")
        return len(self.docs)

    def query(self, query_embeddings, n_results, include):
        self.query_calls.append(n_results)
        picked = self.docs[:n_results]
        return {
            "ids": [[d["id"] for d in picked]],
            "documents": [[d["content"] for d in picked]],
            "metadatas": [[d["metadata"] for d in picked]],
            "distances": [[d["distance"] for d in picked]],
        }


DOCS = [
    {"id": "a", "content": "freeze your account", "metadata": {"source": "RBI"}, "distance": 0.2},
    {"id": "b", "content": "report on 1930", "metadata": {"source": "NCRP"}, "distance": 0.4},
    {"id": "c", "content": "block the number", "metadata": {"source": "TAFCOP"}, "distance": 0.6},
]


@pytest.fixture
def patch_rag(monkeypatch):
    def apply(collection):
        monkeypatch.setattr(rag, "get_collection", lambda: collection)
        monkeypatch.setattr(rag, "embed_text", lambda texts: [[0.0, 1.0] for _ in texts])
        return collection

    return apply


def test_returns_formatted_chunks_in_rank_order(patch_rag):
    patch_rag(FakeCollection(DOCS))
    chunks = rag.retrieve_relevant_chunks("how do I report", top_k=2)
    assert [c["id"] for c in chunks] == ["a", "b"]
    assert chunks[0] == {
        "id": "a",
        "content": "freeze your account",
        "metadata": {"source": "RBI"},
        "distance": 0.2,
    }


def test_empty_collection_returns_nothing_without_querying(patch_rag):
    collection = patch_rag(FakeCollection([]))
    assert rag.retrieve_relevant_chunks("anything") == []
    assert collection.query_calls == []


def test_never_asks_for_more_results_than_documents_exist(patch_rag):
    collection = patch_rag(FakeCollection(DOCS))
    rag.retrieve_relevant_chunks("q", top_k=50)
    assert collection.query_calls == [3]


def test_store_failure_degrades_to_no_context_instead_of_raising(patch_rag):
    patch_rag(FakeCollection(DOCS, fail=True))
    assert rag.retrieve_relevant_chunks("q") == []


def test_embedding_failure_degrades_to_no_context(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: FakeCollection(DOCS))

    def boom(_texts):
        raise RuntimeError("model not loaded")

    monkeypatch.setattr(rag, "embed_text", boom)
    assert rag.retrieve_relevant_chunks("q") == []
