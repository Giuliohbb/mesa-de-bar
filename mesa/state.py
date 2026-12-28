"""Estado da mesa: falas, memória e agenda de cada agente."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

USER_ID = "voce"
WAITER_ID = "garcom"


@dataclass
class Message:
    speaker: str  # id da persona, "voce" ou "garcom"
    text: str
    kind: str = "fala"  # fala | aparte | provocacao
    meta: dict = field(default_factory=dict)  # leitura, reacao, jogada etc., pra depuração


@dataclass
class AgentState:
    urge: int = 0
    thought: str = ""
    target: str = "mesa"
    agenda: str = ""
    points: list[str] = field(default_factory=list)  # pontos já defendidos
    angles_used: list[str] = field(default_factory=list)
    moves: list[str] = field(default_factory=list)  # jogadas recentes

    def remember(self, point: str, angle: str | None, move: str | None, keep: int = 8) -> None:
        if point:
            self.points = (self.points + [point])[-keep:]
        if angle:
            self.angles_used = (self.angles_used + [angle])[-keep:]
        if move:
            self.moves = (self.moves + [move])[-6:]


@dataclass
class TableState:
    table: str
    topic: str
    user_profile: str = ""
    user_name: str = "Rafa"
    log: list[Message] = field(default_factory=list)
    agents: dict[str, AgentState] = field(default_factory=dict)
    summary: str = ""
    thread: str = ""
    turns: int = 0
    side: list[str] = field(default_factory=list)  # quem está no canto com o usuário (vazio = mesa toda)
    bridge: str = ""  # assunto vizinho pra onde a conversa pode escorregar
    bridge_uses: int = 0

    @classmethod
    def from_env(cls, table: str, topic: str) -> "TableState":
        """Nome e perfil do usuário vêm do .env (MESA_USER_NAME, MESA_USER_PROFILE), que não vai pro git."""
        import os

        return cls(
            table=table,
            topic=topic,
            user_name=os.environ.get("MESA_USER_NAME", "").strip() or "Rafa",
            user_profile=os.environ.get("MESA_USER_PROFILE", "").strip(),
        )

    def agent(self, pid: str) -> AgentState:
        return self.agents.setdefault(pid, AgentState())

    def user_text(self) -> str:
        return " ".join(m.text for m in self.log if m.speaker == USER_ID)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "TableState":
        data = json.loads(path.read_text(encoding="utf-8"))
        data["log"] = [Message(**m) for m in data["log"]]
        data["agents"] = {k: AgentState(**v) for k, v in data["agents"].items()}
        return cls(**data)
