"""HTTP agent adapter — language-agnostic eval target."""

from __future__ import annotations

import json
from typing import Any
from urllib import error, request

from agenteval.adapters.base import AgentAdapter
from agenteval.core.task import Task


class HttpAdapter(AgentAdapter):
    """POST task payloads to a running agent HTTP API."""

    def __init__(
        self,
        url: str,
        *,
        name: str | None = None,
        method: str = "POST",
        request_template: dict[str, Any] | None = None,
        answer_path: str = "answer",
        timeout: float = 120.0,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(url, name=name or "http-agent")
        self.url = url
        self.method = method.upper()
        self.request_template = request_template or {"task": "{{task}}"}
        self.answer_path = answer_path
        self.timeout = timeout
        self.headers = headers or {"Content-Type": "application/json"}

    async def run(self, task: str) -> Any:
        return self._invoke(task)

    async def run_task(self, task: Task) -> Any:
        return self._invoke(task.input)

    def _invoke(self, task_text: str) -> Any:
        payload = _render(self.request_template, task_text)
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(self.url, data=body, headers=self.headers, method=self.method)
        try:
            with request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"HTTP request failed: {exc}") from exc
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return raw
        return _dig(data, self.answer_path)


def _render(template: Any, task: str) -> Any:
    if isinstance(template, str):
        return template.replace("{{task}}", task)
    if isinstance(template, list):
        return [_render(item, task) for item in template]
    if isinstance(template, dict):
        return {key: _render(value, task) for key, value in template.items()}
    return template


def _dig(data: Any, path: str) -> Any:
    if not path:
        return data
    cur = data
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return data
    return cur
