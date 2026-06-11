from lab2.learning import TabularLearner


def test_q_learning_moves_value_towards_target() -> None:
    learner = TabularLearner(seed=1, alpha=0.5, gamma=0.9)
    state = (1, 2, 4, 0, 0, 0, 0, 0, 0, 0, 0)
    next_state = (1, 3, 1, 0, 0, 0, 0, 0, 0, 0, 0)
    learner.values(next_state)[1] = 10.0
    learner.update_q_learning(state, "RIGHT", 2.0, next_state)
    assert learner.values(state)[1] == 5.5


def test_sarsa_uses_selected_next_action() -> None:
    learner = TabularLearner(seed=1, alpha=1.0, gamma=0.5)
    state = (1, 2, 4, 0, 0, 0, 0, 0, 0, 0, 0)
    next_state = (1, 3, 1, 0, 0, 0, 0, 0, 0, 0, 0)
    learner.values(next_state)[0] = 8.0
    learner.update_sarsa(state, "RIGHT", 1.0, next_state, "UP")
    assert learner.values(state)[1] == 5.0

