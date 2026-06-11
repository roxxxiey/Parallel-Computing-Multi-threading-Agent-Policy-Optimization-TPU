from lab1.environment import agent_collisions, resolve_bot_collisions
from lab1.model import BotIntent, BotState


def intent(bot_id, origin, target):
    return BotIntent(origin, target, BotState(bot_id, target, "RIGHT", 10))


def test_bots_crash_when_they_choose_the_same_target() -> None:
    intents = [
        intent(1, (1, 1), (1, 2)),
        intent(2, (1, 3), (1, 2)),
    ]
    assert resolve_bot_collisions(intents) == {1, 2}


def test_swap_is_a_collision() -> None:
    intents = [
        intent(1, (1, 1), (1, 2)),
        intent(2, (1, 2), (1, 1)),
    ]
    assert resolve_bot_collisions(intents) == {1, 2}


def test_agent_detects_head_on_collision() -> None:
    bots = [intent(7, (1, 2), (1, 1))]
    assert agent_collisions((1, 1), (1, 2), bots) == {7}

