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
    return personas[pid].nome if pid in personas else pid


def heard_by(m, viewer: str | None) -> bool:
    """Conversa de canto só é ouvida por quem estava no canto."""
    private = m.meta.get("privado")
    return viewer is None or not private or viewer in private


def transcript(state: TableState, personas: dict[str, Persona], window: int, viewer: str | None = None) -> str:
    lines = []
    visible = [m for m in state.log if heard_by(m, viewer)]
    for m in visible[-window:]:
        if m.kind == "evento":
            lines.append(f"({m.text})")
            continue
        tag = " (aparte)" if m.kind == "aparte" else ""
        tag += " (no canto)" if m.meta.get("privado") and viewer is None else ""
        lines.append(f"{speaker_name(state, personas, m.speaker)}{tag}: {m.text}")
    return "\n".join(lines) or "(ninguém falou ainda)"


def free_angles(p: Persona, state: TableState) -> str:
    used = state.agent(p.id).angles_used[-5:]
    free = [a for a in p.angulos if a not in used] or p.angulos
    return "; ".join(free)


GROUP_WORDS = ("vocês", "voces", "vcs", "a mesa", "todo mundo", "cada um", "pessoal", "meus amigos", "gente,")


def is_group_question(text: str) -> bool:
    t = text.lower()
    return "?" in t and (any(w in t for w in GROUP_WORDS) or "opini" in t)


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
        utext = log[last_user].text.strip()
        question = utext.endswith("?") or "?" in utext
        if is_group_question(utext) and len(after) < 3 and not (persona and any(m.speaker == persona.id for m in after)):
            notes.append(
                f"O {state.user_name} fez uma pergunta pra mesa toda: \"{utext[:300]}\". Responda VOCÊ a pergunta dele, "
                "com a sua opinião de verdade e o porquê. Pode concordar ou discordar de quem já respondeu, mas a "
                "pergunta dele vem primeiro, e não fuja dela pra comentar a fala de outro."
            )
        elif not after:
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
    if state.bridge and state.bridge_uses > 0 and not (last and last.text.rstrip().endswith("?")):
        notes.append(f"O assunto atual já deu o que tinha que dar. Se fizer sentido, deixe a conversa escorregar pra "
                     f"\"{state.bridge}\" por associação com algo que foi dito, com um caso ou um \"isso me lembra\". "
                     "Nunca anuncie que está mudando de assunto.")
    agent_msgs = [m for m in log if m.speaker not in (USER_ID, WAITER_ID)][-3:]
    if sum(m.text.rstrip().endswith("?") for m in agent_msgs) >= 2:
        notes.append("As últimas falas terminaram em pergunta. A sua NÃO deve terminar com pergunta.")
    return "\n".join(f"- {n}" for n in notes)


def setting(p: Persona, state: TableState, personas: dict[str, Persona]) -> str:
    if state.side:
        others = [personas[x].nome for x in state.side if x != p.id and x in personas]
        with_ = (", ".join(others) + " e o " + state.user_name) if others else f"o {state.user_name}"
        return (f"Você é {p.nome}. Você e {with_} saíram um pouco da mesa do bar pra conversar num canto, só vocês. "
                f"A conversa da mesa era sobre: {state.topic}.")
    others = ", ".join(x.nome for x in personas.values() if x.id != p.id)
    return (f"Você é {p.nome}, sentado numa mesa de bar, à noite, com {others} e o {state.user_name}. "
            f"O tema da noite é: {state.topic}.")


def _base(p: Persona, state: TableState, personas: dict[str, Persona], window: int, snippets: list[str]) -> str:
    ag = state.agent(p.id)
    points = "\n".join(f"- {x}" for x in ag.points[-6:]) or "- (nada ainda)"
    parts = [setting(p, state, personas), f"Sua ficha:\n{p.ficha()}"]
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
    parts.append(f"As últimas falas que você ouviu:\n{transcript(state, personas, window, viewer=p.id)}")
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
  o que você pensa, se a conversa tocou num dos assuntos que te fazem entrar com tudo, ou se o assunto lembra algo
  que você viveu ou alguém que você conhece. Também alta se você tem algo NOVO e forte a acrescentar.
  Se tocou num assunto que você desvia, fique quieto ou entre só pra desviar. Baixa se você acabou de falar, se só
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
    if aside:
        length = "É um aparte: uma única frase curta."
    elif state.side:
        length = ("Vocês estão a dois no canto, então aqui dá pra desenvolver: de 2 a 5 frases, até 90 palavras, "
                  "mas sem virar palestra.")
    else:
        length = "De 1 a 4 frases."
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
- Toda fala precisa ter uma opinião sua clara sobre o que está em jogo, com o porquê. Caso e piada são tempero, não
  o prato: só use se sustentarem o seu ponto. Uma fala que é só piada ou só caso, sem ponto, não serve.
- Responda à ideia de quem falou, não a um detalhe da fala dele. Nada de ficar comentando o sofá, a esposa ou o
  carro que alguém citou só pra fazer graça.
- Varie o formato: nem toda fala é réplica + exemplo + pergunta. Às vezes é só uma reação curta, uma concessão,
  uma piada ou um caso sem moral no fim.
- Português do Brasil de conversa de bar, no seu jeito de falar. {length}{'' if state.side else ' Varie o tamanho: às vezes uma frase, às vezes três ou quatro, e nenhuma passa de 60 palavras.'}
- Se for dar um exemplo (nem sempre precisa), tire da sua vida antes de tirar da sua obra: algo do seu trabalho, do seu dia a dia,
  ou de alguém que você conhece (um parente, um amigo, um colega, um rival), contado como caso. É assim que gente de
  verdade argumenta numa mesa.
- Pense em quem está ouvindo. A mesma opinião muda conforme a pessoa: o que vale pra um disciplinado não vale pra um
  desorganizado. Se alguém trouxer um "depende de quem" que faz sentido, pode concordar na hora e ajustar o que disse.{CANTO if state.side else ''}
- Nem toda fala precisa ser espirituosa ou fechar com uma tirada. Na maioria das vezes, só diga o que pensa e por
  quê, sem floreio. Tirada em toda fala soa como roteiro de comédia.
- {'Aqui no canto é uma conversa entre vocês, então fale com quem está com você, de igual pra igual.' if state.side else f'A mesa é uma roda de amigos, não uma entrevista com o {state.user_name}. Se a última fala foi de outra pessoa da mesa, responda a ela. Discuta com os outros, provoque, concorde com eles.'}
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


CANTO = """
- Conversa no canto é diferente da mesa: fiquem em um ou dois assuntos e aprofundem. Exponha sua visão por inteiro,
  com o porquê. Conte mais da sua vida (trabalho, gente próxima, o que te preocupa) e pergunte da vida do outro
  quando fizer sentido. Pode ser mais pessoal do que seria na frente de todo mundo."""


def waiter_prompt(state: TableState, personas: dict[str, Persona], window: int) -> str:
    names = ", ".join(p.nome for p in personas.values())
    summary = f"Resumo anterior:\n{state.summary}\n\n" if state.summary else ""
    return f"""Você é o garçom de um bar, observando uma mesa onde {names} e o {state.user_name} conversam.
Tema da noite: {state.topic}.

{summary}Últimas falas:
{transcript(state, personas, window, viewer=WAITER_ID)}

Faça quatro coisas:
1. Atualize o resumo da conversa em até 5 frases simples: quais fios já foram discutidos e quem defendeu o quê.
2. Diga se o fio atual esgotou: as pessoas estão repetindo ideias, girando em círculo ou paradas no mesmo ponto?
3. Se esgotou, escreva o que um garçom de boteco diria ao passar pela mesa com a bandeja: uma frase curta (no máximo
   20 palavras), informal, que puxe um fio NOVO e concreto dentro do tema, como uma situação do dia a dia ou uma
   pergunta solta. Nada de resumir o debate, costurar os temas, dar lição de moral ou falar da vida pessoal de
   ninguém da mesa. Se não esgotou, deixe vazio.
4. Diga em uma frase simples qual é o fio da conversa agora.
5. Diga um assunto vizinho pra onde a conversa poderia escorregar naturalmente, por associação com algo que já foi
   dito (como de economia pra política, de política pra cabeça das pessoas, de trabalho pra ambição pessoal).

Responda só com JSON: {{"resumo": "", "esgotado": false, "provocacao": "", "fio": "", "ponte": ""}}"""
