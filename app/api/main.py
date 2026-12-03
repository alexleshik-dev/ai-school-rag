from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config import Settings
from app.db import get_session
from app.models import Chunk, Dialog, Document, School
from app.rag import ingest

ADMIN_PAGE = Path(__file__).with_name("admin.html")


def create_app(engine, settings: Settings) -> FastAPI:
    app = FastAPI(title="schoolbot")

    def auth(authorization: str = Header(default="")) -> None:
        if authorization != f"Bearer {settings.admin_token}":
            raise HTTPException(status_code=401, detail="unauthorized")

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/")
    def root():
        return RedirectResponse("/admin")

    @app.get("/admin", response_class=HTMLResponse)
    def admin_page():
        return ADMIN_PAGE.read_text(encoding="utf-8")

    @app.post("/schools/{school_id}/documents", dependencies=[Depends(auth)])
    async def upload_document(school_id: int, file: UploadFile = File(...)):  # noqa: B008
        if (file.size or 0) > settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail="too_large")
        with get_session(engine) as session:
            if session.get(School, school_id) is None:
                raise HTTPException(status_code=404, detail="school_not_found")
        data = await file.read()
        try:
            with get_session(engine) as session:
                document = ingest.ingest_document(
                    session,
                    school_id,
                    file.filename or "file.txt",
                    data,
                    settings.max_upload_bytes,
                )
                return {"document_id": document.id, "status": document.status}
        except ValueError as exc:
            code = 413 if "too_large" in str(exc) else 422
            raise HTTPException(status_code=code, detail=str(exc))

    @app.get("/schools/{school_id}/documents", dependencies=[Depends(auth)])
    def list_documents(school_id: int):
        with get_session(engine) as session:
            documents = session.query(Document).filter_by(school_id=school_id).all()
            return [
                {"id": doc.id, "filename": doc.filename, "status": doc.status}
                for doc in documents
            ]

    @app.delete(
        "/schools/{school_id}/documents/{document_id}",
        status_code=204,
        dependencies=[Depends(auth)],
    )
    def delete_document(school_id: int, document_id: int):
        with get_session(engine) as session:
            document = (
                session.query(Document)
                .filter_by(id=document_id, school_id=school_id)
                .one_or_none()
            )
            if document is None:
                raise HTTPException(status_code=404, detail="not_found")
            session.query(Chunk).filter_by(
                document_id=document_id, school_id=school_id
            ).delete()
            session.delete(document)

    @app.get("/schools/{school_id}/stats", dependencies=[Depends(auth)])
    def stats(school_id: int, days: int = Query(default=7, ge=1, le=365)):
        since = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=days)
        with get_session(engine) as session:
            query = session.query(Dialog).filter(
                Dialog.school_id == school_id, Dialog.created_at >= since
            )
            total = query.count()
            resolved = query.filter(Dialog.resolved_by_bot.is_(True)).count()
            counts = Counter(
                dialog.question
                for dialog in query.filter(Dialog.resolved_by_bot.is_(False)).all()
            )
            return {
                "questions": total,
                "resolved_by_bot": resolved,
                "top_unanswered": [question for question, _ in counts.most_common(20)],
            }

    return app
