import numpy as np
import pytest

from app.models import Chunk, Document, School
from app.rag import embeddings
from app.rag.search import search


def fake_embed(texts):
    out = []
    for text in texts:
        if "оплата" in text:
            out.append([1.0, 0.0, 0.0])
        elif "астрофизика" in text:
            out.append([0.0, 1.0, 0.0])
        else:
            out.append([0.0, 0.0, 1.0])
    return out


@pytest.fixture(autouse=True)
def patch_embed(monkeypatch):
    monkeypatch.setattr(embeddings, "embed", fake_embed)


def _add_doc(session, school_id, name, text):
    doc = Document(school_id=school_id, filename=name, content_hash=name)
    session.add(doc)
    session.flush()
    chunk = Chunk(
        school_id=school_id,
        document_id=doc.id,
        idx=0,
        text=text,
        embedding=np.asarray(fake_embed([text])[0], dtype=np.float32).tobytes(),
    )
    session.add(chunk)
    session.commit()
    return chunk


@pytest.fixture()
def two_schools(session):
    a = School(name="A", bot_token_enc="e")
    b = School(name="B", bot_token_enc="e")
    session.add_all([a, b])
    session.commit()
    chunk_a = _add_doc(session, a.id, "a.txt", "оплата картой или переводом")
    _add_doc(session, b.id, "b.txt", "оплата только наличными")
    return a, b, chunk_a


def test_search_does_not_leak_between_schools(session, two_schools):
    a, _b, chunk_a = two_schools
    hits = search(session, a.id, "оплата", top_k=5, threshold=0.0)
    assert hits
    assert all(h.chunk_id == chunk_a.id for h in hits)


def test_below_threshold_returns_empty(session, two_schools):
    a, _, _ = two_schools
    assert search(session, a.id, "астрофизика", threshold=0.99) == []


def test_hit_carries_filename_and_score(session, two_schools):
    a, _, _ = two_schools
    hit = search(session, a.id, "оплата", top_k=1, threshold=0.0)[0]
    assert hit.filename == "a.txt"
    assert hit.score == pytest.approx(1.0)


def test_stemmer_matches_word_forms():
    from app.rag.embeddings import _stem

    assert _stem("курс") == _stem("курса")
    assert _stem("стоит") == _stem("стоимость")
    assert _stem("оплата") == _stem("оплаты")
