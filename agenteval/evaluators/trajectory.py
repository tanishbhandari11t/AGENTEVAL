"""Trajectory quality: order, redundancy, invalid actions, recovery."""

from __future__ import annotations

from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import StepType, Trace
from agenteval.evaluators.base import Evaluator


def _lcs_length(left: list[str], right: list[str]) -> int:
    if not left or not right:
        return 0
    prev = [0] * (len(right) + 1)
    for item in left:
        current = [0]
        for j, other in enumerate(right, start=1):
            if item == other:
                current.append(prev[j - 1] + 1)
            else:
                current.append(max(prev[j], current[-1]))
        prev = current
    return prev[-1]


class TrajectoryEvaluator(Evaluator):
    """Score the agent's tool sequence against an expected trajectory.

    Exact equality is not required. The score combines subsequence coverage,
    efficiency, invalid-action rate, and recovery after errors.
    """

    name = "trajectory"

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        expected = list(task.expected_trajectory or task.tools)
        actual = trace.tool_names()
        allowed = set(task.available_tools) or set(task.tools) or set(expected)

        if not expected:
            return EvaluationResult(
                evaluator=self.name,
                score=1.0 if not actual else 0.8,
                passed=True,
                explanation="No expected trajectory provided.",
                metadata={"expected": [], "actual": actual},
            )

        coverage = _lcs_length(expected, actual) / len(expected)
        efficiency = min(1.0, len(expected) / max(len(actual), 1))
        redundant = sum(1 for i in range(1, len(actual)) if actual[i] == actual[i - 1])
        invalid = [name for name in actual if allowed and name not in allowed]
        recovery = self._recovery_count(trace)
        invalid_rate = len(invalid) / max(len(actual), 1)
        redundant_rate = redundant / max(len(actual), 1)

        score = max(
            0.0,
            0.55 * coverage
            + 0.25 * efficiency
            + 0.10 * (1.0 - invalid_rate)
            + 0.10 * (1.0 if recovery or not trace.steps_of(StepType.ERROR) else 0.5),
        )
        passed = coverage >= 1.0 and invalid_rate == 0.0
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=passed,
            explanation=(
                f"Trajectory score {score:.2f}. "
                f"Redundant calls: {redundant}, invalid calls: {len(invalid)}, "
                f"recovery actions: {recovery}."
            ),
            metadata={
                "expected": expected,
                "actual": actual,
                "goal_completion": coverage,
                "tool_efficiency": efficiency,
                "redundant_actions": redundant,
                "invalid_actions": invalid,
                "recovery_actions": recovery,
                "redundant_rate": redundant_rate,
            },
        )

    @staticmethod
    def _recovery_count(trace: Trace) -> int:
        recoveries = 0
        errored: set[str] = set()
        for step in trace.steps:
            if step.type is StepType.ERROR and step.name:
                errored.add(step.name)
            elif step.type is StepType.TOOL_RESULT and step.name in errored and not step.error:
                recoveries += 1
                errored.discard(step.name)
        return recoveries
