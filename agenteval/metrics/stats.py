"""Statistical helpers for repeated-trial evaluation."""

from __future__ import annotations

import math
import random
from typing import Any


def mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def stdev(values: list[float]) -> float | None:
    if len(values) < 2:
        return 0.0 if values else None
    m = mean(values) or 0.0
    variance = sum((x - m) ** 2 for x in values) / (len(values) - 1)
    return math.sqrt(variance)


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


def bootstrap_ci(
    values: list[float],
    *,
    confidence: float = 0.95,
    samples: int = 1000,
    seed: int = 42,
) -> tuple[float | None, float | None, float | None]:
    """Return (mean, low, high) for a bootstrap confidence interval."""
    if not values:
        return None, None, None
    if len(values) == 1:
        return values[0], values[0], values[0]
    rng = random.Random(seed)
    n = len(values)
    means: list[float] = []
    for _ in range(samples):
        draw = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(draw) / n)
    alpha = (1.0 - confidence) / 2.0
    low = percentile(means, alpha * 100)
    high = percentile(means, (1.0 - alpha) * 100)
    return mean(values), low, high


def trial_success_rates(tasks: list[Any], *, trials: int) -> list[float]:
    """Group executions by trial index when tasks are repeated trials×N."""
    if trials <= 1 or not tasks:
        rate = sum(1 for t in tasks if getattr(t, "success", False)) / max(len(tasks), 1)
        return [rate]
    unique_ids = list(dict.fromkeys(t.task_id for t in tasks))
    n_tasks = len(unique_ids)
    if n_tasks == 0:
        return []
    rates: list[float] = []
    for trial in range(trials):
        chunk = tasks[trial * n_tasks : (trial + 1) * n_tasks]
        if not chunk:
            continue
        rates.append(sum(1 for t in chunk if t.success) / len(chunk))
    return rates


def enrich_with_statistics(metrics: dict[str, Any], tasks: list[Any], *, trials: int) -> dict[str, Any]:
    rates = trial_success_rates(tasks, trials=trials)
    m, low, high = bootstrap_ci(rates if len(rates) > 1 else (
        [1.0 if t.success else 0.0 for t in tasks]
    ))
    metrics["trials"] = trials
    metrics["success_rate_mean"] = m
    metrics["success_rate_std"] = stdev(rates) if len(rates) > 1 else 0.0
    metrics["success_rate_ci95"] = {"low": low, "high": high}
    if m is not None and low is not None and high is not None:
        metrics["success_rate_display"] = f"{m * 100:.1f}% [{low * 100:.1f}%, {high * 100:.1f}%]"
    return metrics
