"""Evaluation and run result models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from agenteval.core.trace import Trace


def _fmt_cost(value: Any) -> str:
    if value is None:
        return "unavailable"
    return f"${float(value):.3f}"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


class EvaluationResult(BaseModel):
    """Standardized output of a single evaluator on a single trace."""

    evaluator: str
    score: float
    passed: bool
    explanation: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()


class TaskResult(BaseModel):
    """Per-task execution plus its evaluator scores."""

    task_id: str
    status: str
    output: Any = None
    trace: Trace
    evaluations: list[EvaluationResult] = Field(default_factory=list)
    category: str | None = None
    difficulty: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def success(self) -> bool:
        task_success = next(
            (item for item in self.evaluations if item.evaluator == "task_success"),
            None,
        )
        if task_success is not None:
            return task_success.passed
        return self.status == "success" and all(item.passed for item in self.evaluations)


class RunResult(BaseModel):
    """Aggregated outcome of evaluating an agent on a dataset."""

    run_id: str
    agent_name: str
    dataset: str
    dataset_version: str | None = None
    started_at: datetime = Field(default_factory=_utcnow)
    ended_at: datetime | None = None
    tasks: list[TaskResult] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    environment: dict[str, Any] = Field(default_factory=dict)
    experiment: dict[str, Any] = Field(default_factory=dict)
    adapter: str | None = None
    model: str | None = None
    trials: int = 1
    config: dict[str, Any] = Field(default_factory=dict)

    @property
    def completed(self) -> int:
        return sum(1 for item in self.tasks if item.status != "error")

    @property
    def success_count(self) -> int:
        return sum(1 for item in self.tasks if item.success)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    def __str__(self) -> str:
        total = len(self.tasks)
        completed = self.completed
        success = self.success_count
        rate = (success / total) if total else 0.0
        metrics = self.metrics
        title = "AGENTEVAL-100" if "100" in (self.dataset or "") else "AGENTEVAL"

        def fmt_num(key: str, *, suffix: str = "", digits: int = 2) -> str:
            value = metrics.get(key)
            if value is None:
                return "n/a"
            if isinstance(value, float):
                return f"{value:,.{digits}f}{suffix}"
            return f"{value:,}{suffix}"

        lines = [
            title,
            "",
            f"Tasks:             {total:>6}",
            f"Completed:         {completed:>6}",
            f"Success rate:      {_pct(rate):>8}",
            "",
            f"Tool accuracy:     {_pct(metrics.get('tool_accuracy')):>8}",
            f"Trajectory:        {_pct(metrics.get('trajectory')):>8}",
            f"Groundedness:      {_pct(metrics.get('groundedness')):>8}",
            f"Hallucination:     {_pct(metrics.get('hallucination_rate')):>8}",
            "",
            f"Avg latency:       {fmt_num('avg_latency_s', suffix='s'):>8}",
            f"P95 latency:       {fmt_num('p95_latency_s', suffix='s'):>8}",
            "",
            f"Avg tokens:        {fmt_num('avg_tokens', digits=0):>8}",
            f"Avg cost:          {_fmt_cost(metrics.get('avg_cost')):>8}",
        ]

        by_category = metrics.get("by_category") or {}
        if by_category:
            lines.extend(["", "By category"])
            for name, stats in by_category.items():
                lines.append(
                    f"  {name:<18} {_pct(stats.get('success_rate'))}  ({stats.get('success_count', 0)}/{stats.get('tasks', 0)})"
                )

        by_capability = metrics.get("by_capability") or {}
        if by_capability:
            lines.extend(["", "By capability"])
            for name, stats in sorted(by_capability.items(), key=lambda item: item[0]):
                lines.append(f"  {name:<22} {_pct(stats.get('success_rate'))}")

        env = self.environment
        if env.get("git_commit") or self.dataset_version:
            lines.extend(
                [
                    "",
                    f"Run:               {self.run_id}",
                    f"Dataset:           {self.dataset} v{self.dataset_version or '?'}",
                    f"Evaluators:        {env.get('evaluator_version', '?')}",
                    f"Git:               {env.get('git_commit') or 'n/a'}",
                ]
            )
        return "\n".join(lines)
