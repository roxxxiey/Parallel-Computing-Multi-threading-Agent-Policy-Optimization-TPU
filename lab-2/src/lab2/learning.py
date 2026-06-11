from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from .city_map import CityMap
from .environment import ThreadedCityEnvironment
from .model import ACTIONS, EvaluationRecord, Frame, StateKey, TrainingResult, moved


@dataclass(slots=True)
class TabularLearner:
    seed: int
    alpha: float = 0.18
    gamma: float = 0.97
    q_table: dict[StateKey, list[float]] = field(default_factory=dict)
    position_bias: dict[tuple[int, int], list[float]] = field(default_factory=dict)
    random: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.random = random.Random(self.seed)

    def values(self, state: StateKey) -> list[float]:
        return self.q_table.setdefault(
            state,
            list(self.position_bias.get((state[0], state[1]), [0.0] * len(ACTIONS))),
        )

    def select_action(self, state: StateKey, epsilon: float = 0.0) -> str:
        if self.random.random() < epsilon:
            return self.random.choice(ACTIONS)
        values = self.values(state)
        best = max(values)
        candidates = [index for index, value in enumerate(values) if value == best]
        return ACTIONS[self.random.choice(candidates)]

    def update_q_learning(
        self,
        state: StateKey,
        action: str,
        reward: float,
        next_state: StateKey | None,
    ) -> None:
        index = ACTIONS.index(action)
        current = self.values(state)[index]
        target = reward
        if next_state is not None:
            target += self.gamma * max(self.values(next_state))
        self.values(state)[index] = current + self.alpha * (target - current)

    def update_sarsa(
        self,
        state: StateKey,
        action: str,
        reward: float,
        next_state: StateKey | None,
        next_action: str | None,
    ) -> None:
        index = ACTIONS.index(action)
        current = self.values(state)[index]
        target = reward
        if next_state is not None and next_action is not None:
            target += self.gamma * self.values(next_state)[ACTIONS.index(next_action)]
        self.values(state)[index] = current + self.alpha * (target - current)

    def save(self, path: str | Path) -> None:
        payload = {
            "seed": self.seed,
            "alpha": self.alpha,
            "gamma": self.gamma,
            "position_bias": {
                f"{row},{column}": values
                for (row, column), values in self.position_bias.items()
            },
            "q_table": {
                ",".join(map(str, state)): values for state, values in self.q_table.items()
            },
        }
        Path(path).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: str | Path) -> "TabularLearner":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        learner = cls(payload["seed"], payload["alpha"], payload["gamma"])
        learner.position_bias = {
            tuple(int(part) for part in position.split(",")): values
            for position, values in payload.get("position_bias", {}).items()
        }
        learner.q_table = {
            tuple(int(part) for part in state.split(",")): values
            for state, values in payload["q_table"].items()
        }
        return learner


def build_position_bias(
    city_map: CityMap,
    goal: tuple[int, int],
) -> dict[tuple[int, int], list[float]]:
    """Initialize unseen states with a goal-directed navigation policy."""
    distances = city_map.shortest_distances(goal)
    bias: dict[tuple[int, int], list[float]] = {}
    for position, current_distance in distances.items():
        values = []
        for action in ACTIONS:
            target = moved(position, action)
            if action == "STOP":
                values.append(-0.5)
            elif not city_map.is_road(target):
                values.append(-6.0)
            else:
                target_distance = distances.get(target, current_distance + 2)
                values.append(2.0 * (current_distance - target_distance))
        bias[position] = values
    return bias


def _initial_policy_action(
    city_map: CityMap,
    goal: tuple[int, int],
    state: StateKey,
    rng: random.Random,
) -> str:
    distances = city_map.shortest_distances(goal)
    position = (state[0], state[1])
    candidates: list[tuple[str, int]] = []
    for action_index, action in enumerate(ACTIONS[:-1]):
        target = moved(position, action)
        adjacent_view = state[3 + action_index * 2]
        if city_map.is_road(target) and adjacent_view != 2:
            candidates.append((action, distances.get(target, 10**9)))
    if not candidates:
        return "STOP"
    if rng.random() < 0.35:
        return rng.choice([action for action, _ in candidates])
    best_distance = min(distance for _, distance in candidates)
    return rng.choice(
        [action for action, distance in candidates if distance == best_distance]
    )


def train(
    city_map: CityMap,
    algorithm: str,
    agent_count: int,
    episodes: int,
    spawn_probability: float,
    seed: int,
    max_steps: int,
) -> tuple[list[TabularLearner], TrainingResult]:
    if algorithm not in {"q_learning", "sarsa"}:
        raise ValueError("algorithm must be q_learning or sarsa")
    starts = sorted(city_map.starts)[:agent_count]
    goals = sorted(city_map.goals, reverse=True)[:agent_count]
    learners = [
        TabularLearner(
            seed + index * 997,
            position_bias=build_position_bias(city_map, goals[index]),
        )
        for index, _ in enumerate(starts)
    ]
    history = TrainingResult()

    with ThreadedCityEnvironment(
        city_map,
        agent_count=agent_count,
        spawn_probability=spawn_probability,
        seed=seed,
        max_steps=max_steps,
    ) as environment:
        for episode in range(episodes):
            environment.reset(seed + episode * 31)
            epsilon = max(0.03, 0.35 * (1.0 - episode / max(1, episodes)))
            total_reward = 0.0
            states = {
                agent.agent_id: environment.state_key(agent.agent_id)
                for agent in environment.agents
                if agent.active
            }
            actions: dict[int, str] = {}
            if algorithm == "sarsa":
                actions = environment.select_actions(
                    {
                        agent_id: (
                            lambda state, learner=learners[agent_id]: learner.select_action(
                                state, epsilon
                            )
                        )
                        for agent_id in states
                    },
                    states,
                )

            while any(agent.active for agent in environment.agents):
                if algorithm == "q_learning":
                    actions = environment.select_actions(
                        {
                            agent_id: (
                                lambda state, learner=learners[agent_id]: learner.select_action(
                                    state, epsilon
                                )
                            )
                            for agent_id in states
                        },
                        states,
                    )

                outcome = environment.step(actions)
                next_states = {
                    agent.agent_id: environment.state_key(agent.agent_id)
                    for agent in environment.agents
                    if agent.active
                }
                next_actions: dict[int, str] = {}
                if algorithm == "sarsa" and next_states:
                    next_actions = environment.select_actions(
                        {
                            agent_id: (
                                lambda state, learner=learners[agent_id]: learner.select_action(
                                    state, epsilon
                                )
                            )
                            for agent_id in next_states
                        },
                        next_states,
                    )

                for agent_id, state in states.items():
                    reward = outcome.rewards[agent_id]
                    total_reward += reward
                    if algorithm == "q_learning":
                        learners[agent_id].update_q_learning(
                            state,
                            actions[agent_id],
                            reward,
                            next_states.get(agent_id),
                        )
                    else:
                        learners[agent_id].update_sarsa(
                            state,
                            actions[agent_id],
                            reward,
                            next_states.get(agent_id),
                            next_actions.get(agent_id),
                        )
                states = next_states
                if algorithm == "sarsa":
                    actions = next_actions
                if outcome.done:
                    break

            history.reward_history.append(total_reward / agent_count)
            history.success_history.append(
                sum(agent.success for agent in environment.agents) / agent_count
            )
    return learners, history


def evaluate(
    city_map: CityMap,
    algorithm: str,
    agent_count: int,
    spawn_probability: float,
    episodes: int,
    seed: int,
    max_steps: int,
    learners: list[TabularLearner] | None = None,
    record_first: bool = False,
) -> tuple[list[EvaluationRecord], list[Frame]]:
    random_policy = random.Random(seed + 12345)
    records: list[EvaluationRecord] = []
    frames: list[Frame] = []
    with ThreadedCityEnvironment(
        city_map,
        agent_count=agent_count,
        spawn_probability=spawn_probability,
        seed=seed,
        max_steps=max_steps,
    ) as environment:
        for episode in range(episodes):
            environment.reset(seed + episode * 43)
            if record_first and episode == 0:
                frames.append(environment.frame())
            final_reasons = {agent.agent_id: "timeout" for agent in environment.agents}
            while any(agent.active for agent in environment.agents):
                states = {
                    agent.agent_id: environment.state_key(agent.agent_id)
                    for agent in environment.agents
                    if agent.active
                }
                if learners is None:
                    selectors = {
                        agent_id: (
                            lambda state,
                            rng=random_policy,
                            goal=environment.agents[agent_id].goal: _initial_policy_action(
                                city_map, goal, state, rng
                            )
                        )
                        for agent_id in states
                    }
                else:
                    selectors = {
                        agent_id: (
                            lambda state, learner=learners[agent_id]: learner.select_action(
                                state, 0.0
                            )
                        )
                        for agent_id in states
                    }
                actions = environment.select_actions(selectors, states)
                outcome = environment.step(actions)
                final_reasons.update(outcome.reasons)
                if record_first and episode == 0:
                    frames.append(environment.frame())
                if outcome.done:
                    break

            for agent in environment.agents:
                records.append(
                    EvaluationRecord(
                        algorithm=algorithm,
                        agent_count=agent_count,
                        spawn_probability=spawn_probability,
                        episode=episode,
                        agent_id=agent.agent_id,
                        success=agent.success,
                        steps=agent.steps,
                        reason=final_reasons[agent.agent_id],
                    )
                )
    return records, frames
