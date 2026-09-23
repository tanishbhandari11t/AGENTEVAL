"""OpenAI-compatible callable / Agents SDK adapter."""

from __future__ import annotations

import inspect
from typing import Any

from agenteval.adapters.base import AgentAdapter
from agenteval.core.task import Task


class OpenAIAdapter(AgentAdapter):
    """Wrap OpenAI client helpers or Agents SDK runners."""

    def __init__(self, wrapped: Any, *, name: str | None = None) -> None:
        super().__init__(wrapped, name=name or "openai-agent")

    async def run(self, task: str) -> Any:
        return await self._invoke(task)

    async def run_task(self, task: Task) -> Any:
        return await self._invoke(task.input)

    async def _invoke(self, task_text: str) -> Any:
        target = self.wrapped
        if hasattr(target, "run"):
            result = target.run(task_text)
        elif hasattr(target, "invoke"):
            result = target.invoke(task_text)
        elif callable(target):
            result = target(task_text)
        else:
            raise TypeError("OpenAI adapter expects callable/run/invoke")
        if inspect.isawaitable(result):
            result = await result
        if isinstance(result, dict):
            return result.get("output") or result.get("answer") or result.get("content") or result
        if hasattr(result, "final_output"):
            return result.final_output
        if hasattr(result, "content"):
            return result.content
        return result
