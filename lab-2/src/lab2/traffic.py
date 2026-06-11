from __future__ import annotations

import random
import threading

from .city_map import CityMap
from .model import Action, BotIntent, BotState, OPPOSITE, Position, moved


def plan_bot_moves(
    city_map: CityMap,
    bots: list[BotState],
    spawn_probability: float,
    occupied: set[Position],
    next_bot_id: int,
    seed: int,
) -> tuple[list[BotIntent], int, int, str]:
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
                choices = [candidate for candidate in available if candidate != reverse]
                if not choices:
                    action = reverse if reverse in available else rng.choice(list(available))
                elif len(choices) == 1:
                    action = choices[0]
                elif rng.random() < 0.10:
                    action = "STOP"
                    pending = True
                else:
                    action = rng.choice(choices)
        target = moved(bot.position, action)
        intents.append(
            BotIntent(
                origin=bot.position,
                target=target,
                state=BotState(
                    bot_id=bot.bot_id,
                    position=target,
                    direction=bot.direction if action == "STOP" else action,
                    remaining_steps=bot.remaining_steps - 1,
                    turn_around_pending=pending,
                ),
            )
        )
    return intents, next_bot_id, spawned, threading.current_thread().name

