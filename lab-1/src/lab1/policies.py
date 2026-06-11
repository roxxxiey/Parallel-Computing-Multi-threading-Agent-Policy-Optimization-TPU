from __future__ import annotations

import random
from collections.abc import Mapping

from .city_map import CityMap
from .model import (
    Action,
    AgentDecision,
    LEFT_OF,
    MOVES,
    OPPOSITE,
    RIGHT_OF,
    Position,
)

STRATEGIES = ("balanced", "right_priority", "shortest_path")


def _weighted_choice(rng: random.Random, weighted: list[tuple[Action, float]]) -> Action:
    total = sum(weight for _, weight in weighted)
    point = rng.random() * total
    for action, weight in weighted:
        point -= weight
        if point <= 0:
            return action
    return weighted[-1][0]


def _relative_weights(previous: Action | None, strategy: str) -> Mapping[Action, float]:
    if previous is None:
        return {action: 1.0 for action in MOVES}
    if strategy == "right_priority":
        return {
            RIGHT_OF[previous]: 0.40,
            previous: 0.30,
            LEFT_OF[previous]: 0.25,
            OPPOSITE[previous]: 0.05,
        }
    return {
        previous: 0.50,
        LEFT_OF[previous]: 0.25,
        RIGHT_OF[previous]: 0.20,
        OPPOSITE[previous]: 0.05,
    }


def choose_agent_action(
    city_map: CityMap,
    position: Position,
    previous_direction: Action | None,
    turn_around_pending: bool,
    strategy: str,
    goal: Position,
    seed: int,
) -> AgentDecision:
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {strategy}")

    rng = random.Random(seed)
    available = city_map.neighbors(position)
    if not available:
        return AgentDecision("STOP", False)

    if turn_around_pending and previous_direction is not None:
        reverse = OPPOSITE[previous_direction]
        if reverse in available:
            return AgentDecision(reverse, False)

    if strategy == "shortest_path":
        if rng.random() < 0.02:
            return AgentDecision("STOP", False)
        distances = city_map.shortest_distances(goal)
        best_distance = min(distances.get(target, 10**9) for target in available.values())
        best = [
            action
            for action, target in available.items()
            if distances.get(target, 10**9) == best_distance
        ]
        return AgentDecision(rng.choice(best), False)

    is_junction = len(available) >= 3
    if is_junction and rng.random() < 0.05:
        return AgentDecision("STOP", True)

    reverse = OPPOSITE.get(previous_direction, "STOP")
    candidates = list(available)
    if previous_direction is not None and len(candidates) > 1 and reverse in candidates:
        candidates.remove(reverse)
    weights = _relative_weights(previous_direction, strategy)
    return AgentDecision(
        _weighted_choice(rng, [(action, weights.get(action, 0.05)) for action in candidates]),
        False,
    )

