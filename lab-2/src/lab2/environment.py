from __future__ import annotations

import random
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from .city_map import CityMap
from .model import (
    ACTIONS,
    AgentIntent,
    AgentState,
    BotIntent,
    BotState,
    Frame,
    StateKey,
    StepOutcome,
    moved,
)
from .traffic import plan_bot_moves

Selector = Callable[[StateKey], str]


def _agent_intent(city_map: CityMap, agent: AgentState, action: str) -> AgentIntent:
    normalized = action if action in ACTIONS else "STOP"
    target = moved(agent.position, normalized)
    invalid = normalized != "STOP" and not city_map.is_road(target)
    if invalid:
        target = agent.position
    return AgentIntent(
        agent_id=agent.agent_id,
        origin=agent.position,
        target=target,
        action=normalized,
        invalid=invalid,
        worker_name=threading.current_thread().name,
    )


def _bot_collisions(intents: list[BotIntent]) -> set[int]:
    crashed: set[int] = set()
    target_counts = Counter(intent.target for intent in intents)
    crashed.update(
        intent.state.bot_id for intent in intents if target_counts[intent.target] > 1
    )
    for index, first in enumerate(intents):
        for second in intents[index + 1 :]:
            if first.origin == second.target and first.target == second.origin:
                crashed.update((first.state.bot_id, second.state.bot_id))
    return crashed


class ThreadedCityEnvironment:
    """One dedicated thread per delivery agent plus one traffic thread."""

    def __init__(
        self,
        city_map: CityMap,
        agent_count: int,
        spawn_probability: float = 0.02,
        seed: int = 42,
        max_steps: int = 220,
    ) -> None:
        if not 1 <= agent_count <= 3:
            raise ValueError("agent_count must be between 1 and 3")
        self.city_map = city_map
        self.agent_count = agent_count
        self.spawn_probability = spawn_probability
        self.max_steps = max_steps
        self.random = random.Random(seed)
        self.agent_executors = [
            ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"delivery-agent-{index}")
            for index in range(agent_count)
        ]
        self.bot_executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="traffic-bots"
        )
        self.agents: list[AgentState] = []
        self.bots: list[BotState] = []
        self.next_bot_id = 1
        self.step_number = 0
        self.last_worker_names: dict[str, str] = {}
        self._distance_maps: dict[int, dict[tuple[int, int], int]] = {}
        self.reset()

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.random.seed(seed)
        starts = sorted(self.city_map.starts)[: self.agent_count]
        goals = sorted(self.city_map.goals, reverse=True)[: self.agent_count]
        self.agents = [
            AgentState(index, start, goals[index])
            for index, start in enumerate(starts)
        ]
        self.bots = []
        self.next_bot_id = 1
        self.step_number = 0
        self.last_worker_names = {}
        self._distance_maps = {
            agent.agent_id: self.city_map.shortest_distances(agent.goal)
            for agent in self.agents
        }

    def frame(self) -> Frame:
        return Frame(
            self.step_number,
            {
                agent.agent_id: agent.position
                for agent in self.agents
                if not agent.crashed
            },
            [bot.position for bot in self.bots],
        )

    def state_key(self, agent_id: int) -> StateKey:
        agent = self.agents[agent_id]
        occupied = {
            other.position
            for other in self.agents
            if other.active and other.agent_id != agent_id
        }
        occupied.update(bot.position for bot in self.bots)
        view: list[int] = []
        for action in ACTIONS[:-1]:
            position = agent.position
            for _ in range(2):
                position = moved(position, action)
                if not self.city_map.is_road(position):
                    view.append(1)
                elif position in occupied:
                    view.append(2)
                else:
                    view.append(0)
        direction_index = ACTIONS.index(agent.previous_direction or "STOP")
        return (agent.position[0], agent.position[1], direction_index, *view)

    def select_actions(
        self,
        selectors: dict[int, Callable[[StateKey], str]],
        states: dict[int, StateKey] | None = None,
    ) -> dict[int, str]:
        states = states or {
            agent.agent_id: self.state_key(agent.agent_id)
            for agent in self.agents
            if agent.active
        }
        futures = {
            agent_id: self.agent_executors[agent_id].submit(
                selector, states[agent_id]
            )
            for agent_id, selector in selectors.items()
            if self.agents[agent_id].active
        }
        return {agent_id: future.result() for agent_id, future in futures.items()}

    def step(self, actions: dict[int, str]) -> StepOutcome:
        active_agents = [agent for agent in self.agents if agent.active]
        occupied = {agent.position for agent in active_agents}
        occupied.update(bot.position for bot in self.bots)
        agent_futures = {
            agent.agent_id: self.agent_executors[agent.agent_id].submit(
                _agent_intent,
                self.city_map,
                agent,
                actions.get(agent.agent_id, "STOP"),
            )
            for agent in active_agents
        }
        bot_future = self.bot_executor.submit(
            plan_bot_moves,
            self.city_map,
            self.bots,
            self.spawn_probability,
            occupied,
            self.next_bot_id,
            self.random.randrange(2**32),
        )
        agent_intents = {
            agent_id: future.result() for agent_id, future in agent_futures.items()
        }
        bot_intents, self.next_bot_id, _, bot_worker_name = bot_future.result()
        self.last_worker_names = {
            f"agent-{agent_id}": intent.worker_name
            for agent_id, intent in agent_intents.items()
        }
        self.last_worker_names["bots"] = bot_worker_name

        crashed_agents: set[int] = set()
        agent_targets = Counter(intent.target for intent in agent_intents.values())
        crashed_agents.update(
            agent_id
            for agent_id, intent in agent_intents.items()
            if agent_targets[intent.target] > 1
        )
        agent_items = list(agent_intents.items())
        for index, (first_id, first) in enumerate(agent_items):
            for second_id, second in agent_items[index + 1 :]:
                if first.origin == second.target and first.target == second.origin:
                    crashed_agents.update((first_id, second_id))

        crashed_bots = _bot_collisions(bot_intents)
        for agent_id, agent_intent in agent_intents.items():
            for bot_intent in bot_intents:
                if (
                    agent_intent.target == bot_intent.target
                    or (
                        agent_intent.origin == bot_intent.target
                        and agent_intent.target == bot_intent.origin
                    )
                ):
                    crashed_agents.add(agent_id)
                    crashed_bots.add(bot_intent.state.bot_id)

        rewards: dict[int, float] = {}
        terminated: dict[int, bool] = {}
        reasons: dict[int, str] = {}
        for agent in active_agents:
            intent = agent_intents[agent.agent_id]
            old_distance = self._distance_maps[agent.agent_id].get(agent.position, 500)
            new_distance = self._distance_maps[agent.agent_id].get(intent.target, 500)
            # Dense potential shaping keeps the long route learnable while
            # collision and delivery rewards still dominate the return.
            reward = -1.0 + 5.0 * (old_distance - new_distance)
            if intent.invalid:
                reward -= 5.0
            agent.steps += 1

            if agent.agent_id in crashed_agents:
                agent.active = False
                agent.crashed = True
                reward = -100.0
                reason = "collision"
            else:
                agent.position = intent.target
                if intent.action != "STOP":
                    agent.previous_direction = intent.action
                if agent.position == agent.goal:
                    agent.active = False
                    agent.success = True
                    reward = 100.0
                    reason = "delivered"
                else:
                    reason = "running"
            rewards[agent.agent_id] = reward
            terminated[agent.agent_id] = not agent.active
            reasons[agent.agent_id] = reason

        self.bots = [
            intent.state
            for intent in bot_intents
            if intent.state.bot_id not in crashed_bots
            and intent.state.remaining_steps > 0
        ]
        self.step_number += 1
        if self.step_number >= self.max_steps:
            for agent in self.agents:
                if agent.active:
                    agent.active = False
                    terminated[agent.agent_id] = True
                    reasons[agent.agent_id] = "timeout"
                    rewards[agent.agent_id] = rewards.get(agent.agent_id, 0.0) - 10.0

        return StepOutcome(
            rewards=rewards,
            terminated=terminated,
            done=not any(agent.active for agent in self.agents),
            reasons=reasons,
        )

    def close(self) -> None:
        for executor in self.agent_executors:
            executor.shutdown(wait=True, cancel_futures=True)
        self.bot_executor.shutdown(wait=True, cancel_futures=True)

    def __enter__(self) -> "ThreadedCityEnvironment":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
