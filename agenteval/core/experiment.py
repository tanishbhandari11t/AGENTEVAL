"""Experiment metadata for reproducible runs."""

from __future__ import annotations

import os
import platform
import subprocess
from typing import Any

from pydantic import BaseModel, Field

from agenteval._version import __version__


def git_commit() -> str | None:
    try:
        output = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return output.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def collect_environment() -> dict[str, Any]:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "evaluator_version": __version__,
        "git_commit": git_commit(),
        "cwd": os.getcwd(),
    }


class ExperimentMeta(BaseModel):
    """First-class experiment record fields attached to every run."""

    run_id: str | None = None
    git_commit: str | None = None
    agent_name: str | None = None
    adapter: str | None = None
    model: str | None = None
    model_version: str | None = None
    dataset: str | None = None
    dataset_version: str | None = None
    evaluator_version: str = __version__
    trials: int = 1
    config: dict[str, Any] = Field(default_factory=dict)
    environment: dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def build_experiment_meta(
    *,
    run_id: str,
    agent_name: str,
    dataset: str,
    dataset_version: str | None,
    trials: int,
    adapter: str | None = None,
    model: str | None = None,
    config: dict[str, Any] | None = None,
) -> ExperimentMeta:
    env = collect_environment()
    return ExperimentMeta(
        run_id=run_id,
        git_commit=env.get("git_commit"),
        agent_name=agent_name,
        adapter=adapter,
        model=model,
        dataset=dataset,
        dataset_version=dataset_version,
        evaluator_version=__version__,
        trials=trials,
        config=config or {},
        environment=env,
    )
