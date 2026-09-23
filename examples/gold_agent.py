"""Validity harness — not a competing agent.

Calls the expected tools, then returns the gold answer. Used to prove
AgentEval-100 is solvable through the environment and that evaluators
score a correct trajectory as a pass.
"""

from __future__ import annotations

from agenteval import Agent, Task
from agenteval.benchmark.env import call_tool


class GoldAgent(Agent):
    name = "gold-agent"

    async def run(self, task: str):
        raise RuntimeError("GoldAgent expects evaluate() to call run_task(Task).")

    async def run_task(self, task: Task):
        for name in task.expected_trajectory or task.tools:
            try:
                if name == "retrieve":
                    query = " ".join(task.required_evidence) or task.input
                    call_tool("retrieve", query=query)
                elif name == "query_csv" and task.assets:
                    call_tool("query_csv", path=task.assets[0])
                else:
                    call_tool(name)
            except Exception:
                continue
        return task.expected_output


agent = GoldAgent()
