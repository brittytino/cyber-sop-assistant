from app.services.ingest import chunk_text


def test_empty_text_gives_no_chunks():
    assert chunk_text("") == []


def test_short_text_is_a_single_chunk():
    assert chunk_text("abc", chunk_size=10, overlap=2) == ["abc"]


def test_chunks_overlap_by_the_requested_amount():
    text = "abcdefghijklmnopqrstuvwxyz"
    chunks = chunk_text(text, chunk_size=10, overlap=2)
    assert chunks[0] == "abcdefghij"
    assert chunks[1] == "ijklmnopqr"  # starts 8 chars in: 10 - 2 overlap
    assert chunks[0][-2:] == chunks[1][:2]


def test_no_text_is_lost():
    text = "".join(chr(97 + i % 26) for i in range(95))
    chunks = chunk_text(text, chunk_size=20, overlap=5)
    rebuilt = chunks[0] + "".join(c[5:] for c in chunks[1:])
    assert rebuilt == text


def test_no_chunk_exceeds_the_size_limit():
    assert all(len(c) <= 20 for c in chunk_text("x" * 101, chunk_size=20, overlap=5))
