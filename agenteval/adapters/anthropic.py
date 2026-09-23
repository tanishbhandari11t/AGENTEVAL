"""Anthropic Messages API / callable adapter."""

from __future__ import annotations

import inspect
from typing import Any

from agenteval.adapters.base import AgentAdapter
from agenteval.core.task import Task


class AnthropicAdapter(AgentAdapter):
    def __init__(self, wrapped: Any, *, name: str | None = None) -> None:
        super().__init__(wrapped, name=name or "anthropic-agent")

    async def run(self, task: str) -> Any:
        return await self._invoke(task)

    async def run_task(self, task: Task) -> Any:
        return await self._invoke(task.input)

    async def _invoke(self, task_text: str) -> Any:
        target = self.wrapped
        if hasattr(target, "run"):
            result = target.run(task_text)
        elif callable(target):
            result = target(task_text)
        else:
            raise TypeError("Anthropic adapter expects callable or run()")
        if inspect.isawaitable(result):
            result = await result
        if isinstance(result, dict):
            return result.get("content") or result.get("answer") or result
        if hasattr(result, "content"):
            content = result.content
            if isinstance(content, list) and content:
                block = content[0]
                return getattr(block, "text", block)
            return content
        return result
