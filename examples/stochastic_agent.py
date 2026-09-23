"""Stochastic reference agent — flips a coin so trials produce variance."""

from __future__ import annotations

import random

from agenteval import Agent, Task


class StochasticAgent(Agent):
    """Returns the expected answer ~70% of the time (seeded per call optional)."""

    name = "stochastic-agent"

    def __init__(self, p_success: float = 0.7, seed: int | None = None) -> None:
        super().__init__(name="stochastic-agent")
        self.p_success = p_success
        self._rng = random.Random(seed)

    async def run(self, task: str) -> str:
        return "wrong"

    async def run_task(self, task: Task):
        if self._rng.random() < self.p_success and task.expected_output is not None:
            return task.expected_output
        return "wrong"


agent = StochasticAgent(p_success=0.7, seed=7)
