"""Mesa de bar no terminal.

Uso:
    mesa --mesa moderna --tema "ego e vaidade"

Comandos durante a conversa:
    (texto)          você fala, e a mesa responde com 3 falas
    (enter vazio)    mais uma fala
    /rolar N         deixa a mesa rolar N falas
    /dar ID          dá a palavra a alguém (ex. /dar munger)
    /pensamentos     mostra vontade, pensamento e agenda de cada um
    /canto ID [ID2]  puxa uma ou duas pessoas pra conversar a sós (ex. /canto feynman)
    /voltar          volta do canto pra mesa
    /tirar ID        tira alguém da mesa
    /chamar ID       chama alguém, inclusive de outra mesa (ex. /chamar nietzsche)
    /mesa            mostra quem está na mesa
    /debug           liga ou desliga a leitura, reação e jogada de cada fala
    /salvar [arq]    salva a conversa em JSON
    /uso             mostra tokens gastos
    /sair
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.text import Text

from .config import DEFAULT
from .llm import PROVIDERS, make_llm
from .orchestrator import Table
from .personas import list_tables, load_table
from .rag import Retriever
from .state import USER_ID, WAITER_ID, Message, TableState

console = Console()


def show(table: Table, m: Message, debug: bool) -> None:
    if m.speaker == USER_ID:
        console.print(Text(f"{table.state.user_name}: ", style="bold yellow") + Text(m.text))
        return
    if m.speaker == WAITER_ID:
        if m.kind == "evento":
            console.print(Text(f"  ({m.text})", style="dim italic"))
        else:
            console.print(Text("Garçom: ", style="bold white on grey23") + Text(m.text, style="italic"))
        return
    p = table.everyone[m.speaker]
    tag = " (aparte)" if m.kind == "aparte" else ""
    console.print(Text(f"{p.nome}{tag}: ", style=f"bold {p.cor}") + Text(m.text))
    if debug and m.meta:
        for k in ("registro", "leitura", "reacao", "jogada", "_refeita"):
            if m.meta.get(k):
                console.print(Text(f"    {k}: {m.meta[k]}", style="dim"))


async def run_turns(table: Table, n: int, debug: bool, force: str | None = None) -> None:
    for i in range(n):
        with console.status("a mesa está ouvindo…", spinner="dots"):
            events = await table.turn(force if i == 0 else None)
        for e in events:
            if e.message:
                show(table, e.message, debug)


def thoughts(table: Table) -> None:
    for p in table.active.values():
        ag = table.state.agent(p.id)
        console.print(Text(f"{p.nome} ", style=f"bold {p.cor}") + Text(f"vontade {ag.urge}/10", style="dim"))
        if ag.thought:
            console.print(Text(f"    pensa: {ag.thought}", style="italic"))
        if ag.agenda:
            console.print(Text(f"    agenda: {ag.agenda}", style="dim"))


async def main_async(args: argparse.Namespace) -> None:
    load_dotenv()
    cfg = DEFAULT.cheap() if args.barato else DEFAULT
    if args.nucleo is not None:
        cfg = replace(cfg, core_size=args.nucleo)
    personas = load_table(args.mesa)
    if args.pessoas:
        wanted = [x.strip() for x in args.pessoas.split(",")]
        personas = [p for p in personas if p.id in wanted]
    state = TableState.load(Path(args.carregar)) if args.carregar else TableState.from_env(args.mesa, args.tema)
    if args.perfil:
        state.user_profile = args.perfil
    llm = make_llm(args.provedor)
    extra = [p for t in list_tables() if t != args.mesa for p in load_table(t)]
    table = Table(personas, state, llm, cfg, Retriever(use_embeddings=not args.sem_embeddings), extra_personas=extra)
    debug = args.debug

    console.print(f"[bold]Mesa {args.mesa}[/bold] · tema: {state.topic}")
    console.print(", ".join(p.nome for p in personas) + f" e {state.user_name}. Digite /sair pra encerrar.\n")
    for m in state.log:
        show(table, m, debug)

    while True:
        try:
            line = console.input("[bold yellow]> [/bold yellow]").strip()
        except (EOFError, KeyboardInterrupt):
            break
        try:
            if line in ("/sair", "/q"):
                break
            if line == "":
                await run_turns(table, 1, debug)  # no canto a dois, enter vazio faz a pessoa continuar falando
            elif line.startswith("/rolar"):
                parts = line.split()
                await run_turns(table, int(parts[1]) if len(parts) > 1 else 4, debug)
            elif line.startswith("/dar"):
                pid = line.split(maxsplit=1)[1].strip().lower() if len(line.split()) > 1 else ""
                if pid not in table.personas:
                    console.print(f"[red]Ids: {', '.join(table.personas)}[/red]")
                else:
                    await run_turns(table, 1, debug, force=pid)
            elif line == "/mesa":
                where = f" (no canto com {', '.join(table.state.side)})" if table.state.side else ""
                console.print(", ".join(f"{p.nome} [{p.id}]" for p in table.personas.values()) + where)
            elif (feedback := table.command(line)) is not None:
                console.print(f"[dim]{feedback}[/dim]")
            elif line == "/pensamentos":
                thoughts(table)
            elif line == "/debug":
                debug = not debug
                console.print(f"debug {'ligado' if debug else 'desligado'}")
            elif line.startswith("/salvar"):
                parts = line.split(maxsplit=1)
                path = Path(parts[1]) if len(parts) > 1 else Path("runs") / f"chat-{datetime.now():%Y%m%d-%H%M%S}.json"
                state.save(path)
                console.print(f"salvo em {path}")
            elif line == "/uso":
                u = llm.usage
                console.print(f"{u.calls} chamadas, {u.input_tokens} tokens de entrada, {u.output_tokens} de saída")
            elif line.startswith("/"):
                console.print(__doc__)
            else:
                table.user_says(line)
                await run_turns(table, len(table.state.side) or 3, debug)
        except Exception as e:  # mantém a conversa viva se uma chamada falhar
            console.print(f"[red]Erro: {e}[/red]")


def main() -> None:
    ap = argparse.ArgumentParser(description="Mesa de bar dos pensadores no terminal")
    ap.add_argument("--mesa", default="classica", choices=list_tables())
    ap.add_argument("--tema", default="ego, vaidade e valor social")
    ap.add_argument("--perfil", default=None, help="contexto de fundo sobre você (ou MESA_USER_PROFILE no .env)")
    ap.add_argument("--provedor", default="auto", choices=PROVIDERS, help="auto, claude-code (assinatura), anthropic (chave) ou openai-compat")
    ap.add_argument("--pessoas", default=None, help="ids separados por vírgula, ex. munger,feynman,suassuna")
    ap.add_argument("--nucleo", type=int, default=None, help="quantos ficam no centro da conversa (0 = todos)")
    ap.add_argument("--barato", action="store_true", help="usa o modelo menor em todas as etapas")
    ap.add_argument("--debug", action="store_true", help="mostra o raciocínio de cada fala")
    ap.add_argument("--sem-embeddings", action="store_true", help="RAG só por palavras-chave")
    ap.add_argument("--carregar", default=None, help="retoma uma conversa salva")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
