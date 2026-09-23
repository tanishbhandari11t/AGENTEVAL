"""Persistence, HTTP adapter helpers, storage roundtrip."""

from __future__ import annotations

from pathlib import Path

from agenteval import Agent, Task, evaluate
from agenteval.adapters.http import HttpAdapter
from agenteval.storage.sqlite import SQLiteStore


class Tiny(Agent):
    name = "tiny"

    async def run(self, task: str) -> str:
        return "Paris"


def test_sqlite_roundtrip(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runs.db")
    result = evaluate(
        agent=Tiny(),
        dataset=[Task(id="q", input="capital of France?", expected_output="Paris")],
        evaluators=["task_success"],
        store=str(tmp_path / "runs.db"),
    )
    loaded = store.load_run(result.run_id)
    assert loaded.run_id == result.run_id
    assert loaded.metrics["success_rate"] == 1.0
    assert loaded.experiment.get("agent_name") == "tiny"
    rows = store.list_runs()
    assert any(r["run_id"] == result.run_id for r in rows)


def test_http_adapter_construction() -> None:
    agent = HttpAdapter("http://127.0.0.1:8787/run", name="http-agent")
    assert agent.name == "http-agent"
    assert agent.url.endswith("/run")
