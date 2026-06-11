from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Position = tuple[int, int]
Action = Literal["UP", "RIGHT", "DOWN", "LEFT", "STOP"]
StateKey = tuple[int, ...]

ACTIONS: tuple[Action, ...] = ("UP", "RIGHT", "DOWN", "LEFT", "STOP")
MOVES: tuple[Action, ...] = ACTIONS[:-1]
DIRECTIONS: dict[Action, Position] = {
    "UP": (-1, 0),
    "RIGHT": (0, 1),
    "DOWN": (1, 0),
    "LEFT": (0, -1),
    "STOP": (0, 0),
}
OPPOSITE: dict[Action, Action] = {
    "UP": "DOWN",
    "RIGHT": "LEFT",
    "DOWN": "UP",
    "LEFT": "RIGHT",
    "STOP": "STOP",
}


def moved(position: Position, action: Action) -> Position:
    dr, dc = DIRECTIONS[action]
    return position[0] + dr, position[1] + dc


@dataclass(slots=True)
class AgentState:
    agent_id: int
    position: Position
    goal: Position
    previous_direction: Action | None = None
    active: bool = True
    success: bool = False
    crashed: bool = False
    steps: int = 0


@dataclass(slots=True)
class BotState:
    bot_id: int
    position: Position
    direction: Action | None
    remaining_steps: int
    turn_around_pending: bool = False


@dataclass(slots=True)
class AgentIntent:
    agent_id: int
    origin: Position
    target: Position
    action: Action
    invalid: bool
    worker_name: str


@dataclass(slots=True)
class BotIntent:
    origin: Position
    target: Position
    state: BotState


@dataclass(slots=True)
class Frame:
    step: int
    agents: dict[int, Position]
    bots: list[Position]


@dataclass(slots=True)
class StepOutcome:
    rewards: dict[int, float]
    terminated: dict[int, bool]
    done: bool
    reasons: dict[int, str]


@dataclass(slots=True)
class EvaluationRecord:
    algorithm: str
    agent_count: int
    spawn_probability: float
    episode: int
    agent_id: int
    success: bool
    steps: int
    reason: str


@dataclass(slots=True)
class TrainingResult:
    reward_history: list[float] = field(default_factory=list)
    success_history: list[float] = field(default_factory=list)

