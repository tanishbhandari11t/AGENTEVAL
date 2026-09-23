"""Direct latency metrics — no LLM involved."""

from __future__ import annotations

from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import Trace
from agenteval.evaluators.base import Evaluator


class LatencyEvaluator(Evaluator):
    name = "latency"

    def __init__(self, budget_ms: float = 30_000.0) -> None:
        self.budget_ms = budget_ms

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        budget = float(task.metadata.get("latency_budget_ms", self.budget_ms))
        latency_ms = trace.latency_ms
        step_latencies = [step.latency_ms for step in trace.steps if step.latency_ms > 0]
        score = 1.0 if latency_ms <= budget else max(0.0, budget / latency_ms)
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=latency_ms <= budget,
            explanation=f"Latency {latency_ms / 1000:.2f}s against a {budget / 1000:.1f}s budget.",
            metadata={
                "latency_ms": latency_ms,
                "latency_s": latency_ms / 1000.0,
                "budget_ms": budget,
                "llm_calls": sum(1 for step in trace.steps if step.type.value == "LLM_CALL"),
                "tool_calls": len(trace.tool_names()),
                "step_latency_ms": step_latencies,
            },
        )
