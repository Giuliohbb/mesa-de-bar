"""Carrega as personas de arquivos YAML em personas/<mesa>/*.yaml."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PERSONAS_DIR = ROOT / "personas"


@dataclass
class Persona:
    id: str
    nome: str
    vida: str
    resumo: str
    como_fala: str
    ideias: list[str]
    casos: list[str]
    angulos: list[str]
    adversarios: str = ""
    apelidos: list[str] = field(default_factory=list)
    cor: str = "#888888"
    circulo: list[str] = field(default_factory=list)  # gente da vida da pessoa, pra exemplos concretos
    temas_quentes: list[str] = field(default_factory=list)  # assuntos que fazem a pessoa entrar com tudo
    temas_evita: list[str] = field(default_factory=list)  # assuntos que ela desvia ou responde seco
    contradicoes: list[str] = field(default_factory=list)  # o que ela diz contra o que ela vive

    @property
    def mention_re(self) -> re.Pattern[str]:
        names = [self.nome, *self.nome.split(), *self.apelidos]
        alts = sorted({re.escape(n) for n in names if len(n) > 2}, key=len, reverse=True)
        return re.compile(r"\b(" + "|".join(alts) + r")\b", re.IGNORECASE)

    def ficha(self) -> str:
        parts = [
            f"{self.nome} ({self.vida}). {self.resumo}",
            f"Como fala: {self.como_fala}",
            "Ideias centrais:\n" + "\n".join(f"- {i}" for i in self.ideias),
        ]
        if self.casos:
            parts.append("Casos e histórias que conta:\n" + "\n".join(f"- {c}" for c in self.casos))
        if self.circulo:
            parts.append("Gente da sua vida, que você cita quando quer dar um exemplo:\n" + "\n".join(f"- {c}" for c in self.circulo))
        if self.adversarios:
            parts.append(f"Com quem implica: {self.adversarios}")
        if self.temas_quentes:
            parts.append("Assuntos que te fazem entrar com tudo: " + "; ".join(self.temas_quentes))
        if self.temas_evita:
            parts.append("Assuntos que você desvia ou responde seco: " + "; ".join(self.temas_evita))
        if self.contradicoes:
            parts.append("Contradições entre o que você diz e o que você viveu, que os outros podem jogar na sua cara "
                         "(você nem sempre admite): " + "; ".join(self.contradicoes))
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
        personas.append(Persona(**data))
    order = (folder / "_ordem.txt")
    if order.exists():
        ids = [l.strip() for l in order.read_text().splitlines() if l.strip()]
        personas.sort(key=lambda p: ids.index(p.id) if p.id in ids else 99)
    return personas
