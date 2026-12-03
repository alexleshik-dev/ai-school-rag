from app.rag.chunking import split_text


def test_split_respects_size_and_overlap():
    text = "а" * 2500
    parts = split_text(text, size=800, overlap=100)
    assert len(parts) == 4
    assert all(len(p) <= 800 for p in parts)
    assert parts[1].startswith(parts[0][-100:])


def test_empty_text_gives_no_chunks():
    assert split_text("   ") == []


def test_short_text_is_single_chunk():
    assert split_text("доступ 24/7") == ["доступ 24/7"]
