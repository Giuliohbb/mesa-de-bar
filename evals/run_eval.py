"""Roda cenários roteirizados sem interface e gera relatório.

Uso:
    mesa-eval                          # todos os cenários
    mesa-eval --cenario ambicao        # um cenário
    mesa-eval --barato --sem-juiz      # iteração rápida e barata

Saída em runs/<data-hora>/: a conversa de cada cenário em JSON, metrics.json e report.md.
Compare duas rodadas com: python -m evals.compare runs/A runs/B
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace
import json
import random
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv

from mesa.config import DEFAULT
from mesa.llm import PROVIDERS, UsageLimitError, make_llm
from mesa.orchestrator import Table
from mesa.personas import load_table
from mesa.prompts import transcript
from mesa.rag import Retriever
from mesa.state import TableState

from .judge import judge
from .metrics import rule_metrics

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = Path(__file__).resolve().parent / "scenarios"


def load_scenarios(name: str | None) -> list[dict]:
    files = sorted(SCENARIOS.glob("*.yaml"))
    items = [yaml.safe_load(f.read_text(encoding="utf-8")) | {"_file": f.stem} for f in files]
    if name:
        items = [s for s in items if s["_file"] == name or s.get("nome") == name]
    if not items:
        raise SystemExit(f"Nenhum cenário encontrado em {SCENARIOS}")
    return items


async def run_scenario(sc: dict, llm, cfg, use_judge: bool, seed: int) -> dict:
    personas = load_table(sc["mesa"])
    if sc.get("pessoas"):
        personas = [p for p in personas if p.id in sc["pessoas"]]
    if sc.get("nucleo") is not None:
        cfg = replace(cfg, core_size=sc["nucleo"])
    state = TableState(table=sc["mesa"], topic=sc["tema"], user_name=sc.get("nome_usuario", "Rafa"))
    if sc.get("perfil"):
        state.user_profile = sc["perfil"]
    table = Table(personas, state, llm, cfg, Retriever(), rng=random.Random(seed))

    # falas do usuário indexadas pelo turno em que entram
    script = {int(k): v for k, v in (sc.get("usuario") or {}).items()}
    stopped: Exception | None = None
    for t in range(sc.get("turnos", 12)):
        if t in script:
            for line in [script[t]] if isinstance(script[t], str) else script[t]:
                if table.command(line) is None:
                    table.user_says(line)
        try:
            await table.turn()
        except Exception as e:  # guarda o que já rodou em vez de perder a conversa inteira
            stopped = e
            break

    result = {"cenario": sc["_file"], "metricas": rule_metrics(state, personas, cfg.repetition_threshold)}
    if stopped:
        result["interrompido"] = {"turno": t, "erro": str(stopped)[:500], "limite": isinstance(stopped, UsageLimitError)}
        use_judge = False  # conversa incompleta não vale nota
    if use_judge:
        try:
            result["juiz"] = await judge(state, personas, llm, cfg.judge)
        except Exception as e:
            result["juiz"] = {"erro": str(e)}
    result["_state"] = state
    result["_personas"] = personas
    return result


def report(results: list[dict], usage, out: Path) -> str:
    lines = [f"# Avaliação {out.name}", ""]
    for r in results:
        m, j = r["metricas"], r.get("juiz", {})
        lines += [f"## {r['cenario']}", ""]
        if r.get("interrompido"):
            lines += [f"> Interrompido no turno {r['interrompido']['turno']}: {r['interrompido']['erro'][:300]}", ""]
        lines += ["| métrica | valor |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in m.items() if k not in ("distribuicao_turnos", "personas_caladas")]
        lines += [f"| personas caladas | {', '.join(m['personas_caladas']) or 'nenhuma'} |"]
        lines += [f"| turnos por persona | {m['distribuicao_turnos']} |", ""]
        if j and "erro" not in j:
            notas = {k: j.get(k) for k in ("fio", "roda_de_amigos", "especificidade", "naturalidade", "simplicidade", "variedade", "responde_usuario", "substancia")}
            lines += ["**Juiz:** " + ", ".join(f"{k} {v}" for k, v in notas.items()), ""]
            if j.get("fidelidade"):
                lines += ["**Fidelidade:** " + ", ".join(f"{k} {v}" for k, v in j["fidelidade"].items()), ""]
            for p in j.get("piores", []):
                lines.append(f"- pior: \"{p.get('fala', '')[:120]}\" ({p.get('problema', '')})")
            if j.get("melhor"):
                lines.append(f"- melhor: \"{j['melhor'].get('fala', '')[:120]}\" ({j['melhor'].get('porque', '')})")
            if j.get("resumo"):
                lines += ["", f"> {j['resumo']}"]
        lines += ["", "<details><summary>Conversa</summary>", "", "```",
                  transcript(r["_state"], {p.id: p for p in r["_personas"]}, 10_000), "```", "</details>", ""]
    lines += [f"Uso: {usage.calls} chamadas, {usage.input_tokens} tokens de entrada, {usage.output_tokens} de saída."]
    return "\n".join(lines)


async def main_async(args) -> None:
    load_dotenv()
    cfg = DEFAULT.cheap() if args.barato else DEFAULT
    if args.nucleo is not None:
        cfg = replace(cfg, core_size=args.nucleo)
    llm = make_llm(args.provedor)
    out = ROOT / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for sc in load_scenarios(args.cenario):
        if args.pessoas:
            sc["pessoas"] = [x.strip() for x in args.pessoas.split(",")]
        print(f"rodando {sc['_file']}…")
        r = await run_scenario(sc, llm, cfg, not args.sem_juiz, args.seed)
        r["_state"].save(out / f"{sc['_file']}.json")
        results.append(r)
        if r.get("interrompido"):
            i = r["interrompido"]
            print(f"  parou no turno {i['turno']}: {i['erro'][:200]}")
            if i["limite"]:
                print("  limite de uso atingido; os próximos cenários ficam pra depois.")
                break
    clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in results]
    (out / "metrics.json").write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "report.md").write_text(report(results, llm.usage, out), encoding="utf-8")
    print(f"relatório em {out / 'report.md'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cenario", default=None)
    ap.add_argument("--provedor", default="auto", choices=PROVIDERS, help="auto, claude-code (assinatura), anthropic (chave) ou openai-compat")
    ap.add_argument("--pessoas", default=None, help="ids separados por vírgula, ex. munger,feynman,suassuna")
    ap.add_argument("--nucleo", type=int, default=None, help="quantos ficam no centro da conversa (0 = todos)")
    ap.add_argument("--barato", action="store_true")
    ap.add_argument("--sem-juiz", action="store_true")
    ap.add_argument("--seed", type=int, default=7)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
