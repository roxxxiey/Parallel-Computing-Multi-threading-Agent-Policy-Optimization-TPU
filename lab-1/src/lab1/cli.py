from __future__ import annotations

import argparse
from pathlib import Path

from .city_map import CityMap
from .environment import MultiProcessCityEnvironment
from .experiments import run_experiment
from .policies import STRATEGIES
from .visualization import save_episode_gif

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lab 1 multiprocessing city simulation")
    parser.add_argument("--map", type=Path, default=PROJECT_ROOT / "citymap.txt")
    subparsers = parser.add_subparsers(dest="command", required=True)

    simulate = subparsers.add_parser("simulate", help="Run one episode")
    simulate.add_argument("--strategy", choices=STRATEGIES, default="shortest_path")
    simulate.add_argument("--spawn-probability", type=float, default=0.02)
    simulate.add_argument("--seed", type=int, default=42)
    simulate.add_argument("--max-steps", type=int, default=300)
    simulate.add_argument("--start-index", type=int, default=0)
    simulate.add_argument("--gif", type=Path)

    experiment = subparsers.add_parser("experiment", help="Run the full comparison")
    experiment.add_argument("--episodes", type=int, default=40)
    experiment.add_argument("--seed", type=int, default=2026)
    experiment.add_argument("--max-steps", type=int, default=300)
    experiment.add_argument("--output", type=Path, default=PROJECT_ROOT / "results")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "experiment":
        metrics = run_experiment(
            args.map,
            args.output,
            episodes=args.episodes,
            seed=args.seed,
            max_steps=args.max_steps,
        )
        for metric in metrics:
            print(
                f"{metric.strategy:16} p={metric.spawn_probability:.3f} "
                f"success={metric.success_rate:.1%} "
                f"steps={metric.mean_steps_success:.1f}"
            )
        return

    city_map = CityMap.from_file(args.map)
    with MultiProcessCityEnvironment(
        city_map,
        strategy=args.strategy,
        spawn_probability=args.spawn_probability,
        seed=args.seed,
        max_steps=args.max_steps,
    ) as environment:
        print(f"worker pids: agent={environment.worker_pids[0]}, bots={environment.worker_pids[1]}")
        result = environment.run_episode(
            record=args.gif is not None,
            start_index=args.start_index,
        )
    print(
        f"result={result.reason}, steps={result.steps}, "
        f"spawned_bots={result.spawned_bots}, collisions={result.collisions}"
    )
    if args.gif:
        save_episode_gif(city_map, result.frames, args.gif)
        print(f"animation: {args.gif}")


if __name__ == "__main__":
    main()

