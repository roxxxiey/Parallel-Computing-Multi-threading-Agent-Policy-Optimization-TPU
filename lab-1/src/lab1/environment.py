from __future__ import annotations

import multiprocessing as mp
import queue
import random
from collections import Counter

from .city_map import CityMap
from .model import AgentState, BotIntent, BotState, EpisodeResult, Frame, moved
from .workers import agent_worker, bot_worker


def resolve_bot_collisions(intents: list[BotIntent]) -> set[int]:
    crashed: set[int] = set()
    targets = Counter(intent.target for intent in intents)
    crashed.update(
        intent.state.bot_id for intent in intents if targets[intent.target] > 1
    )
    for index, first in enumerate(intents):
        for second in intents[index + 1 :]:
            if first.origin == second.target and first.target == second.origin:
                crashed.update((first.state.bot_id, second.state.bot_id))
    return crashed


def agent_collisions(
    agent_origin: tuple[int, int],
    agent_target: tuple[int, int],
    bot_intents: list[BotIntent],
) -> set[int]:
    return {
        intent.state.bot_id
        for intent in bot_intents
        if intent.target == agent_target
        or (intent.origin == agent_target and intent.target == agent_origin)
    }


class MultiProcessCityEnvironment:
    """Coordinates two dedicated workers and resolves simultaneous moves."""

    def __init__(
        self,
        city_map: CityMap,
        strategy: str = "shortest_path",
        spawn_probability: float = 0.02,
        seed: int = 42,
        max_steps: int = 300,
    ) -> None:
        self.city_map = city_map
        self.strategy = strategy
        self.spawn_probability = spawn_probability
        self.max_steps = max_steps
        self.random = random.Random(seed)
        self._context = mp.get_context("spawn")
        self._agent_commands = self._context.Queue()
        self._agent_results = self._context.Queue()
        self._bot_commands = self._context.Queue()
        self._bot_results = self._context.Queue()
        self._agent_process = self._context.Process(
            target=agent_worker,
            args=(self._agent_commands, self._agent_results, city_map),
            name="delivery-agent-process",
        )
        self._bot_process = self._context.Process(
            target=bot_worker,
            args=(self._bot_commands, self._bot_results, city_map),
            name="traffic-bot-process",
        )
        self._agent_process.start()
        self._bot_process.start()
        self.agent = AgentState(city_map.starts[0])
        self.goal = city_map.goals[0]
        self.bots: list[BotState] = []
        self.next_bot_id = 1
        self.step_number = 0
        self.collision_count = 0
        self.spawned_bots = 0

    @property
    def worker_pids(self) -> tuple[int | None, int | None]:
        return self._agent_process.pid, self._bot_process.pid

    def reset(self, start_index: int | None = None) -> None:
        if start_index is None:
            start_index = self.random.randrange(len(self.city_map.starts))
        self.agent = AgentState(self.city_map.starts[start_index])
        self.goal = self.city_map.goals[0]
        self.bots = []
        self.next_bot_id = 1
        self.step_number = 0
        self.collision_count = 0
        self.spawned_bots = 0

    @staticmethod
    def _receive(result_queue: mp.Queue, label: str):
        try:
            status, payload = result_queue.get(timeout=15)
        except queue.Empty as error:
            raise RuntimeError(f"{label} worker did not respond") from error
        if status == "error":
            raise RuntimeError(f"{label} worker failed:\n{payload}")
        return payload

    def step(self) -> tuple[bool, str]:
        agent_origin = self.agent.position
        occupied = {self.agent.position, *(bot.position for bot in self.bots)}
        self._agent_commands.put(
            {
                "position": self.agent.position,
                "previous_direction": self.agent.previous_direction,
                "turn_around_pending": self.agent.turn_around_pending,
                "strategy": self.strategy,
                "goal": self.goal,
                "seed": self.random.randrange(2**32),
            }
        )
        self._bot_commands.put(
            {
                "bots": self.bots,
                "spawn_probability": self.spawn_probability,
                "occupied": occupied,
                "next_bot_id": self.next_bot_id,
                "seed": self.random.randrange(2**32),
            }
        )
        decision = self._receive(self._agent_results, "agent")
        bot_intents, self.next_bot_id, spawned = self._receive(
            self._bot_results, "bot"
        )
        self.spawned_bots += spawned
        agent_target = moved(agent_origin, decision.action)

        crashed_bots = resolve_bot_collisions(bot_intents)
        collided_with_agent = agent_collisions(agent_origin, agent_target, bot_intents)
        crashed_bots.update(collided_with_agent)
        self.collision_count += bool(collided_with_agent)
        self.collision_count += len(resolve_bot_collisions(bot_intents))

        self.bots = [
            intent.state
            for intent in bot_intents
            if intent.state.bot_id not in crashed_bots
            and intent.state.remaining_steps > 0
        ]
        self.step_number += 1

        if collided_with_agent:
            return True, "collision"

        self.agent.position = agent_target
        self.agent.turn_around_pending = decision.turn_around_pending
        if decision.action != "STOP":
            self.agent.previous_direction = decision.action
        if self.agent.position == self.goal:
            return True, "delivered"
        if self.step_number >= self.max_steps:
            return True, "timeout"
        return False, "running"

    def run_episode(self, record: bool = False, start_index: int | None = None) -> EpisodeResult:
        self.reset(start_index)
        frames = (
            [Frame(0, self.agent.position, [bot.position for bot in self.bots])]
            if record
            else []
        )
        reason = "timeout"
        while True:
            done, reason = self.step()
            if record:
                frames.append(
                    Frame(
                        self.step_number,
                        self.agent.position,
                        [bot.position for bot in self.bots],
                    )
                )
            if done:
                break
        return EpisodeResult(
            success=reason == "delivered",
            reason=reason,
            steps=self.step_number,
            collisions=self.collision_count,
            spawned_bots=self.spawned_bots,
            frames=frames,
        )

    def close(self) -> None:
        for commands in (self._agent_commands, self._bot_commands):
            commands.put(None)
        for process in (self._agent_process, self._bot_process):
            process.join(timeout=5)
            if process.is_alive():
                process.terminate()
                process.join(timeout=2)
        for channel in (
            self._agent_commands,
            self._agent_results,
            self._bot_commands,
            self._bot_results,
        ):
            channel.close()

    def __enter__(self) -> "MultiProcessCityEnvironment":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

