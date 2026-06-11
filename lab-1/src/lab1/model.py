from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Position = tuple[int, int]
Action = Literal["UP", "RIGHT", "DOWN", "LEFT", "STOP"]

DIRECTIONS: dict[Action, Position] = {
    "UP": (-1, 0),
    "RIGHT": (0, 1),
    "DOWN": (1, 0),
    "LEFT": (0, -1),
    "STOP": (0, 0),
}
MOVES: tuple[Action, ...] = ("UP", "RIGHT", "DOWN", "LEFT")
OPPOSITE: dict[Action, Action] = {
    "UP": "DOWN",
    "RIGHT": "LEFT",
    "DOWN": "UP",
    "LEFT": "RIGHT",
    "STOP": "STOP",
}
LEFT_OF: dict[Action, Action] = {
    "UP": "LEFT",
    "RIGHT": "UP",
    "DOWN": "RIGHT",
    "LEFT": "DOWN",
    "STOP": "STOP",
}
RIGHT_OF: dict[Action, Action] = {
    "UP": "RIGHT",
    "RIGHT": "DOWN",
    "DOWN": "LEFT",
    "LEFT": "UP",
    "STOP": "STOP",
}


def moved(position: Position, action: Action) -> Position:
    dr, dc = DIRECTIONS[action]
    return position[0] + dr, position[1] + dc


@dataclass(slots=True)
class AgentState:
    position: Position
    previous_direction: Action | None = None
    turn_around_pending: bool = False


@dataclass(slots=True)
class BotState:
    bot_id: int
    position: Position
    direction: Action | None
    remaining_steps: int
    turn_around_pending: bool = False


@dataclass(slots=True)
class AgentDecision:
    action: Action
    turn_around_pending: bool


@dataclass(slots=True)
class BotIntent:
    origin: Position
    target: Position
    state: BotState


@dataclass(slots=True)
class Frame:
    step: int
    agent: Position
    bots: list[Position]


@dataclass(slots=True)
class EpisodeResult:
    success: bool
    reason: str
    steps: int
    collisions: int
    spawned_bots: int
    frames: list[Frame] = field(default_factory=list)

