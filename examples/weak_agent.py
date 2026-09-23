"""Weak reference agent — intentionally fails most AgentEval-100 tasks.

Used to prove the benchmark differentiates agents (gold >> weak).
"""

from __future__ import annotations

from agenteval import Agent, Task


class WeakAgent(Agent):
    name = "weak-agent"

    async def run(self, task: str) -> str:
        return "I don't know"

    async def run_task(self, task: Task) -> str:
        # Wrong tools on purpose when tools are expected
        return "42"


agent = WeakAgent()
