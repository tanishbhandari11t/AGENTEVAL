"""Deterministic groundedness / citation check. No LLM judge."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import StepType, Trace
from agenteval.evaluators.base import Evaluator
from agenteval.evaluators.task_success import _normalize_text, _unwrap_output


class GroundednessEvaluator(Evaluator):
    """Score whether the answer is tied to required evidence documents.

    A task passes when every ``required_evidence`` document is cited in a
    retrieval/read step or in the answer text. If no evidence is specified,
    the evaluator is a no-op pass so it can sit in the default suite.
    """

    name = "groundedness"

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        required = list(task.required_evidence)
        if not required:
            return EvaluationResult(
                evaluator=self.name,
                score=1.0,
                passed=True,
                explanation="No required evidence; groundedness not scored.",
                metadata={"cited": [], "missing": [], "scored": False},
            )

        answer = _normalize_text(_unwrap_output(result if result is not None else trace.final_answer)).casefold()
        cited: list[str] = []
        for doc in required:
            needle = Path(doc).name.casefold()
            in_answer = needle in answer
            in_trace = any(
                needle in f"{step.name} {_normalize_text(step.input)} {_normalize_text(step.output)}".casefold()
                for step in trace.steps_of(StepType.RETRIEVAL, StepType.TOOL_CALL, StepType.TOOL_RESULT)
            )
            if in_answer or in_trace:
                cited.append(doc)
        missing = [doc for doc in required if doc not in cited]
        score = len(cited) / len(required)
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=not missing,
            explanation="All required evidence cited." if not missing else f"Missing citations: {missing}.",
            metadata={"cited": cited, "missing": missing, "scored": True},
        )
