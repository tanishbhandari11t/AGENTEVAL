"""Public ``evaluate()`` API."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any

from agenteval.core.agent import Agent
from agenteval.core.result import RunResult
from agenteval.core.task import Task
from agenteval.evaluators.base import Evaluator
from agenteval.evaluators.registry import DEFAULT_EVALUATORS
from agenteval.runner.executor import BenchmarkRunner
from agenteval.storage.sqlite import SQLiteStore


def evaluate(
    agent: Agent,
    dataset: str | Sequence[Task] | Sequence[dict[str, Any]],
    evaluators: list[str] | list[Evaluator] | None = None,
    *,
    repeats: int | None = None,
    trials: int | None = None,
    store: str | None = None,
    inject: Any = None,
    robustness: Any = None,
) -> RunResult:
    """Evaluate an agent on a dataset and return a printable :class:`RunResult`.

    ``dataset`` may be a builtin name (``"tool_use"``), a JSON path, or a
    list of :class:`~agenteval.core.task.Task` objects.
    """

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(
            evaluate_async(
                agent,
                dataset,
                evaluators,
                repeats=repeats,
                trials=trials,
                store=store,
                inject=inject,
                robustness=robustness,
            )
        )
    raise RuntimeError("evaluate() cannot be called from a running event loop; use evaluate_async().")


async def evaluate_async(
    agent: Agent,
    dataset: str | Sequence[Task] | Sequence[dict[str, Any]],
    evaluators: list[str] | list[Evaluator] | None = None,
    *,
    repeats: int | None = None,
    trials: int | None = None,
    store: str | None = None,
    inject: Any = None,
    robustness: Any = None,
) -> RunResult:
    persist = SQLiteStore(store) if store else None
    runner = BenchmarkRunner(
        evaluators=evaluators or list(DEFAULT_EVALUATORS),
        persist=persist,
    )
    n = trials if trials is not None else (repeats if repeats is not None else 1)
    return await runner.run(agent, dataset, trials=n, inject=inject, robustness=robustness)
