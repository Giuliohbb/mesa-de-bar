"""Testes offline: um LLM falso responde de forma previsível, sem rede nem chave."""

import random

import pytest

from evals.metrics import rule_metrics
from mesa import checks
from mesa.config import DEFAULT
from mesa.orchestrator import Table
from mesa.personas import list_tables, load_table
from mesa.state import TableState


class FakeLLM:
    def __init__(self):
        self.calls = []
        self.n = 0

    async def complete(self, prompt, stage, system=None):
        return ""

    async def complete_json(self, prompt, stage, system=None):
        self.calls.append(prompt)
        self.n += 1
        if "garçom de um bar" in prompt:
            return {"resumo": "falaram de ambição", "esgotado": True, "provocacao": "E quem paga a conta hoje?", "fio": "quem paga a conta"}
        if "voz interior" in prompt:
            urge = 9 if prompt.startswith("Você é Charlie Munger") else 4
            return {"vontade": urge, "pensamento": "algo novo", "agenda": "falar de incentivos", "alvo": "mesa"}
        return {
            "leitura": "ele disse x",
            "reacao": "discordo",
            "jogada": "contraexemplo",
            "fala": f"Rafa, fala número {self.n} sobre um assunto completamente diferente {self.n * 7}",
            "ponto": f"ponto {self.n}",
            "angulo": "inversão",
        }


def test_tables_load():
    assert set(list_tables()) >= {"classica", "moderna"}
    for t in list_tables():
        ps = load_table(t)
        assert len(ps) >= 6
        for p in ps:
            assert p.angulos and p.ideias and p.como_fala
            assert p.mention_re.search(p.nome)


def test_strip_vocative():
    pat = checks.vocative_pattern(["Rafa", "Charlie Munger"])
    assert checks.strip_vocative("Rafa, isso é bobagem.", pat) == "Isso é bobagem."
    assert checks.strip_vocative("Olha Munger, você erra.", pat) == "Você erra."
    assert checks.strip_vocative("O Rafa disse algo bom.", pat) == "O Rafa disse algo bom."


def test_profile_leak():
    prof = "Rafa, 30 anos, quer comprar um veleiro, mora em Recife."
    assert checks.leaks_profile("Esse veleiro vem de onde?", prof, "eu gosto de carros", "ambição")
    assert not checks.leaks_profile("Esse veleiro vem de onde?", prof, "quero comprar um veleiro", "ambição")


def test_tics_and_similarity():
    assert checks.TICS.search("Eu não vivi pra ver esses aplicativos")
    assert checks.jaccard("a fortuna empresta e cobra sem avisar ninguém", "a fortuna empresta e cobra sem avisar ninguém") == 1.0


async def test_full_turn_runs_and_cleans_output():
    personas = load_table("moderna")
    state = TableState(table="moderna", topic="inveja")
    llm = FakeLLM()
    table = Table(personas, state, llm, DEFAULT, rng=random.Random(1))
    table.user_says("Acho que inveja move o mundo.")
    events = []
    for _ in range(4):
        events += await table.turn()
    spoken = [e.message for e in events if e.kind == "spoke"]
    assert spoken, "alguém deveria ter falado"
    assert all(not m.text.startswith("Rafa") for m in spoken), "vocativo deveria ser removido"
    assert state.summary == "falaram de ambição"
    assert state.bridge == "E quem paga a conta hoje?"  # garçom não fala, só sugere a ponte
    first_speaker = spoken[0].speaker
    assert first_speaker == "munger"  # maior vontade no LLM falso


async def test_metrics_shape():
    personas = load_table("classica")
    state = TableState(table="classica", topic="vaidade")
    table = Table(personas, state, FakeLLM(), DEFAULT, rng=random.Random(2))
    for _ in range(3):
        await table.turn()
    m = rule_metrics(state, personas)
    assert m["falas"] >= 3
    assert 0 <= m["equilibrio_turnos"] <= 1


async def test_eval_scenario_and_report(tmp_path):
    from evals.run_eval import load_scenarios, report, run_scenario
    from mesa.llm import Usage

    class JudgeFake(FakeLLM):
        async def complete_json(self, prompt, stage, system=None):
            if "Você avalia a qualidade" in prompt:
                return {"fio": 3, "roda_de_amigos": 2, "especificidade": 3, "naturalidade": 3, "simplicidade": 4,
                        "variedade": 3, "fidelidade": {"munger": 4}, "piores": [{"fala": "x", "problema": "y"}],
                        "melhor": {"fala": "z", "porque": "w"}, "resumo": "ok"}
            return await super().complete_json(prompt, stage, system)

    sc = load_scenarios("mesa_sozinha")[0] | {"turnos": 3}
    r = await run_scenario(sc, JudgeFake(), DEFAULT, use_judge=True, seed=3)
    assert r["juiz"]["fio"] == 3
    md = report([r], Usage(), tmp_path)
    assert "mesa_sozinha" in md and "Juiz" in md


def test_llm_helpers(monkeypatch):
    from mesa import llm as L

    assert L._alias("claude-haiku-5-5") == "haiku" and L._alias("claude-opus-5-5") == "opus"
    cc = object.__new__(L.ClaudeCodeLLM)
    cc.usage = L.Usage()
    out = '{"type":"result","is_error":false,"result":"{\\"fala\\": \\"oi\\"}","usage":{"input_tokens":10,"output_tokens":3}}'
    assert L.parse_json(cc._result(out, "claude-sonnet-5-5"))["fala"] == "oi"
    assert cc.usage.input_tokens == 10

    for var in ("ANTHROPIC_API_KEY", "MESA_BASE_URL", "MESA_PROVIDER"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(L.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError):
        L.make_llm("auto")


def test_actions_and_silence():
    assert checks.strip_actions("*ri* Isso é bobagem. *ergue o copo*") == "Isso é bobagem."
    personas = load_table("moderna")
    state = TableState(table="moderna", topic="x")
    table = Table(personas, state, FakeLLM(), DEFAULT, rng=random.Random(0))
    from mesa.state import Message
    for pid in ["jobs", "feynman", "jobs", "hitchens", "silvio", "jobs", "feynman"]:
        state.log.append(Message(pid, "fala"))
    assert table._turns_silent("munger") == 7
    assert table._turns_silent("feynman") == 0


def test_state_from_env(monkeypatch):
    monkeypatch.setenv("MESA_USER_NAME", "Bia")
    monkeypatch.delenv("MESA_USER_PROFILE", raising=False)
    s = TableState.from_env("classica", "x")
    assert s.user_name == "Bia" and s.user_profile == ""
    from mesa import prompts
    personas = load_table("classica")
    txt = prompts.listen_prompt(personas[0], s, {p.id: p for p in personas}, 10, [])
    assert "Contexto de fundo" not in txt and "Bia" in txt


def test_situation_and_opening():
    from mesa import prompts
    from mesa.state import Message
    s = TableState(table="classica", topic="x")
    s.log.append(Message("voce", "Ambição é ruim?"))
    assert "responda a pergunta" in prompts.table_situation(s)
    s.log.append(Message("girard", "Ruim nada, depende do modelo."))
    assert "Já responderam" in prompts.table_situation(s)
    assert checks.same_opening("Ruim nada. Olha só", ["Ruim nada, depende"])
    assert not checks.same_opening("Pois é, mas", ["Ruim nada, depende"])


async def test_core_and_periphery():
    personas = load_table("moderna")
    state = TableState(table="moderna", topic="x")
    table = Table(personas, state, FakeLLM(), DEFAULT, rng=random.Random(5))
    await table.listen()
    table.pick_core()
    assert len(table.core) == 3 and "munger" in table.core  # munger tem a maior vontade no LLM falso
    table.user_says("Silvio, o que você acha?")
    assert "silvio" in table.core


def test_style_hint_reaches_prompt():
    from mesa import prompts
    personas = load_table("classica")
    s = TableState(table="classica", topic="x")
    txt = prompts.speak_prompt(personas[0], s, {p.id: p for p in personas}, 10, [], style="curta e simples")
    assert "Registro desta fala: curta e simples" in txt



async def test_canto_private_and_commands():
    from mesa import prompts
    personas = load_table("moderna")
    extra = load_table("classica")
    state = TableState(table="moderna", topic="trabalho")
    table = Table(personas, state, FakeLLM(), DEFAULT, rng=random.Random(4), extra_personas=extra)

    assert "canto" in table.command("/canto feynman")
    table.user_says("Me fala mais do Brasil.")
    events = await table.turn()
    spoke = [e.message for e in events if e.kind == "spoke"]
    assert spoke and spoke[0].speaker == "feynman" and spoke[0].meta["privado"] == ["feynman"]

    pmap = table.everyone
    assert "Me fala mais do Brasil" in prompts.transcript(state, pmap, 50, viewer="feynman")
    assert "Me fala mais do Brasil" not in prompts.transcript(state, pmap, 50, viewer="jobs")
    assert "Me fala mais do Brasil" not in prompts.transcript(state, pmap, 50, viewer="garcom")

    table.command("/voltar")
    assert state.side == []
    assert "chegou" in table.command("/chamar nietzsche") and "nietzsche" in table.personas
    assert "saiu" in table.command("/tirar silvio") and "silvio" not in table.personas
    assert table.command("oi") is None


def test_persona_fields_in_ficha():
    p = next(x for x in load_table("classica") if x.id == "smith")
    f = p.ficha()
    assert "Gente da sua vida" in f and "Contradições" in f and "alfândega" in f


async def test_group_question_gets_answers():
    from mesa import prompts
    from mesa.state import Message
    assert prompts.is_group_question("E qual a opinião de vocês sobre isso?")
    assert not prompts.is_group_question("Gosto de carros.")
    personas = load_table("moderna")
    state = TableState(table="moderna", topic="x")
    table = Table(personas, state, FakeLLM(), DEFAULT, rng=random.Random(9))
    table.user_says("O que vocês acham da vaidade?")
    assert table._answering_group_question()
    note = prompts.table_situation(state, personas[1])
    assert "pergunta pra mesa toda" in note
    for _ in range(3):
        await table.turn()
    speakers = [m.speaker for m in state.log if m.speaker not in ("voce", "garcom")][:3]
    assert len(set(speakers)) == 3, speakers  # três pessoas diferentes respondem
    assert not table._answering_group_question()


async def test_eval_survives_limit_error():
    from evals.run_eval import load_scenarios, run_scenario
    from mesa.llm import UsageLimitError, ClaudeCodeLLM

    class Dying(FakeLLM):
        async def complete_json(self, prompt, stage, system=None):
            if self.n > 20:
                raise UsageLimitError("limite de uso do Claude: You've hit your limit")
            return await super().complete_json(prompt, stage, system)

    r = await run_scenario(load_scenarios("mesa_sozinha")[0], Dying(), DEFAULT, use_judge=True, seed=1)
    assert r["interrompido"]["limite"] and "juiz" not in r and r["metricas"]["falas"] >= 1
    out = '{"type":"result","is_error":true,"result":"Claude AI usage limit reached|1767000000","usage":{}}'
    assert "usage limit" in ClaudeCodeLLM._error_text(out, "")
