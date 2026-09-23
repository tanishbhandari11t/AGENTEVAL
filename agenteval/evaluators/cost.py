"""Direct token/cost metrics — no LLM involved.

If no token usage was recorded, cost is reported as unavailable
rather than pretending it is $0.00.
"""

from __future__ import annotations

from typing import Any

from agenteval.core.pricing import estimate_cost
from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import Trace
from agenteval.evaluators.base import Evaluator


class CostEvaluator(Evaluator):
    name = "cost"

    def __init__(self, budget_usd: float = 0.10) -> None:
        self.budget_usd = budget_usd

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        budget = float(task.metadata.get("cost_budget", self.budget_usd))
        has_usage = bool(trace.input_tokens or trace.output_tokens or trace.total_tokens)
        cost = trace.estimated_cost
        available = True

        if cost <= 0.0 and has_usage:
            cost = estimate_cost(
                trace.input_tokens,
                trace.output_tokens,
                model=trace.model,
            )
            trace.estimated_cost = cost
        elif cost <= 0.0 and not has_usage:
            available = False
            cost = None

        if not available:
            return EvaluationResult(
                evaluator=self.name,
                score=1.0,
                passed=True,
                explanation="Cost unavailable — no token usage was recorded on this trace.",
                metadata={
                    "estimated_cost": None,
                    "available": False,
                    "budget": budget,
                    "input_tokens": trace.input_tokens,
                    "output_tokens": trace.output_tokens,
                    "total_tokens": trace.total_tokens,
                    "model": trace.model,
                },
            )

        assert cost is not None
        score = 1.0 if cost <= budget else max(0.0, budget / cost) if cost else 1.0
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=cost <= budget,
            explanation=f"Estimated cost ${cost:.4f} against a ${budget:.3f} budget.",
            metadata={
                "estimated_cost": cost,
                "available": True,
                "budget": budget,
                "input_tokens": trace.input_tokens,
                "output_tokens": trace.output_tokens,
                "total_tokens": trace.total_tokens,
                "model": trace.model,
            },
        )
