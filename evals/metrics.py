"""Métricas por regra, sem LLM, calculadas sobre uma conversa pronta."""

from __future__ import annotations

import math
from collections import Counter

from mesa import checks
from mesa.personas import Persona
from mesa.state import USER_ID, WAITER_ID, TableState


def rule_metrics(state: TableState, personas: list[Persona], repetition_threshold: float = 0.34) -> dict:
    agent_msgs = [m for m in state.log if m.speaker not in (USER_ID, WAITER_ID)]
    canto = [m for m in agent_msgs if m.meta.get("privado")]
    n = len(agent_msgs) or 1
    voc = checks.vocative_pattern([p.nome for p in personas] + [state.user_name])

    sims, repeats = [], 0
    for i, m in enumerate(agent_msgs):
        s = checks.max_similarity(m.text, [x.text for x in agent_msgs[max(0, i - 8) : i]])
        sims.append(s)
        repeats += s > repetition_threshold

    user_said = ""
    leaks = 0
    for m in state.log:
        if m.speaker == USER_ID:
            user_said += " " + m.text
        elif m.speaker != WAITER_ID and checks.leaks_profile(m.text, state.user_profile, user_said, state.topic):
            leaks += 1

    to_user = sum(1 for m in agent_msgs if state.user_name.lower() in m.text.lower())
    count = Counter(m.speaker for m in agent_msgs)
    probs = [c / n for c in count.values()]
    entropy = -sum(p * math.log(p) for p in probs) / math.log(len(personas)) if len(personas) > 1 else 1.0

    return {
        "falas": len(agent_msgs),
        "repeticao_taxa": round(repeats / n, 3),
        "similaridade_media": round(sum(sims) / n, 3),
        "vocativos": sum(bool(voc.match(m.text)) for m in agent_msgs),
        "muletas": sum(bool(checks.TICS.search(m.text)) for m in agent_msgs),
        "jargao": sum(len(checks.JARGON.findall(m.text)) for m in agent_msgs),
        "vazamento_perfil": leaks,
        "falas_citando_usuario": round(to_user / n, 3),
        "refeitas": sum(1 for m in agent_msgs if m.meta.get("_refeita")),
        "distribuicao_turnos": dict(count),
        "equilibrio_turnos": round(entropy, 3),
        "top3_participacao": round(sum(c for _, c in count.most_common(3)) / n, 3),
        "palavras_canto": round(sum(len(m.text.split()) for m in canto) / len(canto), 1) if canto else 0,
        "palavras_por_fala": round(sum(len(m.text.split()) for m in agent_msgs) / n, 1),
        "palavras_max": max((len(m.text.split()) for m in agent_msgs), default=0),
        "perguntas_taxa": round(sum(m.text.rstrip().endswith("?") for m in agent_msgs) / n, 3),
        "acoes_taxa": round(sum(bool(checks.ACTION.search(m.text)) for m in agent_msgs) / n, 3),
        "personas_caladas": [p.id for p in personas if p.id not in count],
        "provocacoes_garcom": sum(1 for m in state.log if m.speaker == WAITER_ID),
    }
