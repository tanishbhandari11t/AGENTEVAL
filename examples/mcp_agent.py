"""Minimal MCP stdio agent for adapter tests — no extra packages.

    py -3 -m agenteval run --adapter mcp --agent "py -3 examples/mcp_agent.py" --dataset sample
"""

from __future__ import annotations

import json
import sys


ANSWERS = {
    "capital of France": "Paris",
    "largest planet": "Jupiter",
    "17 * 24": "408",
    "(84 / 4) + 11": "32",
    "product launch": "2024",
}


def _answer(task: str) -> str:
    lowered = task.casefold()
    for needle, value in ANSWERS.items():
        if needle.casefold() in lowered:
            return value
    return "unknown"


def _write(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        msg = json.loads(line)
        method = msg.get("method")
        msg_id = msg.get("id")
        if method == "initialize":
            _write(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "agenteval-mcp-example", "version": "0.5.0"},
                    },
                }
            )
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            _write(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "tools": [
                            {
                                "name": "run_task",
                                "description": "Answer a benchmark task",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {"task": {"type": "string"}},
                                    "required": ["task"],
                                },
                            }
                        ]
                    },
                }
            )
        elif method == "tools/call":
            params = msg.get("params") or {}
            args = params.get("arguments") or {}
            text = _answer(str(args.get("task") or ""))
            _write(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {"content": [{"type": "text", "text": text}]},
                }
            )
        elif msg_id is not None:
            _write(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Unknown method {method}"},
                }
            )


if __name__ == "__main__":
    main()
