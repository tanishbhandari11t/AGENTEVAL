"""MCP stdio adapter — evaluate an agent exposed as an MCP server."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import threading
from typing import Any

from agenteval._version import __version__
from agenteval.adapters.base import AgentAdapter
from agenteval.core.task import Task
from agenteval.core.trace import StepType, get_current_trace

PREFERRED_TOOLS = ("run_task", "run", "agent", "evaluate", "chat", "ask")


def split_command(spec: str) -> list[str]:
    spec = spec.strip()
    if spec.startswith("mcp:"):
        spec = spec[4:].strip()
    if os.name == "nt":
        return spec.split()
    return shlex.split(spec)


class McpAdapter(AgentAdapter):
    """Launch an MCP server over stdio and send each task through a tool call."""

    adapter_name = "mcp"

    def __init__(
        self,
        command: str | list[str],
        *,
        name: str | None = None,
        tool: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        argv = command if isinstance(command, list) else split_command(str(command))
        super().__init__(argv, name=name or "mcp-agent")
        self.command = argv
        self.tool = tool
        self.timeout = timeout
        self._proc: subprocess.Popen[str] | None = None
        self._next_id = 1
        self._tools: list[str] = []

    def validate(self) -> list[str]:
        if not self.command:
            return ["MCP command is empty"]
        return []

    async def run(self, task: str) -> Any:
        return self._invoke(task)

    async def run_task(self, task: Task) -> Any:
        return self._invoke(task.input)

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        try:
            proc.stdin.close() if proc.stdin else None
        except OSError:
            pass
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()

    def _ensure(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            return
        self._proc = subprocess.Popen(  # noqa: S603
            self.command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "agenteval", "version": __version__},
            },
        )
        self._notify("notifications/initialized")
        listed = self._rpc("tools/list", {})
        tools = listed.get("tools") if isinstance(listed, dict) else None
        self._tools = [str(item.get("name")) for item in (tools or []) if isinstance(item, dict)]
        trace = get_current_trace()
        if trace is not None:
            trace.record(
                StepType.TOOL_RESULT,
                name="mcp.tools/list",
                output={"tools": self._tools},
            )

    def _invoke(self, task_text: str) -> Any:
        self._ensure()
        tool = self._choose_tool()
        trace = get_current_trace()
        if trace is not None:
            trace.record(StepType.TOOL_CALL, name=tool, input={"task": task_text})
        result = self._rpc("tools/call", {"name": tool, "arguments": {"task": task_text}})
        answer = _extract_answer(result)
        if trace is not None:
            trace.record(StepType.TOOL_RESULT, name=tool, output={"result": answer})
        return answer

    def _choose_tool(self) -> str:
        if self.tool:
            return self.tool
        for name in PREFERRED_TOOLS:
            if name in self._tools:
                return name
        if self._tools:
            return self._tools[0]
        raise RuntimeError("MCP server exposed no tools")

    def _notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        self._write({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def _rpc(self, method: str, params: dict[str, Any]) -> Any:
        msg_id = self._next_id
        self._next_id += 1
        self._write({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params})
        while True:
            payload = self._read()
            if payload.get("id") != msg_id:
                continue
            if "error" in payload:
                raise RuntimeError(f"MCP {method} failed: {payload['error']}")
            return payload.get("result")

    def _write(self, payload: dict[str, Any]) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise RuntimeError("MCP process is not running")
        proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        proc.stdin.flush()

    def _read(self) -> dict[str, Any]:
        proc = self._proc
        if proc is None or proc.stdout is None:
            raise RuntimeError("MCP process is not running")
        line = _readline_timeout(proc, self.timeout)
        if not line:
            err = ""
            if proc.stderr is not None:
                err = proc.stderr.read()
            raise RuntimeError(f"MCP server closed stdout. {err}".strip())
        return json.loads(line)


def _readline_timeout(proc: subprocess.Popen[str], timeout: float) -> str:
    if proc.stdout is None:
        raise RuntimeError("MCP process is not running")
    holder: list[str] = []
    error: list[BaseException] = []

    def _reader() -> None:
        try:
            holder.append(proc.stdout.readline() if proc.stdout is not None else "")
        except Exception as exc:  # noqa: BLE001
            error.append(exc)

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        proc.kill()
        raise TimeoutError(f"MCP server did not respond within {timeout:.0f}s")
    if error:
        raise error[0]
    return holder[0] if holder else ""


def _extract_answer(result: Any) -> Any:
    if isinstance(result, dict):
        content = result.get("content")
        if isinstance(content, list) and content:
            first = content[0]
            if isinstance(first, dict) and "text" in first:
                text = first["text"]
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict) and "answer" in parsed:
                        return parsed["answer"]
                    return parsed
                except (TypeError, json.JSONDecodeError):
                    return text
        if "answer" in result:
            return result["answer"]
        if "structuredContent" in result:
            structured = result["structuredContent"]
            if isinstance(structured, dict) and "answer" in structured:
                return structured["answer"]
            return structured
    return result
