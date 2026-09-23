"""HTTP reference agent — tiny stdlib server + HttpAdapter client entrypoint.

Run server:
    python -m examples.http_agent serve

Evaluate:
    python -m agenteval run --agent http://127.0.0.1:8787/run --adapter http --dataset sample
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agenteval.adapters.http import HttpAdapter

# Answers for the tiny sample dataset
_ANSWERS = {
    "capital of france": "Paris",
    "largest planet": "Jupiter",
    "17 * 24": "408",
    "84 / 4": "32",
    "product launch": "2024",
}


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A003
        return

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        payload = json.loads(raw.decode("utf-8") or "{}")
        task = str(payload.get("task", "")).casefold()
        answer = "unknown"
        for key, value in _ANSWERS.items():
            if key in task:
                answer = value
                break
        body = json.dumps({"answer": answer}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(host: str = "127.0.0.1", port: int = 8787) -> None:
    server = ThreadingHTTPServer((host, port), _Handler)
    print(f"HTTP reference agent on http://{host}:{port}/run")
    server.serve_forever()


# Default adapter pointing at the local server (for config / docs)
agent = HttpAdapter("http://127.0.0.1:8787/run", name="http-agent")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        serve()
    else:
        print("Usage: python -m examples.http_agent serve")
