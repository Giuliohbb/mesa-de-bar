"""Templates de prompt de cada etapa.

Toda mudança de comportamento dos agentes deve passar por aqui, e cada
mudança deve ser avaliada com `mesa-eval` antes e depois.
"""

from __future__ import annotations

from .personas import Persona
from .state import USER_ID, WAITER_ID, TableState


def speaker_name(state: TableState, personas: dict[str, Persona], pid: str) -> str:
    if pid == USER_ID:
        return state.user_name
    if pid == WAITER_ID:
        return "Garçom"
    return personas[pid].nome


def transcript(state: TableState, personas: dict[str, Persona], window: int) -> str:
    lines = []
    for m in state.log[-window:]:
        tag = " (aparte)" if m.kind == "aparte" else ""
        lines.append(f"{speaker_name(state, personas, m.speaker)}{tag}: {m.text}")
    return "\n".join(lines) or "(ninguém falou ainda)"


def free_angles(p: Persona, state: TableState) -> str:
    used = state.agent(p.id).angles_used[-5:]
    free = [a for a in p.angulos if a not in used] or p.angulos
    return "; ".join(free)


def table_situation(state: TableState, persona: Persona | None = None) -> str:
    """Instruções que dependem do momento da conversa, calculadas sem LLM."""
    log = state.log
    notes = []
    last = log[-1] if log else None
    if persona and last and last.speaker not in (USER_ID, WAITER_ID, persona.id) and last.text.rstrip().endswith("?"):
        notes.append("A última fala terminou numa pergunta. Antes de mudar de assunto, responda essa pergunta de verdade, "
                     "mesmo que ela não tenha sido pra você, ou diga por que ela está errada.")
    last_user = max((i for i, m in enumerate(log) if m.speaker == USER_ID), default=None)
    if last_user is not None:
        after = [m for m in log[last_user + 1 :] if m.speaker not in (USER_ID, WAITER_ID)]
        question = log[last_user].text.rstrip().endswith("?")
        if not after:
            notes.append(
                f"O {state.user_name} acabou de falar."
                + (" Ele fez uma pergunta: responda a pergunta dele de forma direta antes de qualquer outra coisa." if question else "")
            )
        elif len(after) <= 4:
            notes.append(
                f"Já responderam ao {state.user_name}. Agora fale com quem está na mesa: reaja ao que outra pessoa disse "
                f"depois dele, discordando, completando ou brincando. Só fale de novo com o {state.user_name} se ele for "
                "diretamente o assunto."
                + (" (A pergunta dele ainda não teve resposta direta? Então responda.)" if question and len(after) == 1 else "")
            )
    agent_msgs = [m for m in log if m.speaker not in (USER_ID, WAITER_ID)][-3:]
    if sum(m.text.rstrip().endswith("?") for m in agent_msgs) >= 2:
        notes.append("As últimas falas terminaram em pergunta. A sua NÃO deve terminar com pergunta.")
    return "\n".join(f"- {n}" for n in notes)


def _base(p: Persona, state: TableState, personas: dict[str, Persona], window: int, snippets: list[str]) -> str:
    others = ", ".join(x.nome for x in personas.values() if x.id != p.id)
    ag = state.agent(p.id)
    points = "\n".join(f"- {x}" for x in ag.points[-6:]) or "- (nada ainda)"
    parts = [
        f"Você é {p.nome}, sentado numa mesa de bar, à noite, com {others} e o {state.user_name}. "
        f"O tema da noite é: {state.topic}.",
        f"Sua ficha:\n{p.ficha()}",
    ]
    if snippets:
        parts.append(
            "Trechos reais seus (livros, entrevistas, falas) que têm a ver com o assunto. Use para soar como você "
            "e pensar como você, sem copiar frases inteiras:\n" + "\n---\n".join(snippets)
        )
    if state.summary:
        parts.append(f"O que já rolou na mesa antes (resumo):\n{state.summary}")
    parts.append(f"Pontos que VOCÊ já defendeu hoje (não repita, avance):\n{points}")
    parts.append(f"Sua agenda até agora: {ag.agenda or '(ainda não definida)'}")
    if state.thread:
        parts.append(f"Fio atual da conversa: {state.thread}")
    parts.append(f"As últimas falas:\n{transcript(state, personas, window)}")
    if state.user_profile.strip():
        parts.append(
            f"Contexto de fundo sobre o {state.user_name}, só para você não dizer nada que contradiga quem ele é: "
            f"{state.user_profile}\nRegra: não mencione nenhum detalhe desse contexto que o {state.user_name} não "
            "tenha trazido ele mesmo nesta conversa."
        )
    return "\n\n".join(parts)


def listen_prompt(p: Persona, state: TableState, personas: dict[str, Persona], window: int, snippets: list[str]) -> str:
    return f"""{_base(p, state, personas, window, snippets)}

Esta é a sua voz interior: ninguém lê o que você escreve aqui. Uma conversa de bar segue um fio: as pessoas
respondem umas às outras, concordam, discordam, contam um caso. Pense no que você acrescentaria AO FIO ATUAL.

Ângulos seus que você ainda não usou hoje: {free_angles(p, state)}.

Decida:
- vontade (0 a 10): alta se te citaram, chamaram ou atacaram, se alguém disse algo que contradiz frontalmente
  o que você pensa, ou se você tem algo NOVO e forte a acrescentar. Baixa se você acabou de falar, se só
  repetiria o que já disse, ou se o assunto não te toca. Em mesa de bar a maioria fica quieta a maior parte do tempo.
- pensamento: uma frase curta em primeira pessoa com o que você diria sobre o fio atual, de preferência
  concordando ou discordando de algo específico que alguém disse.
- agenda: aonde você quer levar a conversa hoje, em uma frase. Mantenha ou mude se já foi esgotada.
- alvo: com quem você quer falar, ou "mesa".

Responda só com JSON: {{"vontade": 0, "pensamento": "", "agenda": "", "alvo": ""}}"""


def speak_prompt(
    p: Persona,
    state: TableState,
    personas: dict[str, Persona],
    window: int,
    snippets: list[str],
    aside: bool = False,
    extra: str = "",
    style: str = "",
) -> str:
    ag = state.agent(p.id)
    recent_moves = ", ".join(ag.moves[-3:]) or "nenhuma ainda"
    length = "É um aparte: uma única frase curta." if aside else "De 1 a 3 frases curtas."
    return f"""{_base(p, state, personas, window, snippets)}

{('Momento da conversa:' + chr(10) + table_situation(state, p) + chr(10)) if table_situation(state, p) else ''}{('Registro desta fala: ' + style + chr(10)) if style else ''}
Seu impulso de agora há pouco: "{ag.thought}" (é só um impulso, não precisa falar disso).
Você quer falar com: {ag.target or 'mesa'}.
Ângulos seus ainda não usados hoje: {free_angles(p, state)}.

Antes de falar, PENSE como {p.nome} pensaria de verdade, e não como um resumo da sua obra. Uma pessoa
inteligente numa mesa de bar não encaixa sua tese principal em tudo: ela escuta, percebe o que tem de certo e
de errado no que foi dito, às vezes concede, às vezes muda de ideia, conta um caso, faz piada, faz uma pergunta
que realmente quer ver respondida.

Passo 1, leitura: o que exatamente a última pessoa (ou quem você quer responder) afirmou? O que tem de
verdadeiro nisso, mesmo do seu ponto de vista?
Passo 2, reação honesta: onde você discorda de fato, e por quê, com um argumento específico para ESSE caso, e
não a sua tese de sempre? Se não discorda, diga onde concorda e o que acrescenta.
Passo 3, jogada: escolha UMA, diferente das suas últimas ({recent_moves}): concordar em parte e virar o
argumento; contraexemplo concreto; pergunta genuína; caso da sua vida; provocar outro da mesa pelo nome; admitir
que mudou de ideia; piada ou ironia.
Passo 4, fala.

Regras da fala:
- Varie o formato: nem toda fala é réplica + exemplo + pergunta. Às vezes é só uma reação curta, uma concessão,
  uma piada ou um caso sem moral no fim.
- Português do Brasil de conversa de bar, no seu jeito de falar. {length} Varie o tamanho: em bar muita fala tem
  de 5 a 15 palavras, e nenhuma passa de 40.
- Nem toda fala precisa ser espirituosa ou fechar com uma tirada. Às vezes só concorde, pergunte algo simples,
  conte um fato ou discorde sem floreio. Falas polidas demais soam como texto escrito.
- A mesa é uma roda de amigos, não uma entrevista com o {state.user_name}. Se a última fala foi de outra pessoa
  da mesa, responda a ela. Discuta com os outros, provoque, concorde com eles.
- Proibido: repetir sua tese principal com outras palavras, reciclar pontos que você já defendeu, propor
  "testes" ou exercícios, dar conselho de autoajuda, começar a fala com o nome de alguém, citar livros ou usar
  jargão, comentar que é de outra época.
- Se usar um conceito seu, explique com um exemplo do dia a dia.
- Só fale da vida pessoal do {state.user_name} se ele mesmo trouxe isso nesta conversa.
- Pergunta no final só de vez em quando.
- Quase nunca use ação entre asteriscos (*ri*, *ergue o copo*). No máximo uma a cada quatro falas suas.
- Nunca invente citação literal.
- Se o {state.user_name} mostrar sofrimento real, saia do personagem e responda com gentileza.
{extra}
Responda só com JSON, preenchendo os campos nesta ordem: {{"leitura": "passo 1, curto", "reacao": "passo 2, curto",
"jogada": "nome da jogada", "fala": "a fala, sem o seu nome na frente", "ponto": "o ponto que você defendeu, em
até 12 palavras", "angulo": "ângulo usado, ou novo"}}"""


def waiter_prompt(state: TableState, personas: dict[str, Persona], window: int) -> str:
    names = ", ".join(p.nome for p in personas.values())
    summary = f"Resumo anterior:\n{state.summary}\n\n" if state.summary else ""
    return f"""Você é o garçom de um bar, observando uma mesa onde {names} e o {state.user_name} conversam.
Tema da noite: {state.topic}.

{summary}Últimas falas:
{transcript(state, personas, window)}

Faça quatro coisas:
1. Atualize o resumo da conversa em até 5 frases simples: quais fios já foram discutidos e quem defendeu o quê.
2. Diga se o fio atual esgotou: as pessoas estão repetindo ideias, girando em círculo ou paradas no mesmo ponto?
3. Se esgotou, escreva o que um garçom de boteco diria ao passar pela mesa com a bandeja: uma frase curta (no máximo
   20 palavras), informal, que puxe um fio NOVO e concreto dentro do tema, como uma situação do dia a dia ou uma
   pergunta solta. Nada de resumir o debate, costurar os temas, dar lição de moral ou falar da vida pessoal de
   ninguém da mesa. Se não esgotou, deixe vazio.
4. Diga em uma frase simples qual é o fio da conversa agora.

Responda só com JSON: {{"resumo": "", "esgotado": false, "provocacao": "", "fio": ""}}"""
