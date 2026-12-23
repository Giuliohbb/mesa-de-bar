"""Orquestrador da mesa: escuta, escolha de turno, fala, aparte e garçom.

Um turno funciona assim:
1. Todos os agentes "escutam" em paralelo e devolvem vontade, pensamento, agenda e alvo.
2. Regras simples (sem LLM) escolhem quem fala.
3. Quem ganha raciocina e fala, com checagens de repetição, muletas e vazamento de perfil.
4. Às vezes outro agente solta um aparte.
5. A cada N turnos, ou quando a mesa esfria, o garçom resume e pode puxar um fio novo.
"""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from typing import Callable

from . import checks, prompts
from .config import DEFAULT, Config
from .llm import LLM
from .personas import Persona
from .state import USER_ID, WAITER_ID, Message, TableState

Retriever = Callable[[str, str, int], list[str]]  # (persona_id, consulta, k) -> trechos


def _no_rag(pid: str, query: str, k: int) -> list[str]:
    return []


@dataclass
class TurnEvent:
    """Algo que aconteceu no turno, pra CLI ou UI mostrarem."""

    kind: str  # listened | spoke | waiter
    message: Message | None = None


class Table:
    def __init__(
        self,
        personas: list[Persona],
        state: TableState,
        llm: LLM,
        config: Config = DEFAULT,
        retriever: Retriever = _no_rag,
        rng: random.Random | None = None,
    ):
        self.personas = {p.id: p for p in personas}
        self.state = state
        self.llm = llm
        self.cfg = config
        self.retrieve = retriever
        self.rng = rng or random.Random()
        self.core: set[str] | None = None
        self.vocative = checks.vocative_pattern([p.nome for p in personas] + [state.user_name, *(a for p in personas for a in p.apelidos)])

    # ---------- utilidades ----------
    def _snippets(self, pid: str) -> list[str]:
        if self.cfg.rag_k <= 0:
            return []
        recent = " ".join(m.text for m in self.state.log[-3:])
        query = f"{self.state.thread} {recent}".strip() or self.state.topic
        return self.retrieve(pid, query, self.cfg.rag_k)

    def user_says(self, text: str) -> Message:
        msg = Message(USER_ID, text.strip())
        named = {p.id for p in self.personas.values() if p.mention_re.search(text)}
        if named and self.core is not None:
            self.core |= named  # quem o usuário chama entra no centro
        self.state.log.append(msg)
        self.state.thread = f"responder ao que o {self.state.user_name} acabou de dizer: {text.strip()[:200]}"
        return msg

    # ---------- etapas ----------
    async def listen(self) -> None:
        async def one(p: Persona) -> tuple[str, dict]:
            prompt = prompts.listen_prompt(p, self.state, self.personas, self.cfg.transcript_window, self._snippets(p.id))
            try:
                return p.id, await self.llm.complete_json(prompt, self.cfg.listen)
            except Exception as e:  # um agente falhar não derruba a mesa
                return p.id, {"_erro": str(e)}

        results = await asyncio.gather(*(one(p) for p in self.personas.values()))
        for pid, v in results:
            ag = self.state.agent(pid)
            if "_erro" in v:
                ag.urge = 2
                continue
            try:
                ag.urge = max(0, min(10, round(float(v.get("vontade", 3)))))
            except (TypeError, ValueError):
                ag.urge = 3
            ag.thought = str(v.get("pensamento", ""))
            ag.target = str(v.get("alvo", "mesa")) or "mesa"
            if v.get("agenda"):
                ag.agenda = str(v["agenda"])

    def pick_core(self) -> None:
        """Escolhe quem fica no centro da conversa neste fio: os de maior vontade agora."""
        n = self.cfg.core_size
        if n <= 0 or n >= len(self.personas):
            self.core = set(self.personas)
            return
        by_urge = sorted(self.personas, key=lambda pid: (self.state.agent(pid).urge, self.rng.random()), reverse=True)
        self.core = set(by_urge[:n])

    def rank(self) -> list[tuple[Persona, float]]:
        log = self.state.log
        if self.core is None:
            self.pick_core()
        last = log[-1] if log else None
        recent = [m.speaker for m in log[-4:]]
        scored = []
        for p in self.personas.values():
            ag = self.state.agent(p.id)
            s = float(ag.urge)
            if last and last.speaker == p.id:
                s -= 5
            s -= recent.count(p.id) * 1.5
            if last and last.speaker not in (USER_ID, WAITER_ID, p.id):
                rival = self.personas[last.speaker]
                if any(n.lower() in p.adversarios.lower() for n in [rival.nome, rival.nome.split()[-1]]):
                    s += 1.5  # rival acabou de falar
            silent = self._turns_silent(p.id)
            if silent >= self.cfg.silence_bonus_after:
                s += 2.5  # quem está calado há muito tempo tende a entrar
            mentioned = bool(last and last.speaker != p.id and p.mention_re.search(last.text))
            if mentioned:
                s += 5 if last.speaker == USER_ID else 3.5
            if self.core is not None and p.id not in self.core and not mentioned:
                s -= self.cfg.periphery_penalty
            if last and last.speaker not in (USER_ID, WAITER_ID, p.id):
                last_name = self.personas[last.speaker].nome.split()[-1].lower()
                if last_name in ag.target.lower():
                    s += 2
            s += self.rng.random() * 2
            scored.append((p, s))
        return sorted(scored, key=lambda x: x[1], reverse=True)

    def _turns_silent(self, pid: str) -> int:
        agent_msgs = [m.speaker for m in self.state.log if m.speaker not in (USER_ID, WAITER_ID)]
        for i, sp in enumerate(reversed(agent_msgs)):
            if sp == pid:
                return i
        return len(agent_msgs)

    STYLES = [
        ("", 5),
        ("curta e simples, até 12 palavras, sem metáfora e sem tirada", 3),
        ("pensando em voz alta: pode hesitar, se corrigir no meio ou deixar a ideia meio solta", 2),
        ("dê razão a alguém em algo específico antes de qualquer porém, ou sem porém nenhum", 2),
    ]

    def _style(self) -> str:
        if not self.cfg.style_hints:
            return ""
        styles, weights = zip(*self.STYLES)
        return self.rng.choices(styles, weights=weights)[0]

    async def speak(self, p: Persona, aside: bool = False) -> Message | None:
        snippets = self._snippets(p.id)
        style = "" if aside else self._style()
        prompt = prompts.speak_prompt(p, self.state, self.personas, self.cfg.transcript_window, snippets, aside, style=style)
        v = await self.llm.complete_json(prompt, self.cfg.speak)
        text = str(v.get("fala", "")).strip()

        problem = self._problem(text)
        if text and problem:
            extra = (
                f"- Atenção: sua primeira tentativa (\"{text[:140]}\") {problem}. "
                "Diga outra coisa, com outro ângulo e outras palavras."
            )
            prompt = prompts.speak_prompt(p, self.state, self.personas, self.cfg.transcript_window, snippets, aside, extra, style)
            v2 = await self.llm.complete_json(prompt, self.cfg.speak)
            if v2.get("fala"):
                v, text = v2, str(v2["fala"]).strip()
                v["_refeita"] = problem

        if not text:
            return None
        text = checks.strip_vocative(text.removeprefix(f"{p.nome}:").strip(), self.vocative)
        recent_agent = [m.text for m in self.state.log if m.speaker not in (USER_ID, WAITER_ID)][-3:]
        if checks.ACTION.search(text) and any(checks.ACTION.search(t) for t in recent_agent):
            text = checks.strip_actions(text)  # gesto em toda fala vira tique
        meta = {k: v.get(k) for k in ("leitura", "reacao", "jogada", "ponto", "angulo", "_refeita") if v.get(k)}
        if style:
            meta["registro"] = style
        msg = Message(p.id, text, "aparte" if aside else "fala", meta)
        self.state.log.append(msg)
        ag = self.state.agent(p.id)
        ag.remember(str(v.get("ponto") or text[:80]), v.get("angulo"), v.get("jogada"))
        ag.urge = 0
        return msg

    def _problem(self, text: str) -> str | None:
        previous = [m.text for m in self.state.log if m.speaker not in (USER_ID, WAITER_ID)][-8:]
        if checks.max_similarity(text, previous) > self.cfg.repetition_threshold:
            return "repetia algo já dito na mesa"
        if checks.same_opening(text, previous[-4:]):
            return "começava igual a uma fala recente"
        if checks.TICS.search(text):
            return "usava uma muleta proibida"
        if checks.leaks_profile(text, self.state.user_profile, self.state.user_text(), self.state.topic):
            return f"citava detalhes da vida do {self.state.user_name} que ele não trouxe"
        return None

    async def waiter(self) -> Message | None:
        prompt = prompts.waiter_prompt(self.state, self.personas, 18)
        v = await self.llm.complete_json(prompt, self.cfg.waiter)
        if v.get("resumo"):
            self.state.summary = str(v["resumo"])
        msg = None
        line = str(v.get("provocacao") or "").strip()
        if v.get("esgotado") and line and len(line.split()) <= 30:
            msg = Message(WAITER_ID, line, "provocacao")
            self.state.log.append(msg)
        if v.get("fio"):
            self.state.thread = str(v["fio"])
        return msg

    # ---------- turno ----------
    async def turn(self, force: str | None = None) -> list[TurnEvent]:
        events: list[TurnEvent] = []
        await self.listen()
        events.append(TurnEvent("listened"))
        ranking = self.rank()
        main = self.personas[force] if force else ranking[0][0]
        msg = await self.speak(main)
        if msg:
            events.append(TurnEvent("spoke", msg))

        # Aparte: de preferência de quem está fora do núcleo, que assim aparece de vez em quando.
        outside = [p for p, _ in ranking if p.id != main.id and self.core and p.id not in self.core]
        pool = outside or [p for p, _ in ranking if p.id != main.id]
        second = max(pool, key=lambda p: self.state.agent(p.id).urge, default=None)
        if (
            not force
            and second
            and self.state.agent(second.id).urge >= self.cfg.aside_min_urge - (1 if outside else 0)
            and self.rng.random() < self.cfg.aside_probability
        ):
            aside = await self.speak(second, aside=True)
            if aside:
                events.append(TurnEvent("spoke", aside))

        self.state.turns += 1
        mean = sum(self.state.agent(p).urge for p in self.personas) / len(self.personas)
        last = self.state.log[-1] if self.state.log else None
        pending_question = bool(last and last.text.rstrip().endswith("?"))
        if not pending_question and (
            self.state.turns % self.cfg.waiter_every == 0 or mean < self.cfg.waiter_if_mean_urge_below
        ):
            w = await self.waiter()
            events.append(TurnEvent("waiter", w))
            if w:  # fio novo: o núcleo é escolhido de novo
                self.core = None
        return events
