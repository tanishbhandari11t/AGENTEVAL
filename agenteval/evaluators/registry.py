"""Named evaluator registry used by ``evaluate()`` and the CLI."""

from __future__ import annotations

from agenteval.evaluators.base import Evaluator
from agenteval.evaluators.cost import CostEvaluator
from agenteval.evaluators.groundedness import GroundednessEvaluator
from agenteval.evaluators.hallucination import HallucinationEvaluator
from agenteval.evaluators.latency import LatencyEvaluator
from agenteval.evaluators.llm_judge import LLMJudgeEvaluator
from agenteval.evaluators.task_success import TaskSuccessEvaluator
from agenteval.evaluators.tool_accuracy import ToolAccuracyEvaluator
from agenteval.evaluators.trajectory import TrajectoryEvaluator

DEFAULT_EVALUATORS = (
    "task_success",
    "tool_accuracy",
    "trajectory",
    "groundedness",
    "latency",
    "cost",
)

_FACTORIES: dict[str, type[Evaluator]] = {
    "task_success": TaskSuccessEvaluator,
    "tool_accuracy": ToolAccuracyEvaluator,
    "trajectory": TrajectoryEvaluator,
    "groundedness": GroundednessEvaluator,
    "hallucination": HallucinationEvaluator,
    "llm_judge": LLMJudgeEvaluator,
    "latency": LatencyEvaluator,
    "cost": CostEvaluator,
}


def get_evaluator(name: str) -> Evaluator:
    key = name.strip().casefold()
    if key not in _FACTORIES:
        known = ", ".join(sorted(_FACTORIES))
        raise KeyError(f"Unknown evaluator {name!r}. Known: {known}")
    return _FACTORIES[key]()


def resolve_evaluators(
    evaluators: list[str] | list[Evaluator] | None,
) -> list[Evaluator]:
    if evaluators is None:
        return [get_evaluator(name) for name in DEFAULT_EVALUATORS]
    resolved: list[Evaluator] = []
    for item in evaluators:
        if isinstance(item, Evaluator):
            resolved.append(item)
        elif isinstance(item, str):
            resolved.append(get_evaluator(item))
        else:
            raise TypeError(f"Evaluator must be a name or Evaluator instance, got {type(item)}")
    return resolved
