"""Configuração de modelos e parâmetros por etapa do pipeline.

Cada etapa (escutar, falar, garçom, juiz) tem modelo, temperatura e limite de
tokens próprios. O modo barato troca tudo pelo modelo menor, útil pra iterar
nos prompts sem gastar muito.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class StageConfig:
    model: str
    max_tokens: int = 600
    temperature: float | None = None  # None usa o padrão da API


@dataclass(frozen=True)
class Config:
    listen: StageConfig = field(default_factory=lambda: StageConfig("claude-haiku-5-5", 300, 0.9))
    speak: StageConfig = field(default_factory=lambda: StageConfig("claude-sonnet-5-5", 900, 1.0))
    waiter: StageConfig = field(default_factory=lambda: StageConfig("claude-haiku-5-5", 500, 0.7))
    judge: StageConfig = field(default_factory=lambda: StageConfig("claude-opus-5-5", 1500, 0.0))

    # Orquestração
    transcript_window: int = 14  # quantas falas recentes entram no prompt
    waiter_every: int = 4  # o garçom roda a cada N turnos
    waiter_if_mean_urge_below: float = 3.0
    aside_min_urge: int = 9
    silence_bonus_after: int = 6
    core_size: int = 3  # quantos ficam no centro da conversa (0 = todos iguais)
    periphery_penalty: float = 3.0  # quem está fora do núcleo só entra com vontade alta ou se for chamado
    style_hints: bool = True
    waiter_speaks: bool = False  # False: o garçom só resume e sugere uma ponte; quem muda de assunto é a própria mesa
    bridge_uses: int = 2  # por quantas falas a ponte sugerida fica disponível  # sorteia um registro de fala por turno pra quebrar o texto polido  # falas de outros desde a última vez que o agente falou
    aside_probability: float = 0.5
    repetition_threshold: float = 0.34  # Jaccard acima disso força refazer a fala
    rag_k: int = 3  # trechos do corpus por fala (0 desliga)

    def cheap(self) -> "Config":
        small = "claude-haiku-5-5"
        return replace(
            self,
            listen=replace(self.listen, model=small),
            speak=replace(self.speak, model=small),
            waiter=replace(self.waiter, model=small),
            judge=replace(self.judge, model=small),
        )


DEFAULT = Config()
