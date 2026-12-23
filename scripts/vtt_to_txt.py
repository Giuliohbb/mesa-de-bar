"""Converte legendas .vtt (yt-dlp) em texto corrido, sem timestamps nem linhas repetidas.

Uso: python scripts/vtt_to_txt.py corpus/munger
Cria um .txt ao lado de cada .vtt.
"""

import re
import sys
from pathlib import Path

for vtt in Path(sys.argv[1]).glob("*.vtt"):
    seen, out = set(), []
    for line in vtt.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = re.sub(r"<[^>]+>", "", line).strip()
        if not line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or "-->" in line or line.isdigit():
            continue
        if line not in seen:
            seen.add(line)
            out.append(line)
    vtt.with_suffix(".txt").write_text(" ".join(out), encoding="utf-8")
    print(f"{vtt.name} -> {vtt.with_suffix('.txt').name}")
