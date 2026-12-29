"""Cliente de LLM com saída JSON e contagem de tokens.

`LLM` é um protocolo: qualquer objeto com `complete` e `complete_json`
serve, o que permite trocar por um cliente falso nos testes.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
from dataclasses import dataclass, field
from typing import Any, Protocol

from .config import StageConfig


class UsageLimitError(RuntimeError):
    """O provedor recusou por limite de uso (assinatura ou cota). Não adianta tentar de novo agora."""


LIMIT_HINTS = ("limit", "limite", "quota", "rate", "usage", "credit", "overloaded")


def _limit_like(msg: str) -> bool:
    m = msg.lower()
    return any(h in m for h in LIMIT_HINTS)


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
        u = resp.usage
        inp = u.input_tokens + (getattr(u, "cache_read_input_tokens", 0) or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0)
        self.usage.add(stage.model, inp, u.output_tokens)
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")

    async def complete_json(self, prompt: str, stage: StageConfig, system: str | None = None) -> dict[str, Any]:
        text = await self.complete(prompt, stage, system)
        try:
            return parse_json(text)
        except ValueError:
            retry = prompt + "\n\nSua resposta anterior não era JSON válido. Responda SOMENTE com o objeto JSON."
            return parse_json(await self.complete(retry, stage, system))


def _alias(model: str) -> str:
    """Converte o nome completo do modelo no apelido que o Claude Code aceita."""
    for name in ("haiku", "sonnet", "opus"):
        if name in model:
            return name
    return model


class ClaudeCodeLLM:
    """Usa o Claude Code em modo não interativo (`claude -p`), que consome a sua
    assinatura (Pro, Max ou Ultra) quando você está logado com ela, em vez de
    créditos de API. Uso pessoal: pra oferecer o projeto a outras pessoas, use
    chave de API.
    """

    def __init__(self, max_concurrency: int = 3, timeout: float = 180):
        if not shutil.which("claude"):
            raise RuntimeError("Claude Code não encontrado. Instale e rode `claude` uma vez pra fazer login.")
        self.usage = Usage()
        self._sem = asyncio.Semaphore(max_concurrency)
        self.timeout = timeout
        # Sem isso, uma ANTHROPIC_API_KEY no ambiente teria prioridade sobre a assinatura.
        self._env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        # Pasta vazia: sem CLAUDE.md, hooks ou .mcp.json de projeto nenhum.
        import tempfile

        self._cwd = os.path.join(tempfile.gettempdir(), "mesa-claude")
        os.makedirs(self._cwd, exist_ok=True)

    async def complete(self, prompt: str, stage: StageConfig, system: str | None = None) -> str:
        sys_prompt = system or (
            "Você gera texto para uma simulação de conversa. Responda exatamente no formato pedido, sem comentários."
        )
        # Troca o prompt de sistema do Claude Code e tira ferramentas e MCP: cada chamada fica muito menor.
        args = [
            "claude", "-p", "--output-format", "json", "--model", _alias(stage.model),
            "--system-prompt", sys_prompt, "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
            "--no-session-persistence", "--max-turns", "1",
        ]
        last_error = ""
        for attempt in range(3):
            async with self._sem:
                proc = await asyncio.create_subprocess_exec(
                    *args,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=self._env,
                    cwd=self._cwd,
                )
                try:
                    out, err = await asyncio.wait_for(proc.communicate(prompt.encode()), self.timeout)
                except asyncio.TimeoutError:
                    proc.kill()
                    last_error = "claude -p demorou demais"
                    continue
            if proc.returncode == 0:
                return self._result(out.decode(), stage.model)
            last_error = self._error_text(out.decode(), err.decode())
            if _limit_like(last_error) or attempt == 2:
                break
            await asyncio.sleep(5 * (attempt + 1))  # falha passageira: espera e tenta de novo
        if _limit_like(last_error):
            raise UsageLimitError(f"limite de uso do Claude: {last_error}")
        raise RuntimeError(f"claude -p falhou: {last_error}")

    @staticmethod
    def _error_text(stdout: str, stderr: str) -> str:
        """Tira do JSON de saída a mensagem que importa (o campo result), em vez de cortar o começo."""
        try:
            data = parse_json(stdout)
            msg = str(data.get("result") or data.get("error") or "").strip()
            if msg:
                return msg[:500]
        except ValueError:
            pass
        return (stderr.strip() or stdout.strip())[-500:]

    def _result(self, stdout: str, model: str) -> str:
        data = parse_json(stdout)
        if data.get("is_error"):
            msg = str(data.get("result"))[:500]
            raise (UsageLimitError if _limit_like(msg) else RuntimeError)(f"claude -p: {msg}")
        u = data.get("usage") or {}
        inp = sum(int(u.get(k, 0) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        self.usage.add(model, inp, int(u.get("output_tokens", 0) or 0))
        return str(data.get("result", ""))

    async def complete_json(self, prompt: str, stage: StageConfig, system: str | None = None) -> dict[str, Any]:
        text = await self.complete(prompt, stage, system)
        try:
            return parse_json(text)
        except ValueError:
            retry = prompt + "\n\nSua resposta anterior não era JSON válido. Responda SOMENTE com o objeto JSON."
            return parse_json(await self.complete(retry, stage, system))


class OpenAICompatLLM:
    """Qualquer provedor com API compatível com a da OpenAI (Gemini, Groq, OpenRouter, Ollama local).

    Configure no .env: MESA_BASE_URL, MESA_API_KEY, MESA_MODEL (e opcionalmente MESA_MODEL_SMALL).
    """

    def __init__(self, base_url: str, api_key: str, model: str, small_model: str | None = None, max_concurrency: int = 4):
        import httpx

        self.base_url = base_url.rstrip("/")
        self.model, self.small = model, small_model or model
        self.usage = Usage()
        self._sem = asyncio.Semaphore(max_concurrency)
        self._http = httpx.AsyncClient(timeout=120, headers={"Authorization": f"Bearer {api_key}"})

    def _pick(self, stage: StageConfig) -> str:
        return self.small if "haiku" in stage.model else self.model

    async def complete(self, prompt: str, stage: StageConfig, system: str | None = None) -> str:
        model = self._pick(stage)
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        body: dict[str, Any] = {"model": model, "messages": msgs, "max_tokens": stage.max_tokens}
        if stage.temperature is not None:
            body["temperature"] = stage.temperature
        for attempt in range(4):
            async with self._sem:
                r = await self._http.post(f"{self.base_url}/chat/completions", json=body)
            if r.status_code == 429 and attempt < 3:  # limite do plano grátis: espera e tenta de novo
                await asyncio.sleep(float(r.headers.get("retry-after", 10 * (attempt + 1))))
                continue
            if r.status_code == 429:
                raise UsageLimitError(f"limite do provedor: {r.text[:300]}")
            r.raise_for_status()
            break
        data = r.json()
        u = data.get("usage") or {}
        self.usage.add(model, int(u.get("prompt_tokens", 0) or 0), int(u.get("completion_tokens", 0) or 0))
        return data["choices"][0]["message"]["content"] or ""

    async def complete_json(self, prompt: str, stage: StageConfig, system: str | None = None) -> dict[str, Any]:
        text = await self.complete(prompt, stage, system)
        try:
            return parse_json(text)
        except ValueError:
            retry = prompt + "\n\nSua resposta anterior não era JSON válido. Responda SOMENTE com o objeto JSON."
            return parse_json(await self.complete(retry, stage, system))


PROVIDERS = ("auto", "claude-code", "anthropic", "openai-compat")


def make_llm(provider: str = "auto"):
    """Escolhe o provedor. Em "auto": chave de API se existir, senão Claude Code
    (assinatura), senão um provedor compatível com OpenAI configurado no .env."""
    provider = provider or os.environ.get("MESA_PROVIDER", "auto")
    if provider == "auto":
        provider = os.environ.get("MESA_PROVIDER", "auto")
    if provider == "auto":
        if os.environ.get("ANTHROPIC_API_KEY", "").startswith("sk-"):
            provider = "anthropic"
        elif shutil.which("claude"):
            provider = "claude-code"
        elif os.environ.get("MESA_BASE_URL"):
            provider = "openai-compat"
        else:
            raise RuntimeError(
                "Nenhum provedor configurado. Opções: instale o Claude Code e faça login (usa sua assinatura), "
                "coloque ANTHROPIC_API_KEY no .env, ou configure MESA_BASE_URL, MESA_API_KEY e MESA_MODEL."
            )
    if provider == "anthropic":
        return AnthropicLLM()
    if provider == "claude-code":
        return ClaudeCodeLLM()
    if provider == "openai-compat":
        return OpenAICompatLLM(
            os.environ["MESA_BASE_URL"], os.environ.get("MESA_API_KEY", ""), os.environ["MESA_MODEL"],
            os.environ.get("MESA_MODEL_SMALL"),
        )
    raise ValueError(f"Provedor desconhecido: {provider}. Opções: {', '.join(PROVIDERS)}")
