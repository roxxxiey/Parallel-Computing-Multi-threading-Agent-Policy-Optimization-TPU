from __future__ import annotations

import argparse
from pathlib import Path

from .city_map import CityMap
from .experiments import run_experiment
from .learning import TabularLearner, evaluate, train
from .visualization import save_episode_gif

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Lab 2 multithreaded reinforcement-learning city simulation"
    )
    parser.add_argument("--map", type=Path, default=PROJECT_ROOT / "citymap.txt")
    subparsers = parser.add_subparsers(dest="command", required=True)

    train_parser = subparsers.add_parser("train", help="Train one policy set")
    train_parser.add_argument("--algorithm", choices=("q_learning", "sarsa"), required=True)
    train_parser.add_argument("--agents", type=int, choices=(1, 2, 3), default=1)
    train_parser.add_argument("--episodes", type=int, default=300)
    train_parser.add_argument("--spawn-probability", type=float, default=0.02)
    train_parser.add_argument("--seed", type=int, default=42)
    train_parser.add_argument("--max-steps", type=int, default=220)
    train_parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "results" / "policies")

    evaluate_parser = subparsers.add_parser("evaluate", help="Evaluate saved policies")
    evaluate_parser.add_argument("--algorithm", choices=("baseline", "q_learning", "sarsa"), required=True)
    evaluate_parser.add_argument("--agents", type=int, choices=(1, 2, 3), default=1)
    evaluate_parser.add_argument("--episodes", type=int, default=30)
    evaluate_parser.add_argument("--spawn-probability", type=float, default=0.02)
    evaluate_parser.add_argument("--seed", type=int, default=42)
    evaluate_parser.add_argument("--max-steps", type=int, default=220)
    evaluate_parser.add_argument("--policies", type=Path, default=PROJECT_ROOT / "results" / "policies")
    evaluate_parser.add_argument("--gif", type=Path)

    experiment = subparsers.add_parser("experiment", help="Run the full study")
    experiment.add_argument("--training-episodes", type=int, default=180)
    experiment.add_argument("--evaluation-episodes", type=int, default=30)
    experiment.add_argument("--seed", type=int, default=2026)
    experiment.add_argument("--max-steps", type=int, default=220)
    experiment.add_argument("--output", type=Path, default=PROJECT_ROOT / "results")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    city_map = CityMap.from_file(args.map)
    if args.command == "experiment":
        rows = run_experiment(
            args.map,
            args.output,
            training_episodes=args.training_episodes,
            evaluation_episodes=args.evaluation_episodes,
            seed=args.seed,
            max_steps=args.max_steps,
        )
        for row in rows:
            print(
                f"{row['algorithm']:10} agents={row['agent_count']} "
                f"p={row['spawn_probability']:.3f} "
                f"success={row['success_rate']:.1%} "
                f"steps={row['mean_steps_success']:.1f}"
            )
        return

    if args.command == "train":
        learners, history = train(
            city_map,
            algorithm=args.algorithm,
            agent_count=args.agents,
            episodes=args.episodes,
            spawn_probability=args.spawn_probability,
            seed=args.seed,
            max_steps=args.max_steps,
        )
        args.output.mkdir(parents=True, exist_ok=True)
        for agent_id, learner in enumerate(learners):
            learner.save(
                args.output
                / f"{args.algorithm}_agents_{args.agents}_agent_{agent_id}.json"
            )
        print(
            f"trained={args.algorithm}, agents={args.agents}, episodes={args.episodes}, "
            f"last_success={history.success_history[-1]:.1%}"
        )
        return

    learners = None
    if args.algorithm != "baseline":
        learners = [
            TabularLearner.load(
                args.policies
                / f"{args.algorithm}_agents_{args.agents}_agent_{agent_id}.json"
            )
            for agent_id in range(args.agents)
        ]
    records, frames = evaluate(
        city_map,
        algorithm=args.algorithm,
        agent_count=args.agents,
        spawn_probability=args.spawn_probability,
        episodes=args.episodes,
        seed=args.seed,
        max_steps=args.max_steps,
        learners=learners,
        record_first=args.gif is not None,
    )
    successes = sum(record.success for record in records)
    print(f"success={successes / len(records):.1%} ({successes}/{len(records)})")
    if args.gif:
        save_episode_gif(city_map, frames, args.gif)
        print(f"animation: {args.gif}")


if __name__ == "__main__":
    main()

