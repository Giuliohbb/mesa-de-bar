"""Checagens baratas, sem LLM, aplicadas a cada fala gerada.

São as mesmas regras que o harness de avaliação usa como métrica, então
o que é barrado aqui também aparece no relatório.
"""

from __future__ import annotations

import re
import unicodedata

# Muletas que apareceram nos testes e devem forçar a fala a ser refeita.
TICS = re.compile(
    r"n[aã]o vivi (pra|para) ver|na minha [eé]poca|no meu tempo n[aã]o (havia|tinha)|esses aplicativos"
    r"|fa[cç]a um teste|teste simples|tenta (passar|viver) (uns|tr[eê]s)",
    re.IGNORECASE,
)

JARGON = re.compile(
    r"\b(ressentimento|mimétic\w*|mediador|vontade de pot[eê]ncia|espectador imparcial|amor fati"
    r"|eterno retorno|sanç[aã]o da v[ií]tima|premeditatio|ataraxia|übermensch|super-homem)\b",
    re.IGNORECASE,
)

_STOP = {
    "para", "pela", "pelo", "como", "mais", "mas", "isso", "esse", "essa", "este", "esta", "voce", "voces",
    "quando", "porque", "pois", "entao", "ainda", "sobre", "muito", "muita", "todo", "toda", "tudo", "mesmo",
    "rafa", "anos", "quer", "estuda", "faculdade",
}


ACTION = re.compile(r"\*[^*\n]{1,80}\*")


def strip_actions(text: str) -> str:
    out = re.sub(r"\s{2,}", " ", ACTION.sub("", text)).strip()
    return out[:1].upper() + out[1:] if out else out


def words(text: str) -> set[str]:
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {w for w in re.split(r"[^a-z]+", t) if len(w) > 3 and w not in _STOP}


def jaccard(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    if len(wa) < 4 or not wb:
        return 0.0
    inter = len(wa & wb)
    return inter / (len(wa) + len(wb) - inter or 1)


def _opening(text: str, n: int = 2) -> str:
    t = unicodedata.normalize("NFD", ACTION.sub("", text).lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z]+", t)[:n])


def same_opening(text: str, previous: list[str]) -> bool:
    o = _opening(text)
    return bool(o) and len(o.split()) == 2 and any(_opening(p) == o for p in previous)


def max_similarity(text: str, previous: list[str]) -> float:
    return max((jaccard(text, p) for p in previous), default=0.0)


def vocative_pattern(names: list[str]) -> re.Pattern[str]:
    alts = sorted({re.escape(n) for full in names for n in [full, *full.split()] if len(n) > 2}, key=len, reverse=True)
    return re.compile(
        r"^\s*(?:\*[^*]+\*\s*)?(?:(?:ô|ó|olha|veja|escuta|meu caro|caro|rapaz|meu jovem|meu filho)\s+)?(?:"
        + "|".join(alts)
        + r")\s*[,!:]\s*",
        re.IGNORECASE,
    )


def strip_vocative(text: str, pattern: re.Pattern[str]) -> str:
    m = pattern.match(text)
    if not m:
        return text.strip()
    rest = text[m.end():].strip()
    return rest[:1].upper() + rest[1:]


def leaks_profile(text: str, profile: str, user_said: str, topic: str) -> bool:
    """True se a fala cita algo do perfil do usuário que ele não trouxe na conversa."""
    said = words(user_said + " " + topic)
    spoken = words(text)
    if any(w in spoken and w not in said for w in words(profile)):
        return True
    return bool(re.search(r"\b\d+\s*milh", text, re.IGNORECASE)) and not re.search(r"\d", user_said)


def starts_with_vocative(text: str, pattern: re.Pattern[str]) -> bool:
    return bool(pattern.match(text))
