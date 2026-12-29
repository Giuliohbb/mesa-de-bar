"""Compara as métricas de duas rodadas de avaliação.

Uso: python -m evals.compare runs/20261223-101500 runs/20261223-113000
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

LOWER_IS_BETTER = {"repeticao_taxa", "similaridade_media", "vocativos", "muletas", "jargao", "vazamento_perfil",
                   "falas_citando_usuario", "refeitas", "palavras_por_fala", "palavras_max", "acoes_taxa"}
JUDGE_KEYS = ("fio", "roda_de_amigos", "especificidade", "naturalidade", "simplicidade", "variedade", "responde_usuario", "substancia")


def load(run: Path) -> dict:
    return {r["cenario"]: r for r in json.loads((run / "metrics.json").read_text(encoding="utf-8"))}


def main() -> None:
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    ra, rb = load(a), load(b)
    for sc in sorted(set(ra) & set(rb)):
        print(f"\n## {sc}")
        ma, mb = ra[sc]["metricas"], rb[sc]["metricas"]
        for k in dict.fromkeys([*ma, *mb]):
            if k not in ma or k not in mb:
                only = mb.get(k, ma.get(k))
                print(f"{k:24} {'(novo)' if k in mb else '(removido)':>8}    {only}")
                continue
            if not isinstance(ma[k], (int, float)):
                continue
            d = mb[k] - ma[k]
            good = (d < 0) if k in LOWER_IS_BETTER else (d > 0)
            mark = "" if d == 0 else (" melhor" if good else " pior")
            print(f"{k:24} {ma[k]:>8} -> {mb[k]:>8}{mark}")
        ja, jb = ra[sc].get("juiz", {}), rb[sc].get("juiz", {})
        for k in JUDGE_KEYS:
            if k in ja and k in jb:
                d = jb[k] - ja[k]
                print(f"juiz.{k:19} {ja[k]:>8} -> {jb[k]:>8}{'' if d == 0 else (' melhor' if d > 0 else ' pior')}")


if __name__ == "__main__":
    main()
