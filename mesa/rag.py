"""Recuperação de trechos reais de cada persona.

O corpus fica em corpus/<persona_id>/*.txt (fora do git). `scripts/build_index.py`
quebra os textos em pedaços e gera embeddings em indexes/<persona_id>.npz.

Se o índice ou a biblioteca de embeddings não existirem, cai num modo de
palavras-chave sem dependências, que já ajuda a variar o material.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .checks import words

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
INDEXES = ROOT / "indexes"
EMBED_MODEL = "intfloat/multilingual-e5-small"


def chunk_text(text: str, size: int = 140, overlap: int = 30) -> list[str]:
    tokens = re.sub(r"\s+", " ", text).strip().split(" ")
    if not tokens or tokens == [""]:
        return []
    out, step = [], max(1, size - overlap)
    for i in range(0, len(tokens), step):
        piece = " ".join(tokens[i : i + size])
        if len(piece.split()) >= 25:
            out.append(piece)
        if i + size >= len(tokens):
            break
    return out


def load_chunks(pid: str) -> list[str]:
    folder = CORPUS / pid
    if not folder.is_dir():
        return []
    chunks: list[str] = []
    for f in sorted(folder.glob("*.txt")):
        chunks.extend(chunk_text(f.read_text(encoding="utf-8", errors="ignore")))
    return chunks


@lru_cache(maxsize=1)
def _encoder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBED_MODEL)


@lru_cache(maxsize=64)
def _index(pid: str):
    path = INDEXES / f"{pid}.npz"
    if not path.exists():
        return None
    import numpy as np

    data = np.load(path, allow_pickle=True)
    return data["vectors"], list(data["chunks"])


@lru_cache(maxsize=64)
def _keyword_chunks(pid: str) -> list[tuple[str, frozenset[str]]]:
    return [(c, frozenset(words(c))) for c in load_chunks(pid)]


class Retriever:
    """Chamável como (persona_id, consulta, k) -> lista de trechos."""

    def __init__(self, use_embeddings: bool = True):
        self.use_embeddings = use_embeddings

    def __call__(self, pid: str, query: str, k: int) -> list[str]:
        if k <= 0 or not query.strip():
            return []
        if self.use_embeddings:
            try:
                idx = _index(pid)
                if idx is not None:
                    import numpy as np

                    vectors, chunks = idx
                    q = _encoder().encode([f"query: {query}"], normalize_embeddings=True)[0]
                    best = np.argsort(-(vectors @ q))[:k]
                    return [chunks[i] for i in best]
            except ImportError:
                pass
        qw = words(query)
        scored = [(len(qw & cw), c) for c, cw in _keyword_chunks(pid)]
        scored = [s for s in scored if s[0] > 0]
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:k]]


def build_index(pid: str) -> int:
    """Gera indexes/<pid>.npz. Retorna quantos pedaços foram indexados."""
    import numpy as np

    chunks = load_chunks(pid)
    if not chunks:
        return 0
    vecs = _encoder().encode([f"passage: {c}" for c in chunks], normalize_embeddings=True, show_progress_bar=True)
    INDEXES.mkdir(exist_ok=True)
    np.savez(INDEXES / f"{pid}.npz", vectors=vecs, chunks=np.array(chunks, dtype=object))
    _index.cache_clear()
    return len(chunks)
