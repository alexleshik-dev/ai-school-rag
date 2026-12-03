import hashlib
import io
import time

import numpy as np
from pypdf import PdfReader
from sqlalchemy.exc import IntegrityError, OperationalError

from app.config import load_settings
from app.models import Chunk, Document
from app.rag import chunking, embeddings


def extract_text(filename: str, data: bytes, max_bytes: int | None = None) -> str:
    limit = max_bytes or load_settings().max_upload_bytes
    if len(data) > limit:
        raise ValueError("too_large")
    if filename.lower().endswith(".pdf"):
        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        except Exception as exc:
            raise ValueError("broken_pdf") from exc
        if not text:
            raise ValueError("no_text_layer")
        return text
    text = data.decode("utf-8", errors="replace").strip()
    if not text:
        raise ValueError("empty_document")
    return text


def _existing(session, school_id: int, content_hash: str) -> Document | None:
    return (
        session.query(Document)
        .filter_by(school_id=school_id, content_hash=content_hash)
        .one_or_none()
    )


def ingest_document(
    session, school_id: int, filename: str, data: bytes, max_bytes: int | None = None
) -> Document:
    text = extract_text(filename, data, max_bytes)
    content_hash = hashlib.sha256(data).hexdigest()

    found = _existing(session, school_id, content_hash)
    if found:
        return found

    # shortcut: три попытки на SQLITE_BUSY при параллельной загрузке, для одного процесса этого хватает
    for attempt in range(3):
        try:
            return _create(session, school_id, filename, content_hash, text)
        except IntegrityError:
            session.rollback()
            found = _existing(session, school_id, content_hash)
            if found:
                return found
            raise
        except OperationalError as exc:
            if "locked" not in str(exc):
                raise
            session.rollback()
            time.sleep(0.2 * (attempt + 1))
            found = _existing(session, school_id, content_hash)
            if found:
                return found
    raise RuntimeError("db_locked")


def _create(session, school_id: int, filename: str, content_hash: str, text: str) -> Document:
    document = Document(school_id=school_id, filename=filename, content_hash=content_hash)
    session.add(document)
    session.flush()

    settings = load_settings()
    pieces = chunking.split_text(text, settings.chunk_size, settings.chunk_overlap)
    vectors = embeddings.embed(pieces)
    for idx, (piece, vector) in enumerate(zip(pieces, vectors)):
        session.add(
            Chunk(
                school_id=school_id,
                document_id=document.id,
                idx=idx,
                text=piece,
                embedding=np.asarray(vector, dtype=np.float32).tobytes(),
            )
        )
    session.flush()
    return document
