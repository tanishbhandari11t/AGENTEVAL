"""Aggregate per-task evaluations into run-level metrics."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from agenteval.core.result import TaskResult


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = (len(ordered) - 1) * (q / 100.0)
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    weight = index - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def _group_stats(groups: dict[str, list[TaskResult]]) -> dict[str, dict[str, Any]]:
    stats: dict[str, dict[str, Any]] = {}
    for key, items in groups.items():
        success = sum(1 for item in items if item.success)
        stats[key] = {
            "tasks": len(items),
            "success_count": success,
            "success_rate": success / len(items) if items else 0.0,
        }
    return stats


def _ordered(items: Iterable[tuple[str, list[TaskResult]]]) -> dict[str, list[TaskResult]]:
    return dict(items)


def aggregate_run(tasks: list[TaskResult], *, trials: int = 1) -> dict[str, Any]:
    total = len(tasks)
    successes = [item for item in tasks if item.success]
    latencies = [item.trace.latency_ms / 1000.0 for item in tasks]
    token_values = [float(item.trace.total_tokens) for item in tasks if item.trace.total_tokens]
    costs = [
        item.trace.estimated_cost
        for item in tasks
        if item.trace.estimated_cost > 0 or item.trace.total_tokens > 0
    ]
    has_usage = bool(token_values)

    by_evaluator: dict[str, list[float]] = {}
    for item in tasks:
        for evaluation in item.evaluations:
            by_evaluator.setdefault(evaluation.evaluator, []).append(evaluation.score)

    category_groups: dict[str, list[TaskResult]] = {}
    difficulty_groups: dict[str, list[TaskResult]] = {}
    capability_groups: dict[str, list[TaskResult]] = {}
    for item in tasks:
        if item.category:
            category_groups.setdefault(item.category, []).append(item)
        if item.difficulty:
            difficulty_groups.setdefault(item.difficulty, []).append(item)
        for capability in item.capabilities:
            capability_groups.setdefault(capability, []).append(item)

    category_order = ("tool_use", "rag", "coding", "data_analysis", "multi_step")
    difficulty_order = ("easy", "medium", "hard", "adversarial")

    metrics: dict[str, Any] = {
        "tasks": total,
        "completed": sum(1 for item in tasks if item.status != "error"),
        "success_count": len(successes),
        "success_rate": (len(successes) / total) if total else 0.0,
        "avg_latency_s": _mean(latencies),
        "p50_latency_s": percentile(latencies, 50),
        "p95_latency_s": percentile(latencies, 95),
        "avg_tokens": _mean(token_values) if has_usage else None,
        "avg_cost": _mean(costs) if has_usage else None,
        "avg_cost_available": has_usage,
        "total_cost": sum(costs) if costs else (0.0 if has_usage else None),
        "total_tokens": int(sum(token_values)) if token_values else (0 if has_usage else None),
        "by_category": _group_stats(
            _ordered((name, category_groups[name]) for name in category_order if name in category_groups)
        ),
        "by_difficulty": _group_stats(
            _ordered((name, difficulty_groups[name]) for name in difficulty_order if name in difficulty_groups)
        ),
        "by_capability": _group_stats(dict(sorted(capability_groups.items()))),
    }

    for name, scores in by_evaluator.items():
        if name == "groundedness":
            continue
        metrics[name] = _mean(scores)

    grounded_scores = [
        evaluation.score
        for item in tasks
        for evaluation in item.evaluations
        if evaluation.evaluator == "groundedness" and evaluation.metadata.get("scored")
    ]
    if grounded_scores:
        metrics["groundedness"] = _mean(grounded_scores)

    hallucination_rates: list[float] = []
    for item in tasks:
        for evaluation in item.evaluations:
            if evaluation.evaluator == "hallucination":
                rate = evaluation.metadata.get("hallucination_rate")
                hallucination_rates.append(float(rate) if rate is not None else 1.0 - evaluation.score)
    if hallucination_rates:
        metrics["hallucination_rate"] = _mean(hallucination_rates)

    return metrics
