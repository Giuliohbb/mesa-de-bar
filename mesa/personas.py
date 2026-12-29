"""Carrega as personas de arquivos YAML em personas/<mesa>/*.yaml."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PERSONAS_DIR = ROOT / "personas"


KNOWN = {
    "id", "nome", "vida", "resumo", "como_fala", "ideias", "casos", "angulos", "adversarios", "apelidos", "cor",
    "circulo", "temas_quentes", "temas_evita", "contradicoes",
}
# Campos que ficam fora do prompt (servem pra pesquisa e auditoria).
HIDDEN = {"fontes", "corpus_fontes", "incertezas"}
LABELS = {
    "trajetoria": "Sua trajetória",
    "visoes": "O que você pensa sobre temas do dia a dia",
    "habitos": "Hábitos e jeito de viver",
    "relacao_com_a_mesa": "O que você acha das outras pessoas que costumam sentar nessa mesa",
}


def _render(value, indent: str = "") -> str:
    if isinstance(value, dict):
        return "\n".join(f"{indent}- {k.replace('_', ' ')}: {_render(v, indent + '  ').lstrip('- ')}" if not isinstance(v, (dict, list))
                         else f"{indent}- {k.replace('_', ' ')}:\n{_render(v, indent + '  ')}" for k, v in value.items())
    if isinstance(value, list):
        return "\n".join(f"{indent}- {_render(v, indent + '  ').strip()}" if not isinstance(v, dict)
                         else f"{indent}- " + "; ".join(f"{k}: {x}" for k, x in v.items() if k != "fonte") for v in value)
    return f"{indent}{value}"


@dataclass
class Persona:
    id: str
    nome: str
    vida: str
    resumo: str
    como_fala: str | dict
    ideias: list
    casos: list
    angulos: list[str]
    adversarios: str = ""
    apelidos: list[str] = field(default_factory=list)
    cor: str = "#888888"
    circulo: list = field(default_factory=list)  # gente da vida da pessoa, pra exemplos concretos
    temas_quentes: list = field(default_factory=list)  # assuntos que fazem a pessoa entrar com tudo
    temas_evita: list = field(default_factory=list)  # assuntos que ela desvia ou responde seco
    contradicoes: list = field(default_factory=list)  # o que ela diz contra o que ela vive
    extra: dict = field(default_factory=dict)  # campos novos do esquema (ver docs/PERSONA_SCHEMA.md)

    @classmethod
    def from_dict(cls, data: dict) -> "Persona":
        known = {k: v for k, v in data.items() if k in KNOWN}
        extra = {k: v for k, v in data.items() if k not in KNOWN}
        return cls(**known, extra=extra)

    @property
    def mention_re(self) -> re.Pattern[str]:
        names = [self.nome, *self.nome.split(), *self.apelidos]
        alts = sorted({re.escape(n) for n in names if len(n) > 2}, key=len, reverse=True)
        return re.compile(r"\b(" + "|".join(alts) + r")\b", re.IGNORECASE)

    def ficha(self) -> str:
        parts = [f"{self.nome} ({self.vida}). {self.resumo}"]
        if "trajetoria" in self.extra:
            parts.append(f"{LABELS['trajetoria']}:\n{_render(self.extra['trajetoria'])}")
        parts.append(f"Como fala:\n{_render(self.como_fala)}" if isinstance(self.como_fala, dict) else f"Como fala: {self.como_fala}")
        parts.append("Ideias centrais:\n" + _render(self.ideias))
        if self.casos:
            parts.append("Casos e histórias que conta:\n" + _render(self.casos))
        if self.circulo:
            parts.append("Gente da sua vida, que você cita quando quer dar um exemplo:\n" + _render(self.circulo))
        for key, value in self.extra.items():
            if key in HIDDEN or key == "trajetoria":
                continue
            parts.append(f"{LABELS.get(key, key.replace('_', ' ').capitalize())}:\n{_render(value)}")
        if self.adversarios:
            parts.append(f"Com quem implica: {self.adversarios}")
        if self.temas_quentes:
            parts.append("Assuntos que te fazem entrar com tudo:\n" + _render(self.temas_quentes))
        if self.temas_evita:
            parts.append("Assuntos que você desvia ou responde seco:\n" + _render(self.temas_evita))
        if self.contradicoes:
            parts.append("Contradições entre o que você diz e o que você viveu, que os outros podem jogar na sua cara "
                         "(você nem sempre admite):\n" + _render(self.contradicoes))
        return "\n\n".join(parts)


def list_tables() -> list[str]:
    return sorted(p.name for p in PERSONAS_DIR.iterdir() if p.is_dir())


def load_table(name: str) -> list[Persona]:
    folder = PERSONAS_DIR / name
    if not folder.is_dir():
        raise FileNotFoundError(f"Mesa '{name}' não existe. Opções: {', '.join(list_tables())}")
    personas = []
    for f in sorted(folder.glob("*.yaml")):
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        personas.append(Persona.from_dict(data))
    order = (folder / "_ordem.txt")
    if order.exists():
        ids = [l.strip() for l in order.read_text().splitlines() if l.strip()]
        personas.sort(key=lambda p: ids.index(p.id) if p.id in ids else 99)
    return personas
