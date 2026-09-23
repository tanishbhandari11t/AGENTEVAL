"""Adapter contract: wrap a foreign agent so AGENTEVAL can run it."""

from __future__ import annotations

from abc import abstractmethod
from typing import Any

from agenteval.core.agent import Agent


class AgentAdapter(Agent):
    """Turn a third-party agent into an :class:`~agenteval.core.agent.Agent`."""

    adapter_name: str = "base"

    def __init__(self, wrapped: Any, *, name: str | None = None) -> None:
        super().__init__(name=name or getattr(wrapped, "name", wrapped.__class__.__name__))
        self.wrapped = wrapped

    def validate(self) -> list[str]:
        """Return human-readable validation problems (empty = ok)."""
        if self.wrapped is None:
            return ["wrapped agent is None"]
        return []

    def capabilities(self) -> list[str]:
        return [self.adapter_name]

    @abstractmethod
    async def run(self, task: str) -> Any:
        raise NotImplementedError
