"""Gera os índices de embeddings de cada persona a partir de corpus/<id>/*.txt.

Uso: python scripts/build_index.py            # todas as personas com corpus
     python scripts/build_index.py munger     # só uma
Precisa de: pip install -e ".[rag]"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mesa.rag import CORPUS, build_index  # noqa: E402

ids = sys.argv[1:]
if not ids and CORPUS.exists():
    ids = sorted(p.name for p in CORPUS.iterdir() if p.is_dir())
if not ids:
    raise SystemExit("Nada em corpus/. Veja docs/CORPUS.md.")
for pid in ids:
    n = build_index(pid)
    print(f"{pid}: {n} trechos indexados")
