from audiodrama.chunking import chunk_text, split_sentences


def test_split_sentences_basic():
    text = "Hello there. How are you? I am fine!"
    assert split_sentences(text) == ["Hello there.", "How are you?", "I am fine!"]


def test_chunk_text_respects_max_chars():
    text = " ".join(f"Sentence number {i}." for i in range(200))
    chunks = chunk_text(text, max_chars=100)
    assert all(len(c) <= 100 for c in chunks)
    assert "".join(chunks).replace(" ", "") == text.replace(" ", "")


def test_chunk_text_never_exceeds_hard_limit_even_if_max_chars_too_high():
    text = "word " * 5000
    chunks = chunk_text(text, max_chars=10_000, hard_limit=3000)
    assert all(len(c) <= 3000 for c in chunks)


def test_chunk_text_hard_splits_long_sentence():
    long_sentence = "word " * 500 + "."
    chunks = chunk_text(long_sentence, max_chars=200)
    assert all(len(c) <= 200 for c in chunks)
    assert len(chunks) > 1


def test_chunk_text_empty_input():
    assert chunk_text("") == []
