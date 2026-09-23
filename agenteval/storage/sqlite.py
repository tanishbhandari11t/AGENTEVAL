"""JSON + SQLite run store for experiments and the IDE."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from agenteval.core.result import RunResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    agent_name TEXT NOT NULL,
    dataset TEXT NOT NULL,
    started_at TEXT,
    ended_at TEXT,
    status TEXT,
    metrics_json TEXT NOT NULL,
    result_path TEXT
);

CREATE TABLE IF NOT EXISTS traces (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    status TEXT,
    latency_ms REAL,
    tokens INTEGER,
    cost REAL,
    final_answer TEXT,
    FOREIGN KEY (run_id) REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS trace_steps (
    id TEXT PRIMARY KEY,
    trace_id TEXT NOT NULL,
    type TEXT NOT NULL,
    name TEXT,
    input_json TEXT,
    output_json TEXT,
    latency_ms REAL,
    tokens INTEGER,
    FOREIGN KEY (trace_id) REFERENCES traces(id)
);

CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL,
    evaluator TEXT NOT NULL,
    score REAL,
    passed INTEGER,
    explanation TEXT,
    metadata_json TEXT,
    FOREIGN KEY (trace_id) REFERENCES traces(id)
);
"""


class SQLiteStore:
    def __init__(self, path: str | Path = ".agenteval/runs.db") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.results_dir = self.path.parent / "results"
        self.results_dir.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)
            cols = {row[1] for row in conn.execute("PRAGMA table_info(runs)")}
            if "result_path" not in cols:
                conn.execute("ALTER TABLE runs ADD COLUMN result_path TEXT")
                conn.commit()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def result_path_for(self, run_id: str) -> Path:
        return self.results_dir / f"{run_id}.json"

    def save_run(self, result: RunResult) -> Path:
        out = self.result_path_for(result.run_id)
        out.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO runs
                    (id, agent_name, dataset, started_at, ended_at, status, metrics_json, result_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.run_id,
                    result.agent_name,
                    result.dataset,
                    result.started_at.isoformat() if result.started_at else None,
                    result.ended_at.isoformat() if result.ended_at else None,
                    "completed",
                    json.dumps(result.metrics, default=str),
                    str(out),
                ),
            )
            for task in result.tasks:
                trace = task.trace
                conn.execute(
                    """
                    INSERT OR REPLACE INTO traces
                        (id, run_id, task_id, status, latency_ms, tokens, cost, final_answer)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        trace.trace_id,
                        result.run_id,
                        task.task_id,
                        task.status,
                        trace.latency_ms,
                        trace.total_tokens,
                        trace.estimated_cost,
                        json.dumps(task.output, default=str),
                    ),
                )
                for step in trace.steps:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO trace_steps
                            (id, trace_id, type, name, input_json, output_json, latency_ms, tokens)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            step.step_id,
                            trace.trace_id,
                            step.type.value,
                            step.name,
                            json.dumps(step.input, default=str),
                            json.dumps(step.output, default=str),
                            step.latency_ms,
                            step.tokens,
                        ),
                    )
                for evaluation in task.evaluations:
                    conn.execute(
                        """
                        INSERT INTO evaluations
                            (trace_id, evaluator, score, passed, explanation, metadata_json)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            trace.trace_id,
                            evaluation.evaluator,
                            evaluation.score,
                            int(evaluation.passed),
                            evaluation.explanation,
                            json.dumps(evaluation.metadata, default=str),
                        ),
                    )
            conn.commit()
        return out

    def load_run(self, run_id_or_path: str) -> RunResult:
        path = Path(run_id_or_path).expanduser()
        if not path.is_absolute():
            path = Path.cwd() / path
        if path.is_file():
            return RunResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
        # Also accept bare relative strings (Windows-friendly)
        alt = Path(run_id_or_path)
        if alt.is_file():
            return RunResult.model_validate(json.loads(alt.read_text(encoding="utf-8")))
        candidate = self.result_path_for(run_id_or_path)
        if candidate.is_file():
            return RunResult.model_validate(json.loads(candidate.read_text(encoding="utf-8")))
        with self._connect() as conn:
            row = conn.execute("SELECT result_path FROM runs WHERE id = ?", (run_id_or_path,)).fetchone()
        if row and row["result_path"] and Path(row["result_path"]).is_file():
            return RunResult.model_validate(json.loads(Path(row["result_path"]).read_text(encoding="utf-8")))
        raise FileNotFoundError(f"Run not found: {run_id_or_path}")

    def list_runs(self, limit: int = 50) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, agent_name, dataset, started_at, ended_at, metrics_json, result_path
                FROM runs ORDER BY started_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        out = []
        for row in rows:
            metrics = json.loads(row["metrics_json"] or "{}")
            out.append(
                {
                    "run_id": row["id"],
                    "agent_name": row["agent_name"],
                    "dataset": row["dataset"],
                    "started_at": row["started_at"],
                    "ended_at": row["ended_at"],
                    "success_rate": metrics.get("success_rate"),
                    "result_path": row["result_path"],
                }
            )
        return out
