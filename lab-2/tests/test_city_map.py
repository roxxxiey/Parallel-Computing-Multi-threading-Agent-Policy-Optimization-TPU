from pathlib import Path

from lab2.city_map import CityMap

ROOT = Path(__file__).resolve().parents[1]


def test_map_supports_three_delivery_routes() -> None:
    city_map = CityMap.from_file(ROOT / "citymap.txt")
    starts = sorted(city_map.starts)
    goals = sorted(city_map.goals, reverse=True)
    assert city_map.height >= 30 and city_map.width >= 30
    assert len(starts) == len(goals) == 3
    for start, goal in zip(starts, goals):
        assert start in city_map.shortest_distances(goal)

