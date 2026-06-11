from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt

from .city_map import CityMap
from .learning import TabularLearner, evaluate, train
from .model import ACTIONS, EvaluationRecord, TrainingResult
from .visualization import (
    save_episode_gif,
    save_map_png,
    save_trajectory_contact_sheet,
)

ALGORITHMS = ("baseline", "q_learning", "sarsa")


def _write_records(records: list[EvaluationRecord], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(asdict(records[0])))
        writer.writeheader()
        writer.writerows(asdict(record) for record in records)


def _aggregate(records: list[EvaluationRecord]) -> list[dict[str, float | int | str]]:
    groups: dict[tuple[str, int, float], list[EvaluationRecord]] = defaultdict(list)
    for record in records:
        groups[(record.algorithm, record.agent_count, record.spawn_probability)].append(
            record
        )
    rows = []
    for (algorithm, agent_count, probability), group in sorted(groups.items()):
        successful = [record.steps for record in group if record.success]
        rows.append(
            {
                "algorithm": algorithm,
                "agent_count": agent_count,
                "spawn_probability": probability,
                "deliveries": len(group),
                "success_rate": len(successful) / len(group),
                "mean_steps_success": mean(successful) if successful else 0.0,
                "mean_steps_all": mean(record.steps for record in group),
            }
        )
    return rows


def _write_dict_rows(rows: list[dict], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _plot_performance(rows: list[dict], output: Path) -> None:
    for agent_count in (1, 2, 3):
        figure, axes = plt.subplots(1, 2, figsize=(11, 4.5))
        for algorithm in ALGORITHMS:
            selected = sorted(
                (
                    row
                    for row in rows
                    if row["agent_count"] == agent_count
                    and row["algorithm"] == algorithm
                ),
                key=lambda row: row["spawn_probability"],
            )
            axes[0].plot(
                [row["spawn_probability"] for row in selected],
                [row["success_rate"] for row in selected],
                marker="o",
                label=algorithm,
            )
            axes[1].plot(
                [row["spawn_probability"] for row in selected],
                [row["mean_steps_success"] for row in selected],
                marker="o",
                label=algorithm,
            )
        axes[0].set_title("Вероятность доставки")
        axes[0].set_ylabel("Доля успехов")
        axes[1].set_title("Шаги успешной доставки")
        axes[1].set_ylabel("Шаги")
        for axis in axes:
            axis.set_xlabel("Вероятность генерации бота")
            axis.grid(alpha=0.25)
            axis.legend()
        figure.suptitle(f"Сравнение политик, доставщиков: {agent_count}")
        figure.tight_layout()
        figure.savefig(output / f"performance_agents_{agent_count}.png", dpi=180)
        plt.close(figure)


def _plot_training(
    histories: dict[tuple[str, int], TrainingResult],
    output: Path,
) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for (algorithm, agent_count), history in histories.items():
        window = max(1, len(history.reward_history) // 20)

        def moving_average(values: list[float]) -> list[float]:
            return [
                mean(values[max(0, index - window + 1) : index + 1])
                for index in range(len(values))
            ]

        label = f"{algorithm}, n={agent_count}"
        axes[0].plot(moving_average(history.reward_history), label=label)
        axes[1].plot(moving_average(history.success_history), label=label)
    axes[0].set_title("Средняя награда")
    axes[1].set_title("Доля доставок в обучении")
    for axis in axes:
        axis.set_xlabel("Эпизод")
        axis.grid(alpha=0.2)
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(output / "training_curves.png", dpi=180)
    plt.close(figure)


def _policy_action_rows(
    policies: dict[tuple[str, int], list[TabularLearner]],
) -> list[dict[str, int | str]]:
    rows = []
    for (algorithm, agent_count), learners in sorted(policies.items()):
        counter: Counter[str] = Counter()
        for learner in learners:
            for values in learner.q_table.values():
                counter[ACTIONS[max(range(len(values)), key=values.__getitem__)]] += 1
        total = sum(counter.values())
        for action in ACTIONS:
            rows.append(
                {
                    "algorithm": algorithm,
                    "agent_count": agent_count,
                    "action": action,
                    "states": counter[action],
                    "share": counter[action] / total if total else 0.0,
                }
            )
    return rows


def _plot_policy_actions(rows: list[dict], output: Path) -> None:
    labels = [
        f"{algorithm}\nn={agent_count}"
        for algorithm in ("q_learning", "sarsa")
        for agent_count in (1, 2, 3)
    ]
    figure, axis = plt.subplots(figsize=(9, 5))
    bottoms = [0.0] * len(labels)
    for action in ACTIONS:
        values = []
        for algorithm in ("q_learning", "sarsa"):
            for agent_count in (1, 2, 3):
                row = next(
                    item
                    for item in rows
                    if item["algorithm"] == algorithm
                    and item["agent_count"] == agent_count
                    and item["action"] == action
                )
                values.append(row["share"])
        axis.bar(labels, values, bottom=bottoms, label=action)
        bottoms = [left + right for left, right in zip(bottoms, values)]
    axis.set_title("Распределение жадных действий в финальных политиках")
    axis.set_ylabel("Доля состояний")
    axis.legend(ncol=5, fontsize=8)
    figure.tight_layout()
    figure.savefig(output / "policy_actions.png", dpi=180)
    plt.close(figure)


def run_experiment(
    map_path: str | Path,
    output_dir: str | Path,
    training_episodes: int = 180,
    evaluation_episodes: int = 30,
    spawn_probabilities: tuple[float, ...] = (0.005, 0.02, 0.05),
    seed: int = 2026,
    max_steps: int = 220,
) -> list[dict]:
    city_map = CityMap.from_file(map_path)
    output = Path(output_dir)
    policies_dir = output / "policies"
    output.mkdir(parents=True, exist_ok=True)
    policies_dir.mkdir(parents=True, exist_ok=True)
    save_map_png(city_map, output / "city_map.png")

    policies: dict[tuple[str, int], list[TabularLearner]] = {}
    histories: dict[tuple[str, int], TrainingResult] = {}
    for algorithm in ("q_learning", "sarsa"):
        for agent_count in (1, 2, 3):
            learners, history = train(
                city_map,
                algorithm=algorithm,
                agent_count=agent_count,
                episodes=training_episodes,
                spawn_probability=0.02,
                seed=seed + agent_count * 1_000 + (0 if algorithm == "q_learning" else 10_000),
                max_steps=max_steps,
            )
            policies[(algorithm, agent_count)] = learners
            histories[(algorithm, agent_count)] = history
            for agent_id, learner in enumerate(learners):
                learner.save(
                    policies_dir / f"{algorithm}_agents_{agent_count}_agent_{agent_id}.json"
                )

    records: list[EvaluationRecord] = []
    demo_frames = []
    for agent_count in (1, 2, 3):
        for probability in spawn_probabilities:
            baseline, _ = evaluate(
                city_map,
                algorithm="baseline",
                agent_count=agent_count,
                spawn_probability=probability,
                episodes=evaluation_episodes,
                seed=seed + agent_count * 100 + int(probability * 100_000),
                max_steps=max_steps,
            )
            records.extend(baseline)
            for algorithm in ("q_learning", "sarsa"):
                evaluated, frames = evaluate(
                    city_map,
                    algorithm=algorithm,
                    agent_count=agent_count,
                    spawn_probability=probability,
                    episodes=evaluation_episodes,
                    seed=seed
                    + agent_count * 100
                    + int(probability * 100_000)
                    + (1 if algorithm == "q_learning" else 2),
                    max_steps=max_steps,
                    learners=policies[(algorithm, agent_count)],
                    record_first=(
                        algorithm == "q_learning"
                        and agent_count == 3
                        and probability == 0.02
                    ),
                )
                records.extend(evaluated)
                if frames:
                    demo_frames = frames

    _write_records(records, output / "evaluation_records.csv")
    aggregate_rows = _aggregate(records)
    _write_dict_rows(aggregate_rows, output / "metrics.csv")
    _plot_performance(aggregate_rows, output)
    _plot_training(histories, output)
    action_rows = _policy_action_rows(policies)
    _write_dict_rows(action_rows, output / "policy_actions.csv")
    _plot_policy_actions(action_rows, output)
    if demo_frames:
        save_episode_gif(city_map, demo_frames, output / "episode.gif")
        save_trajectory_contact_sheet(city_map, demo_frames, output / "trajectory.png")
    return aggregate_rows

