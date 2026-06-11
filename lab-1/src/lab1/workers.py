from __future__ import annotations

import random
import traceback
from multiprocessing.queues import Queue

from .city_map import CityMap
from .model import Action, BotIntent, BotState, OPPOSITE, Position, moved
from .policies import choose_agent_action


def plan_bot_moves(
    city_map: CityMap,
    bots: list[BotState],
    spawn_probability: float,
    occupied: set[Position],
    next_bot_id: int,
    seed: int,
) -> tuple[list[BotIntent], int, int]:
    rng = random.Random(seed)
    working = [bot for bot in bots if bot.remaining_steps > 0]
    spawned = 0

    for spawn in city_map.bot_spawns:
        if spawn in occupied or any(bot.position == spawn for bot in working):
            continue
        if rng.random() < spawn_probability:
            working.append(
                BotState(
                    bot_id=next_bot_id,
                    position=spawn,
                    direction=None,
                    remaining_steps=rng.randint(15, 150),
                )
            )
            next_bot_id += 1
            spawned += 1

    intents: list[BotIntent] = []
    for bot in working:
        available = city_map.neighbors(bot.position)
        action: Action = "STOP"
        pending = bot.turn_around_pending

        if available:
            reverse = OPPOSITE.get(bot.direction, "STOP")
            if pending and reverse in available:
                action = reverse
                pending = False
            elif len(available) == 1:
                action = next(iter(available))
                pending = False
            else:
                forward_choices = [candidate for candidate in available if candidate != reverse]
                if not forward_choices:
                    action = reverse if reverse in available else rng.choice(list(available))
                elif len(forward_choices) == 1:
                    action = forward_choices[0]
                elif rng.random() < 0.10:
                    action = "STOP"
                    pending = True
                else:
                    action = rng.choice(forward_choices)

        target = moved(bot.position, action)
        next_state = BotState(
            bot_id=bot.bot_id,
            position=target,
            direction=bot.direction if action == "STOP" else action,
            remaining_steps=bot.remaining_steps - 1,
            turn_around_pending=pending,
        )
        intents.append(BotIntent(bot.position, target, next_state))
    return intents, next_bot_id, spawned


def agent_worker(command_queue: Queue, result_queue: Queue, city_map: CityMap) -> None:
    while True:
        command = command_queue.get()
        if command is None:
            return
        try:
            result_queue.put(
                (
                    "ok",
                    choose_agent_action(
                        city_map=city_map,
                        position=command["position"],
                        previous_direction=command["previous_direction"],
                        turn_around_pending=command["turn_around_pending"],
                        strategy=command["strategy"],
                        goal=command["goal"],
                        seed=command["seed"],
                    ),
                )
            )
        except Exception:
            result_queue.put(("error", traceback.format_exc()))


def bot_worker(command_queue: Queue, result_queue: Queue, city_map: CityMap) -> None:
    while True:
        command = command_queue.get()
        if command is None:
            return
        try:
            result_queue.put(
                (
                    "ok",
                    plan_bot_moves(
                        city_map=city_map,
                        bots=command["bots"],
                        spawn_probability=command["spawn_probability"],
                        occupied=command["occupied"],
                        next_bot_id=command["next_bot_id"],
                        seed=command["seed"],
                    ),
                )
            )
        except Exception:
            result_queue.put(("error", traceback.format_exc()))

