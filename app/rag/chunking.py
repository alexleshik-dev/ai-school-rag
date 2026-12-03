def split_text(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    clean = (text or "").strip()
    if not clean:
        return []
    if len(clean) <= size:
        return [clean]
    step = max(1, size - overlap)
    chunks = []
    for start in range(0, len(clean), step):
        piece = clean[start:start + size].strip()
        if piece:
            chunks.append(piece)
        if start + size >= len(clean):
            break
    return chunks
