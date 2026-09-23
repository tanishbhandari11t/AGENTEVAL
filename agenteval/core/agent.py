"""Agent interface that AGENTEVAL evaluates against."""

from __future__ import annotations

import inspect
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any


class Agent(ABC):
    """Base class for agents under evaluation.

    Implement :meth:`run` with either a sync or async body. The runner
    accepts both. The argument is the task input string, matching the
    public ``evaluate(agent=..., dataset=...)`` contract.
    """

    name: str = "unnamed"

    def __init__(self, name: str | None = None) -> None:
        if name is not None:
            self.name = name

    @abstractmethod
    async def run(self, task: str) -> Any:
        """Execute the agent against a single task input and return its answer."""

    async def __call__(self, task: str) -> Any:
        return await self.run(task)


class FunctionAgent(Agent):
    """Wrap a plain callable so it can be evaluated without subclassing."""

    def __init__(
        self,
        fn: Callable[[str], Any | Awaitable[Any]],
        *,
        name: str | None = None,
    ) -> None:
        super().__init__(name=name or getattr(fn, "__name__", "function-agent"))
        self._fn = fn

    async def run(self, task: str) -> Any:
        result = self._fn(task)
        if inspect.isawaitable(result):
            return await result
        return result


async def invoke_agent(agent: Agent, task: str) -> Any:
    """Call ``agent.run`` whether it is implemented as sync or async."""
    result = agent.run(task)
    if inspect.isawaitable(result):
        return await result
    return result


async def invoke_on_task(agent: Agent, task: Any) -> Any:
    """Prefer ``run_task(Task)`` when the agent implements it."""
    run_task = getattr(agent, "run_task", None)
    if callable(run_task):
        result = run_task(task)
        if inspect.isawaitable(result):
            return await result
        return result
    return await invoke_agent(agent, task.input if hasattr(task, "input") else str(task))
