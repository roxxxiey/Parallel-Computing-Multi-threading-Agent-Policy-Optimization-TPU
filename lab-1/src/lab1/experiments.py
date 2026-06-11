from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt

from .city_map import CityMap
from .environment import MultiProcessCityEnvironment
from .policies import STRATEGIES
from .visualization import (
    save_episode_gif,
    save_map_png,
    save_trajectory_contact_sheet,
)


@dataclass(slots=True)
class Metric:
    strategy: str
    spawn_probability: float
    episodes: int
    successes: int
    success_rate: float
    mean_steps_success: float
    mean_steps_all: float
    mean_spawned_bots: float


def _write_metrics(metrics: list[Metric], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(asdict(metrics[0])))
        writer.writeheader()
        writer.writerows(asdict(metric) for metric in metrics)


def _plot_metrics(metrics: list[Metric], output_dir: Path) -> None:
    for field, title, file_name, ylabel in (
        ("success_rate", "Вероятность успешной доставки", "success_rate.png", "Доля успехов"),
        (
            "mean_steps_success",
            "Среднее число шагов успешной доставки",
            "mean_steps.png",
            "Шаги",
        ),
    ):
        figure, axis = plt.subplots(figsize=(8, 5))
        for strategy in STRATEGIES:
            rows = sorted(
                (metric for metric in metrics if metric.strategy == strategy),
                key=lambda metric: metric.spawn_probability,
            )
            axis.plot(
                [metric.spawn_probability for metric in rows],
                [getattr(metric, field) for metric in rows],
                marker="o",
                linewidth=2,
                label=strategy,
            )
        axis.set_title(title)
        axis.set_xlabel("Вероятность появления бота на точке генерации")
        axis.set_ylabel(ylabel)
        axis.grid(alpha=0.25)
        axis.legend()
        figure.tight_layout()
        figure.savefig(output_dir / file_name, dpi=180)
        plt.close(figure)


def run_experiment(
    map_path: str | Path,
    output_dir: str | Path,
    episodes: int = 40,
    spawn_probabilities: tuple[float, ...] = (0.005, 0.02, 0.05),
    seed: int = 2026,
    max_steps: int = 300,
) -> list[Metric]:
    city_map = CityMap.from_file(map_path)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    save_map_png(city_map, output / "city_map.png")

    metrics: list[Metric] = []
    best_demo: tuple[float, str] | None = None
    for strategy_index, strategy in enumerate(STRATEGIES):
        for probability_index, probability in enumerate(spawn_probabilities):
            experiment_seed = seed + strategy_index * 10_000 + probability_index * 1_000
            results = []
            with MultiProcessCityEnvironment(
                city_map,
                strategy=strategy,
                spawn_probability=probability,
                seed=experiment_seed,
                max_steps=max_steps,
            ) as environment:
                for episode in range(episodes):
                    results.append(
                        environment.run_episode(
                            start_index=episode % len(city_map.starts)
                        )
                    )

            successful_steps = [result.steps for result in results if result.success]
            metric = Metric(
                strategy=strategy,
                spawn_probability=probability,
                episodes=episodes,
                successes=len(successful_steps),
                success_rate=len(successful_steps) / episodes,
                mean_steps_success=mean(successful_steps) if successful_steps else 0.0,
                mean_steps_all=mean(result.steps for result in results),
                mean_spawned_bots=mean(result.spawned_bots for result in results),
            )
            metrics.append(metric)
            if probability == 0.02 and (
                best_demo is None or metric.success_rate > best_demo[0]
            ):
                best_demo = (metric.success_rate, strategy)

    _write_metrics(metrics, output / "metrics.csv")
    _plot_metrics(metrics, output)

    demo_strategy = best_demo[1] if best_demo else "shortest_path"
    with MultiProcessCityEnvironment(
        city_map,
        strategy=demo_strategy,
        spawn_probability=0.02,
        seed=seed + 999_999,
        max_steps=max_steps,
    ) as environment:
        demo = environment.run_episode(record=True, start_index=0)
    save_episode_gif(city_map, demo.frames, output / "episode.gif")
    save_trajectory_contact_sheet(city_map, demo.frames, output / "trajectory.png")
    return metrics

