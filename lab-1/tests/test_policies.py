from pathlib import Path

from lab1.city_map import CityMap
from lab1.policies import choose_agent_action

ROOT = Path(__file__).resolve().parents[1]


def test_shortest_path_policy_reduces_distance() -> None:
    city_map = CityMap.from_file(ROOT / "citymap.txt")
    start = city_map.starts[0]
    goal = city_map.goals[0]
    distances = city_map.shortest_distances(goal)
    decision = choose_agent_action(
        city_map,
        start,
        None,
        False,
        "shortest_path",
        goal,
        seed=3,
    )
    target = city_map.neighbors(start)[decision.action]
    assert distances[target] < distances[start]

