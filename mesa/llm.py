"""Cliente de LLM com saída JSON e contagem de tokens.

`LLM` é um protocolo: qualquer objeto com `complete` e `complete_json`
serve, o que permite trocar por um cliente falso nos testes.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from .config import StageConfig


class LLM(Protocol):
    async def complete(self, prompt: str, stage: StageConfig, system: str | None = None) -> str: ...

    async def complete_json(self, prompt: str, stage: StageConfig, system: str | None = None) -> dict[str, Any]: ...


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    by_model: dict[str, list[int]] = field(default_factory=dict)

    def add(self, model: str, inp: int, out: int) -> None:
        self.calls += 1
        self.input_tokens += inp
        self.output_tokens += out
        m = self.by_model.setdefault(model, [0, 0, 0])
        m[0] += 1
        m[1] += inp
        m[2] += out


def parse_json(text: str) -> dict[str, Any]:
    """Extrai o primeiro objeto JSON do texto, tolerando cercas de código."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    if start == -1:
        raise ValueError(f"Sem JSON na resposta: {text[:200]!r}")
    depth = 0
    in_str = False
    esc = False
    for i, ch in enumerate(text[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : i + 1])
    raise ValueError(f"JSON incompleto na resposta: {text[:200]!r}")


class AnthropicLLM:
    def __init__(self, api_key: str | None = None, max_concurrency: int = 8):
        from anthropic import AsyncAnthropic

        self.client = AsyncAnthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))
        self.usage = Usage()
        self._sem = asyncio.Semaphore(max_concurrency)

    async def complete(self, prompt: str, stage: StageConfig, system: str | None = None) -> str:
        kwargs: dict[str, Any] = {
            "model": stage.model,
            "max_tokens": stage.max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system
        if stage.temperature is not None:
            kwargs["temperature"] = stage.temperature
        async with self._sem:
            resp = await self.client.messages.create(**kwargs)
        self.usage.add(stage.model, resp.usage.input_tokens, resp.usage.output_tokens)
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")

    async def complete_json(self, prompt: str, stage: StageConfig, system: str | None = None) -> dict[str, Any]:
        text = await self.complete(prompt, stage, system)
        try:
            return parse_json(text)
        except ValueError:
            retry = prompt + "\n\nSua resposta anterior não era JSON válido. Responda SOMENTE com o objeto JSON."
            return parse_json(await self.complete(retry, stage, system))
