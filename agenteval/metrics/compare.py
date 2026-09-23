"""Compare two evaluation runs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from agenteval.core.result import RunResult


METRIC_KEYS = (
    "success_rate",
    "tool_accuracy",
    "trajectory",
    "groundedness",
    "avg_latency_s",
    "avg_cost",
    "avg_tokens",
)

HIGHER_IS_BETTER = {
    "success_rate",
    "tool_accuracy",
    "trajectory",
    "groundedness",
}


class ComparisonDelta(BaseModel):
    metric: str
    baseline: float | None
    candidate: float | None
    delta: float | None
    relative: float | None = None
    improved: bool | None = None


class ComparisonResult(BaseModel):
    baseline_id: str
    candidate_id: str
    baseline_agent: str
    candidate_agent: str
    metrics: list[ComparisonDelta] = Field(default_factory=list)
    by_category: dict[str, dict[str, Any]] = Field(default_factory=dict)
    by_capability: dict[str, dict[str, Any]] = Field(default_factory=dict)
    improved_tasks: list[str] = Field(default_factory=list)
    regressed_tasks: list[str] = Field(default_factory=list)
    unchanged_tasks: list[str] = Field(default_factory=list)
    regression_detected: bool = False

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def _delta(metric: str, a: float | None, b: float | None) -> ComparisonDelta:
    if a is None or b is None:
        return ComparisonDelta(metric=metric, baseline=a, candidate=b, delta=None)
    diff = b - a
    relative = (diff / a) if a != 0 else None
    if diff == 0:
        improved = None
    elif metric in HIGHER_IS_BETTER:
        improved = diff > 0
    else:
        improved = diff < 0
    return ComparisonDelta(
        metric=metric,
        baseline=a,
        candidate=b,
        delta=diff,
        relative=relative,
        improved=improved,
    )


def _task_success_map(run: RunResult) -> dict[str, bool]:
    """Latest success per task_id (last trial wins if repeats)."""
    out: dict[str, bool] = {}
    for task in run.tasks:
        out[task.task_id] = task.success
    return out


def compare_runs(
    baseline: RunResult,
    candidate: RunResult,
    *,
    regression_threshold: float = 0.03,
) -> ComparisonResult:
    metrics = [
        _delta(key, baseline.metrics.get(key), candidate.metrics.get(key))
        for key in METRIC_KEYS
        if key in baseline.metrics or key in candidate.metrics
    ]

    by_category: dict[str, dict[str, Any]] = {}
    base_cat = baseline.metrics.get("by_category") or {}
    cand_cat = candidate.metrics.get("by_category") or {}
    for name in sorted(set(base_cat) | set(cand_cat)):
        b = (base_cat.get(name) or {}).get("success_rate")
        c = (cand_cat.get(name) or {}).get("success_rate")
        d = None if b is None or c is None else c - b
        by_category[name] = {"baseline": b, "candidate": c, "delta": d}

    by_capability: dict[str, dict[str, Any]] = {}
    base_cap = baseline.metrics.get("by_capability") or {}
    cand_cap = candidate.metrics.get("by_capability") or {}
    for name in sorted(set(base_cap) | set(cand_cap)):
        b = (base_cap.get(name) or {}).get("success_rate")
        c = (cand_cap.get(name) or {}).get("success_rate")
        d = None if b is None or c is None else c - b
        by_capability[name] = {"baseline": b, "candidate": c, "delta": d}

    base_map = _task_success_map(baseline)
    cand_map = _task_success_map(candidate)
    improved, regressed, unchanged = [], [], []
    for tid in sorted(set(base_map) | set(cand_map)):
        b, c = base_map.get(tid), cand_map.get(tid)
        if b is None or c is None:
            continue
        if not b and c:
            improved.append(tid)
        elif b and not c:
            regressed.append(tid)
        else:
            unchanged.append(tid)

    success_delta = next((m for m in metrics if m.metric == "success_rate"), None)
    regression = bool(
        success_delta
        and success_delta.delta is not None
        and success_delta.delta < -regression_threshold
    )

    return ComparisonResult(
        baseline_id=baseline.run_id,
        candidate_id=candidate.run_id,
        baseline_agent=baseline.agent_name,
        candidate_agent=candidate.agent_name,
        metrics=metrics,
        by_category=by_category,
        by_capability=by_capability,
        improved_tasks=improved,
        regressed_tasks=regressed,
        unchanged_tasks=unchanged,
        regression_detected=regression or bool(regressed),
    )
