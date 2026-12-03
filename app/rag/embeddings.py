"""Лёгкие эмбеддинги без моделей: hashed TF-IDF по основам слов.

Модельные эмбеддинги (fastembed, sentence-transformers) не влезают в 2 ГБ RAM
на этом сервере, процесс убивает OOM. Для FAQ-поддержки лексического совпадения
достаточно, а качество можно поднять позже заменой этой функции.
"""
import re
import zlib

import numpy as np

DIM = 512
TOKEN_RE = re.compile(r"[а-яёa-z0-9]+")


def _stem(token: str) -> str:
    # 4 символа хватает, чтобы «курс» и «курса», «стоит» и «стоимость» совпали
    return token[:4] if len(token) > 4 else token


def _tokens(text: str) -> list[str]:
    return [_stem(token) for token in TOKEN_RE.findall((text or "").lower())]


def embed(texts: list[str], model_name: str | None = None) -> list[list[float]]:
    vectors = []
    for text in texts:
        vec = np.zeros(DIM, dtype=np.float32)
        for token in _tokens(text):
            vec[zlib.crc32(token.encode("utf-8")) % DIM] += 1.0
        vec = np.log1p(vec)
        norm = np.linalg.norm(vec)
        if norm:
            vec /= norm
        vectors.append(vec.tolist())
    return vectors
