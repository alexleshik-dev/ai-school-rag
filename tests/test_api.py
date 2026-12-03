import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.config import Settings
from app.db import get_session
from app.models import Chunk, Dialog, School

HEADERS = {"Authorization": "Bearer test-admin"}


@pytest.fixture()
def client(engine):
    app = create_app(engine, Settings(admin_token="test-admin"))
    return TestClient(app)


@pytest.fixture()
def school(engine):
    with get_session(engine) as s:
        school = School(name="Школа", bot_token_enc="enc")
        s.add(school)
        s.commit()
        return school


def test_upload_and_delete_removes_chunks(client, school, engine, monkeypatch):
    from app.rag import embeddings

    monkeypatch.setattr(embeddings, "embed", lambda texts: [[0.1] * 8 for _ in texts])

    response = client.post(
        f"/schools/{school.id}/documents",
        files={"file": ("faq.txt", "доступ 24/7".encode(), "text/plain")},
        headers=HEADERS,
    )
    assert response.status_code == 200
    document_id = response.json()["document_id"]

    assert len(client.get(f"/schools/{school.id}/documents", headers=HEADERS).json()) == 1

    assert client.delete(f"/schools/{school.id}/documents/{document_id}", headers=HEADERS).status_code == 204
    assert client.get(f"/schools/{school.id}/documents", headers=HEADERS).json() == []

    with get_session(engine) as s:
        assert s.query(Chunk).filter_by(school_id=school.id).count() == 0


def test_large_file_rejected(client, school):
    big = b"x" * (21 * 1024 * 1024)
    response = client.post(
        f"/schools/{school.id}/documents",
        files={"file": ("big.txt", big, "text/plain")},
        headers=HEADERS,
    )
    assert response.status_code == 413


def test_no_token_means_401(client, school):
    assert client.get(f"/schools/{school.id}/documents").status_code == 401


def test_stats_counts_dialogs(client, school, engine):
    with get_session(engine) as s:
        s.add(Dialog(school_id=school.id, telegram_user_id=1, question="q1", resolved_by_bot=True))
        s.add(Dialog(school_id=school.id, telegram_user_id=2, question="q2", resolved_by_bot=False))
        s.commit()

    stats = client.get(f"/schools/{school.id}/stats?days=7", headers=HEADERS).json()
    assert stats["questions"] == 2
    assert stats["resolved_by_bot"] == 1


def test_unknown_school_404(client):
    response = client.post(
        "/schools/999/documents",
        files={"file": ("faq.txt", b"text", "text/plain")},
        headers=HEADERS,
    )
    assert response.status_code == 404


def test_broken_pdf_422(client, school):
    response = client.post(
        f"/schools/{school.id}/documents",
        files={"file": ("bad.pdf", b"%PDF-1.4 broken", "application/pdf")},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_admin_page_is_served(client):
    response = client.get("/admin")
    assert response.status_code == 200
    assert "Админка школы" in response.text
    assert "/schools/" in response.text
    assert client.get("/", follow_redirects=False).status_code in (307, 302)
