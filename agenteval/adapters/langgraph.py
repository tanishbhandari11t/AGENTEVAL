"""LangGraph adapter — optional dependency."""

from __future__ import annotations

from typing import Any

from agenteval.adapters.base import AgentAdapter
from agenteval.core.task import Task


class LangGraphAdapter(AgentAdapter):
    """Wrap a compiled LangGraph (or anything with ``ainvoke`` / ``invoke``)."""

    def __init__(self, graph: Any, *, name: str | None = None, input_key: str = "input") -> None:
        super().__init__(graph, name=name or getattr(graph, "name", "langgraph-agent"))
        self.input_key = input_key

    async def run(self, task: str) -> Any:
        return await self._invoke(task)

    async def run_task(self, task: Task) -> Any:
        return await self._invoke(task.input)

    async def _invoke(self, task_text: str) -> Any:
        graph = self.wrapped
        payload = {self.input_key: task_text, "messages": [{"role": "user", "content": task_text}]}
        if hasattr(graph, "ainvoke"):
            result = await graph.ainvoke(payload)
        elif hasattr(graph, "invoke"):
            result = graph.invoke(payload)
        else:
            raise TypeError("LangGraph object must expose invoke/ainvoke")
        return _extract_answer(result)


def _extract_answer(result: Any) -> Any:
    if result is None:
        return None
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        for key in ("output", "answer", "result", "final", "response"):
            if key in result:
                return result[key]
        messages = result.get("messages")
        if isinstance(messages, list) and messages:
            last = messages[-1]
            if isinstance(last, dict) and "content" in last:
                return last["content"]
            if hasattr(last, "content"):
                return last.content
        return result
    if hasattr(result, "content"):
        return result.content
    return result
