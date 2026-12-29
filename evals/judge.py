"""Juiz por LLM: avalia a conversa inteira com uma rubrica fixa.

A rubrica nasce do que soou falso nos testes manuais. Quando aparecer um
problema novo, ele entra aqui como critério.
"""

from __future__ import annotations

from mesa.config import StageConfig
from mesa.llm import LLM
from mesa.personas import Persona
from mesa.prompts import transcript
from mesa.state import TableState

RUBRIC = """Critérios (nota de 1 a 5, 5 é o melhor):
- fio: a conversa segue um fio? As pessoas respondem umas às outras, ou cada um solta seu monólogo?
- roda_de_amigos: parece uma roda de amigos discutindo entre si, ou uma entrevista em que todos só respondem ao usuário?
- especificidade: as falas reagem ao que foi dito com argumentos específicos, ou encaixam a ideia mais famosa de cada um em qualquer assunto?
- naturalidade: soa como conversa de bar falada (curta, viva, com concessões, piadas, perguntas reais), ou como texto escrito?
- simplicidade: dá pra acompanhar sem ter lido os autores, ou tem referências e jargão que deixam o leigo boiando?
- variedade: cada personagem traz coisas diferentes ao longo da conversa, ou repete as mesmas frases e ideias?
- responde_usuario: quando o usuário pergunta algo, especialmente pra mesa toda, ele recebe respostas de verdade, com opinião, ou a mesa foge pra piadas e comentários entre si?
- substancia: cada fala tem uma opinião clara com um porquê, ou a conversa vira uma troca de tiradas, casos soltos e comentários sobre detalhes da fala anterior?
- fidelidade (por personagem): soa como essa pessoa pensaria e falaria de verdade, com o temperamento e as ideias dela?"""


def judge_prompt(state: TableState, personas: list[Persona]) -> str:
    pmap = {p.id: p for p in personas}
    fichas = "\n\n".join(p.ficha() for p in personas)
    return f"""Você avalia a qualidade de uma simulação de conversa de bar entre personas de IA e um usuário real.
Seja exigente: nota 5 só para algo que pareceria uma conversa real entre essas pessoas.

Fichas das personas:
{fichas}

Tema: {state.topic}

Conversa completa:
{transcript(state, pmap, 10_000)}

{RUBRIC}

Depois das notas, aponte as 3 piores falas (copie o começo de cada uma) e diga em uma frase o que soou falso,
e a 1 melhor fala e por quê.

Responda só com JSON:
{{"fio": 0, "roda_de_amigos": 0, "especificidade": 0, "naturalidade": 0, "simplicidade": 0, "variedade": 0,
"responde_usuario": 0, "substancia": 0,
"fidelidade": {{"id_da_persona": 0}}, "piores": [{{"fala": "", "problema": ""}}], "melhor": {{"fala": "", "porque": ""}},
"resumo": "duas frases sobre o principal problema a atacar na próxima iteração"}}"""


async def judge(state: TableState, personas: list[Persona], llm: LLM, stage: StageConfig) -> dict:
    return await llm.complete_json(judge_prompt(state, personas), stage)
