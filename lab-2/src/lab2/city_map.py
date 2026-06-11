from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path

from .model import Action, MOVES, Position, moved

ROAD_SYMBOLS = frozenset({"0", "2", "3", "4"})


@dataclass(frozen=True, slots=True)
class CityMap:
    rows: tuple[str, ...]
    starts: tuple[Position, ...]
    bot_spawns: tuple[Position, ...]
    goals: tuple[Position, ...]

    @classmethod
    def from_file(cls, path: str | Path) -> "CityMap":
        rows = tuple(
            line.strip()
            for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        if not rows:
            raise ValueError("Map is empty")
        width = len(rows[0])
        if len(rows) < 30 or width < 30:
            raise ValueError("Map must be at least 30 x 30")
        if any(len(row) != width for row in rows):
            raise ValueError("Map must be rectangular")
        if any(symbol not in {"0", "1", "2", "3", "4"} for row in rows for symbol in row):
            raise ValueError("Map contains an unsupported symbol")

        def positions(symbol: str) -> tuple[Position, ...]:
            return tuple(
                (row_index, column_index)
                for row_index, row in enumerate(rows)
                for column_index, value in enumerate(row)
                if value == symbol
            )

        starts, spawns, goals = positions("2"), positions("3"), positions("4")
        if len(starts) < 3 or len(goals) < 3:
            raise ValueError("Lab 2 map requires three starts and three goals")
        return cls(rows, starts, spawns, goals)

    @property
    def height(self) -> int:
        return len(self.rows)

    @property
    def width(self) -> int:
        return len(self.rows[0])

    def is_road(self, position: Position) -> bool:
        row, column = position
        return (
            0 <= row < self.height
            and 0 <= column < self.width
            and self.rows[row][column] in ROAD_SYMBOLS
        )

    def neighbors(self, position: Position) -> dict[Action, Position]:
        return {
            action: target
            for action in MOVES
            if self.is_road(target := moved(position, action))
        }

    def shortest_distances(self, goal: Position) -> dict[Position, int]:
        distances = {goal: 0}
        queue: deque[Position] = deque([goal])
        while queue:
            current = queue.popleft()
            for target in self.neighbors(current).values():
                if target not in distances:
                    distances[target] = distances[current] + 1
                    queue.append(target)
        return distances

