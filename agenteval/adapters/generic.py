"""Adapter for a plain Python callable or object with ``run`` / ``invoke``."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from agenteval.adapters.base import AgentAdapter
from agenteval.core.agent import Agent


class GenericAdapter(AgentAdapter):
    """Accept a callable, an Agent, or any object with ``run`` / ``invoke``."""

    def __init__(self, wrapped: Any, *, name: str | None = None) -> None:
        if isinstance(wrapped, Agent):
            super().__init__(wrapped, name=name or wrapped.name)
        elif callable(wrapped):
            super().__init__(wrapped, name=name or getattr(wrapped, "__name__", "generic-agent"))
        else:
            super().__init__(wrapped, name=name)

    async def run(self, task: str) -> Any:
        target = self.wrapped
        if isinstance(target, Agent):
            result = target.run(task)
        elif callable(target) and not hasattr(target, "run"):
            result = target(task)
        elif hasattr(target, "run"):
            result = target.run(task)
        elif hasattr(target, "invoke"):
            result = target.invoke(task)
        elif callable(target):
            result = target(task)
        else:
            raise TypeError(f"Cannot adapt {type(target)!r}: expected callable, run(), or invoke().")
        if inspect.isawaitable(result):
            return await result
        return result


def as_agent(obj: Any, *, name: str | None = None) -> Agent:
    if isinstance(obj, Agent):
        if name:
            obj.name = name
        return obj
    return GenericAdapter(obj, name=name)
