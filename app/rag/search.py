from dataclasses import dataclass

import numpy as np

from app.config import load_settings
from app.models import Chunk, Document
from app.rag import embeddings


@dataclass
class ChunkHit:
    chunk_id: int
    text: str
    score: float
    filename: str


def search(
    session,
    school_id: int,
    query: str,
    top_k: int = 5,
    threshold: float | None = None,
) -> list[ChunkHit]:
    settings = load_settings()
    limit = settings.score_threshold if threshold is None else threshold
    rows = (
        session.query(Chunk, Document.filename)
        .join(Document, (Document.id == Chunk.document_id) & (Document.school_id == school_id))
        .filter(Chunk.school_id == school_id)
        .all()
    )
    if not rows:
        return []

    query_vec = np.asarray(embeddings.embed([query])[0], dtype=np.float32)
    norm = np.linalg.norm(query_vec)
    if norm == 0:
        return []

    scored: list[ChunkHit] = []
    for chunk, filename in rows:
        vec = np.frombuffer(chunk.embedding, dtype=np.float32)
        if vec.size != query_vec.size:
            continue
        denom = np.linalg.norm(vec) * norm
        score = float(vec.dot(query_vec) / denom) if denom else 0.0
        if score >= limit:
            scored.append(ChunkHit(chunk_id=chunk.id, text=chunk.text, score=score, filename=filename))

    scored.sort(key=lambda hit: hit.score, reverse=True)
    return scored[:top_k]
