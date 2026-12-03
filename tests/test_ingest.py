from concurrent.futures import ThreadPoolExecutor

import pytest

from app.db import get_session
from app.models import Chunk
from app.rag import embeddings
from app.rag.ingest import extract_text, ingest_document


@pytest.fixture(autouse=True)
def fake_embed(monkeypatch):
    monkeypatch.setattr(embeddings, "embed", lambda texts: [[0.1] * 8 for _ in texts])


def test_ingest_is_idempotent(session, school, txt_bytes):
    d1 = ingest_document(session, school.id, "faq.txt", txt_bytes)
    d2 = ingest_document(session, school.id, "faq.txt", txt_bytes)
    assert d1.id == d2.id
    assert session.query(Chunk).filter_by(school_id=school.id).count() > 0


def test_scanned_pdf_rejected(pdf_without_text):
    with pytest.raises(ValueError, match="no_text_layer"):
        extract_text("scan.pdf", pdf_without_text)


def test_too_large_rejected():
    with pytest.raises(ValueError, match="too_large"):
        extract_text("big.txt", b"x" * (21 * 1024 * 1024))


def test_concurrent_same_file_no_duplicates(engine, school, txt_bytes):
    def worker(_):
        with get_session(engine) as s:
            return ingest_document(s, school.id, "faq.txt", txt_bytes).id

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(worker, range(2)))
    assert len(set(ids)) == 1
