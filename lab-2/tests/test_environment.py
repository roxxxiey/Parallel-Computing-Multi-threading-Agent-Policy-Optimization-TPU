from pathlib import Path

from lab2.city_map import CityMap
from lab2.environment import ThreadedCityEnvironment

ROOT = Path(__file__).resolve().parents[1]


def test_state_contains_coordinates_direction_and_two_cell_view() -> None:
    city_map = CityMap.from_file(ROOT / "citymap.txt")
    with ThreadedCityEnvironment(city_map, agent_count=1, spawn_probability=0.0) as env:
        state = env.state_key(0)
    assert len(state) == 11
    assert state[:2] == city_map.starts[0]


def test_agents_and_bots_use_dedicated_threads() -> None:
    city_map = CityMap.from_file(ROOT / "citymap.txt")
    with ThreadedCityEnvironment(city_map, agent_count=2, spawn_probability=0.0) as env:
        env.step({0: "UP", 1: "UP"})
        names = env.last_worker_names
    assert names["agent-0"].startswith("delivery-agent-0")
    assert names["agent-1"].startswith("delivery-agent-1")
    assert names["bots"].startswith("traffic-bots")
    assert len(set(names.values())) == 3

