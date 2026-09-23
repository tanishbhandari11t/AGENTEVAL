"""Evaluator contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import Trace


class Evaluator(ABC):
    """Score one task execution.

    Every evaluator returns the same shape: score, passed, explanation, metadata.
    """

    name: str = "evaluator"

    @abstractmethod
    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        """Return a standardized score for ``result`` given ``task`` and ``trace``."""

    def __call__(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        return self.evaluate(task, trace, result)
