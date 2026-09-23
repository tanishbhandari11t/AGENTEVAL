"""Tool-selection and tool-success metrics."""

from __future__ import annotations

from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import StepType, Trace
from agenteval.evaluators.base import Evaluator


class ToolAccuracyEvaluator(Evaluator):
    """Compare required tools against the tools the agent actually called.

    Reports selection recall (required tools that were used), extra calls,
    and the fraction of tool calls that completed without an error.
    """

    name = "tool_accuracy"

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        required = list(dict.fromkeys(task.expected_trajectory or task.tools))
        used = trace.tool_names()
        used_unique = list(dict.fromkeys(used))

        if not required:
            success_rate = self._tool_success_rate(trace)
            return EvaluationResult(
                evaluator=self.name,
                score=success_rate,
                passed=success_rate >= 1.0 or not used,
                explanation=(
                    "No required tools specified."
                    if not used
                    else f"No required tools specified; tool success rate {success_rate:.1%}."
                ),
                metadata={
                    "required": [],
                    "used": used,
                    "correct": [],
                    "missing": [],
                    "incorrect": used_unique,
                    "tool_success_rate": success_rate,
                },
            )

        required_set = set(required)
        used_set = set(used_unique)
        correct = sorted(required_set & used_set)
        missing = sorted(required_set - used_set)
        incorrect = sorted(used_set - required_set)
        selection = len(correct) / len(required)
        success_rate = self._tool_success_rate(trace)
        score = 0.7 * selection + 0.3 * success_rate
        passed = selection >= 1.0 and success_rate >= 1.0
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=passed,
            explanation=(
                f"Required tools: {len(required)}, correct: {len(correct)}, "
                f"incorrect calls: {len(incorrect)}, missing: {len(missing)}."
            ),
            metadata={
                "required": required,
                "used": used,
                "correct": correct,
                "missing": missing,
                "incorrect": incorrect,
                "selection_accuracy": selection,
                "tool_success_rate": success_rate,
            },
        )

    @staticmethod
    def _tool_success_rate(trace: Trace) -> float:
        calls = trace.steps_of(StepType.TOOL_CALL)
        if not calls:
            return 1.0
        errors = {step.name for step in trace.steps_of(StepType.ERROR)}
        failed = 0
        for call in calls:
            if call.error or call.name in errors:
                failed += 1
                continue
            result = next(
                (
                    step
                    for step in trace.steps
                    if step.type is StepType.TOOL_RESULT and step.name == call.name
                    and step.timestamp >= call.timestamp
                ),
                None,
            )
            if result is None or result.error:
                failed += 1
        return max(0.0, 1.0 - failed / len(calls))
