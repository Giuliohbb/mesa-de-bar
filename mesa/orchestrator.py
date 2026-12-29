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
        extra_personas: list[Persona] | None = None,
    ):
        self.personas = {p.id: p for p in personas}  # quem está sentado à mesa
        self.everyone = {p.id: p for p in [*(extra_personas or []), *personas]}  # quem pode ser chamado
        self.state = state
        self.llm = llm
        self.cfg = config
        self.retrieve = retriever
        self.rng = rng or random.Random()
        self.core: set[str] | None = None
        self._refresh_vocative()

    def _refresh_vocative(self) -> None:
        ps = list(self.everyone.values())
        self.vocative = checks.vocative_pattern([p.nome for p in ps] + [self.state.user_name, *(a for p in ps for a in p.apelidos)])

    @property
    def active(self) -> dict[str, Persona]:
        """Quem está na conversa agora: o canto, se houver, ou a mesa toda."""
        if self.state.side:
            return {pid: self.personas[pid] for pid in self.state.side if pid in self.personas}
        return self.personas

    def _private(self) -> dict:
        return {"privado": list(self.state.side)} if self.state.side else {}

    # ---------- comandos da mesa ----------
    def command(self, line: str) -> str | None:
        """Trata /canto, /voltar, /tirar e /chamar. Devolve um texto pra mostrar, ou None se não era comando."""
        parts = line.strip().split()
        if not parts or not parts[0].startswith("/"):
            return None
        cmd, args = parts[0].lower(), [a.lower().strip(",") for a in parts[1:]]
        if cmd == "/canto":
            ids = [a for a in args if a in self.personas][:2]
            if not ids:
                return f"Quem? Na mesa: {', '.join(self.personas)}"
            self.state.side = ids
            names = " e ".join(self.personas[i].nome for i in ids)
            self.state.log.append(Message(WAITER_ID, f"{self.state.user_name} puxou {names} pra conversar num canto", "evento"))
            self.state.thread = f"conversa no canto entre {self.state.user_name} e {names}"
            return f"Você está no canto com {names}. /voltar pra voltar pra mesa."
        if cmd == "/voltar":
            if not self.state.side:
                return "Você já está na mesa."
            names = " e ".join(self.personas[i].nome for i in self.state.side if i in self.personas)
            self.state.side = []
            self.state.log.append(Message(WAITER_ID, f"{self.state.user_name} e {names} voltaram pra mesa", "evento"))
            self.state.thread = ""
            self.core = None
            return "De volta à mesa."
        if cmd == "/tirar":
            pid = args[0] if args else ""
            if pid not in self.personas:
                return f"Na mesa: {', '.join(self.personas)}"
            p = self.personas.pop(pid)
            self.state.side = [x for x in self.state.side if x != pid]
            if self.core:
                self.core.discard(pid)
            self.state.log.append(Message(WAITER_ID, f"{p.nome} pagou a parte dele e foi embora", "evento"))
            return f"{p.nome} saiu da mesa."
        if cmd == "/chamar":
            pid = args[0] if args else ""
            if pid in self.personas:
                return f"{self.personas[pid].nome} já está na mesa."
            if pid not in self.everyone:
                return f"Dá pra chamar: {', '.join(x for x in self.everyone if x not in self.personas) or 'ninguém'}"
            p = self.everyone[pid]
            self.personas[pid] = p
            self.state.log.append(Message(WAITER_ID, f"{p.nome} puxou uma cadeira e sentou", "evento"))
            if self.core is not None:
                self.core.add(pid)
            return f"{p.nome} chegou na mesa."
        return None

    # ---------- utilidades ----------
    def _snippets(self, pid: str) -> list[str]:
        if self.cfg.rag_k <= 0:
            return []
        recent = " ".join(m.text for m in self.state.log[-3:])
        query = f"{self.state.thread} {recent}".strip() or self.state.topic
        return self.retrieve(pid, query, self.cfg.rag_k)

    def user_says(self, text: str) -> Message:
        msg = Message(USER_ID, text.strip())
        msg.meta.update(self._private())
        named = {p.id for p in self.personas.values() if p.mention_re.search(text)}
        if named and self.core is not None:
            self.core |= named  # quem o usuário chama entra no centro
        self.state.log.append(msg)
        self.state.thread = f"responder ao que o {self.state.user_name} acabou de dizer: {text.strip()[:200]}"
        return msg

    # ---------- etapas ----------
    async def listen(self) -> None:
        async def one(p: Persona) -> tuple[str, dict]:
            prompt = prompts.listen_prompt(p, self.state, self.active, self.cfg.transcript_window, self._snippets(p.id))
            try:
                return p.id, await self.llm.complete_json(prompt, self.cfg.listen)
            except Exception as e:  # um agente falhar não derruba a mesa
                return p.id, {"_erro": str(e)}

        if len(self.active) == 1:
            return  # a dois não há quem disputar a vez
        results = await asyncio.gather(*(one(p) for p in self.active.values()))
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
        in_side = bool(self.state.side)
        for p in self.active.values():
            ag = self.state.agent(p.id)
            s = float(ag.urge)
            if last and last.speaker == p.id:
                s -= 5
            s -= recent.count(p.id) * 1.5
            if last and last.speaker in self.everyone and last.speaker != p.id:
                rival = self.everyone[last.speaker]
                if any(n.lower() in p.adversarios.lower() for n in [rival.nome, rival.nome.split()[-1]]):
                    s += 1.5  # rival acabou de falar
            silent = self._turns_silent(p.id)
            if silent >= self.cfg.silence_bonus_after:
                s += 2.5  # quem está calado há muito tempo tende a entrar
            mentioned = bool(last and last.speaker != p.id and p.mention_re.search(last.text))
            if mentioned:
                s += 5 if last.speaker == USER_ID else 3.5
            if not in_side and self.core is not None and p.id not in self.core and not mentioned:
                s -= self.cfg.periphery_penalty
            if last and last.speaker in self.everyone and last.speaker != p.id:
                last_name = self.everyone[last.speaker].nome.split()[-1].lower()
                if last_name in ag.target.lower():
                    s += 2
            if self._answering_group_question():
                lu = max(i for i, m in enumerate(log) if m.speaker == USER_ID)
                if any(m.speaker == p.id for m in log[lu + 1 :]):
                    s -= 4  # já respondeu, deixa os outros responderem
            s += self.rng.random() * 2
            scored.append((p, s))
        return sorted(scored, key=lambda x: x[1], reverse=True)

    def _answering_group_question(self) -> bool:
        """True enquanto a mesa ainda está respondendo uma pergunta que o usuário fez pra todos."""
        log = self.state.log
        last_user = max((i for i, m in enumerate(log) if m.speaker == USER_ID), default=None)
        if last_user is None or not prompts.is_group_question(log[last_user].text):
            return False
        after = [m for m in log[last_user + 1 :] if m.speaker not in (USER_ID, WAITER_ID)]
        return len(after) < 3

    def _turns_silent(self, pid: str) -> int:
        agent_msgs = [m.speaker for m in self.state.log if m.speaker not in (USER_ID, WAITER_ID)]
        for i, sp in enumerate(reversed(agent_msgs)):
            if sp == pid:
                return i
        return len(agent_msgs)

    STYLES = [
        ("", 5),
        ("direta: só a sua opinião e o porquê, sem caso, sem metáfora e sem piada", 3),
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
        prompt = prompts.speak_prompt(p, self.state, self.active, self.cfg.transcript_window, snippets, aside, style=style)
        v = await self.llm.complete_json(prompt, self.cfg.speak)
        text = str(v.get("fala", "")).strip()

        problem = self._problem(text)
        if text and problem:
            extra = (
                f"- Atenção: sua primeira tentativa (\"{text[:140]}\") {problem}. "
                "Diga outra coisa, com outro ângulo e outras palavras."
            )
            prompt = prompts.speak_prompt(p, self.state, self.active, self.cfg.transcript_window, snippets, aside, extra, style)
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
        meta.update(self._private())
        msg = Message(p.id, text, "aparte" if aside else "fala", meta)
        self.state.log.append(msg)
        if self.state.bridge_uses > 0:
            self.state.bridge_uses -= 1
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
        self.state.bridge_uses = 0
        v = await self.llm.complete_json(prompt, self.cfg.waiter)
        if v.get("resumo"):
            self.state.summary = str(v["resumo"])
        msg = None
        line = str(v.get("provocacao") or "").strip()
        if v.get("esgotado"):
            if self.cfg.waiter_speaks and line and len(line.split()) <= 30:
                msg = Message(WAITER_ID, line, "provocacao")
                self.state.log.append(msg)
            else:  # a própria mesa escorrega pro assunto vizinho
                self.state.bridge = str(v.get("ponte") or line)
                self.state.bridge_uses = self.cfg.bridge_uses if self.state.bridge else 0
        if v.get("fio"):
            self.state.thread = str(v["fio"])
        return msg

    # ---------- turno ----------
    async def turn(self, force: str | None = None) -> list[TurnEvent]:
        events: list[TurnEvent] = []
        await self.listen()
        events.append(TurnEvent("listened"))
        ranking = self.rank()
        if not ranking:
            return events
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
            and not self.state.side
            and second
            and self.state.agent(second.id).urge >= self.cfg.aside_min_urge - (1 if outside else 0)
            and not self._answering_group_question()
            and self.rng.random() < self.cfg.aside_probability
        ):
            aside = await self.speak(second, aside=True)
            if aside:
                events.append(TurnEvent("spoke", aside))

        self.state.turns += 1
        if self.state.side:  # no canto não tem garçom
            return events
        mean = sum(self.state.agent(p).urge for p in self.personas) / max(1, len(self.personas))
        last = self.state.log[-1] if self.state.log else None
        pending_question = bool(last and last.text.rstrip().endswith("?"))
        if not pending_question and (
            self.state.turns % self.cfg.waiter_every == 0 or mean < self.cfg.waiter_if_mean_urge_below
        ):
            w = await self.waiter()
            events.append(TurnEvent("waiter", w))
            if w or self.state.bridge_uses:  # fio novo: o núcleo é escolhido de novo
                self.core = None
        return events
