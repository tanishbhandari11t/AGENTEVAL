"""Minimal stdlib HTTP server for the IDE extension."""

from __future__ import annotations

import asyncio
import json
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from agenteval.adapters import resolve_agent
from agenteval.analysis.autopsy import autopsy
from agenteval.config import AgentEvalConfig
from agenteval.discovery import discover
from agenteval.datasets.custom import create_dataset, list_datasets
from agenteval.inject import InjectPolicy, parse_inject
from agenteval.metrics.compare import compare_runs
from agenteval.robustness import parse_robustness
from agenteval.runner.executor import BenchmarkRunner
from agenteval.storage.sqlite import SQLiteStore


def run_server(*, host: str = "127.0.0.1", port: int = 8765, store_path: Path | None = None) -> None:
    store = SQLiteStore(store_path or Path(".agenteval/runs.db"))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            return

        def _json(self, code: int, payload: Any) -> None:
            body = json.dumps(payload, default=str).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._json(204, {})

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            qs = parse_qs(parsed.query)
            try:
                if path == "/health":
                    return self._json(200, {"ok": True, "service": "agenteval"})
                if path == "/discover":
                    root = qs.get("root", [None])[0]
                    return self._json(200, discover(root).to_dict())
                if path == "/config":
                    return self._json(200, AgentEvalConfig.load().model_dump(mode="json"))
                if path == "/datasets":
                    return self._json(200, {"datasets": list_datasets()})
                if path == "/runs":
                    return self._json(200, {"runs": store.list_runs()})
                if path.startswith("/runs/"):
                    run_id = path.split("/", 2)[2]
                    result = store.load_run(run_id)
                    return self._json(200, result.to_dict())
                if path.startswith("/autopsy/"):
                    run_id = path.split("/", 2)[2]
                    report = autopsy(store.load_run(run_id))
                    return self._json(200, report.to_dict())
                return self._json(404, {"error": "not found"})
            except Exception as exc:  # noqa: BLE001
                return self._json(500, {"error": str(exc), "trace": traceback.format_exc()})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            try:
                if path == "/run":
                    return self._json(200, self._run(payload))
                if path == "/compare":
                    left = store.load_run(payload["baseline"])
                    right = store.load_run(payload["candidate"])
                    return self._json(200, compare_runs(left, right).to_dict())
                if path == "/datasets":
                    created = create_dataset(str(payload.get("name") or "custom"))
                    return self._json(200, {"path": str(created), "name": created.name})
                if path == "/init":
                    cfg = AgentEvalConfig.load()
                    found = discover(payload.get("root"))
                    if found.agents and not cfg.agent.entrypoint:
                        top = found.agents[0]
                        cfg.agent.name = top.name
                        cfg.agent.adapter = top.adapter
                        cfg.agent.entrypoint = top.entrypoint
                    target = Path(payload.get("path") or ".agenteval/config.yaml")
                    cfg.save(target)
                    return self._json(200, {"path": str(target), "config": cfg.model_dump(mode="json")})
                return self._json(404, {"error": "not found"})
            except Exception as exc:  # noqa: BLE001
                return self._json(500, {"error": str(exc), "trace": traceback.format_exc()})

        def _run(self, payload: dict[str, Any]) -> dict[str, Any]:
            cfg = AgentEvalConfig.load(payload.get("config"))
            agent = resolve_agent(
                agent=payload.get("agent"),
                adapter=payload.get("adapter") or cfg.agent.adapter,
                config=cfg if not payload.get("agent") else None,
            )
            dataset = payload.get("dataset") or cfg.benchmark.dataset
            trials = int(payload.get("trials") or cfg.benchmark.trials or 1)
            evaluators = payload.get("evaluators") or cfg.benchmark.evaluators
            runner = BenchmarkRunner(evaluators=evaluators, persist=store)
            inject_modes = parse_inject(payload.get("inject") or cfg.benchmark.inject)
            inject_policy = (
                InjectPolicy(
                    modes=inject_modes,
                    rate=float(payload.get("inject_rate") or cfg.benchmark.inject_rate or 1.0),
                )
                if inject_modes
                else None
            )
            robustness = payload.get("robustness")
            if robustness is None:
                robustness = cfg.benchmark.robustness or None
            elif isinstance(robustness, str):
                robustness = parse_robustness(robustness)
            result = asyncio.run(
                runner.run(
                    agent,
                    dataset,
                    trials=trials,
                    inject=inject_policy,
                    robustness=robustness,
                )
            )
            return result.to_dict()

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"AGENTEVAL API listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
