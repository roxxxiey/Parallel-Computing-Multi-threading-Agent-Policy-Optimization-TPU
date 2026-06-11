from pathlib import Path

from lab1.city_map import CityMap

ROOT = Path(__file__).resolve().parents[1]


def test_map_has_required_size_and_markers() -> None:
    city_map = CityMap.from_file(ROOT / "citymap.txt")
    assert city_map.height >= 30
    assert city_map.width >= 30
    assert len(city_map.starts) == 3
    assert len(city_map.bot_spawns) >= 3
    assert len(city_map.goals) == 1


def test_all_starts_are_connected_to_goal() -> None:
    city_map = CityMap.from_file(ROOT / "citymap.txt")
    distances = city_map.shortest_distances(city_map.goals[0])
    assert all(start in distances for start in city_map.starts)

