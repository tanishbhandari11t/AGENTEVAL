"""Deterministic demo agent — no API keys required.

Run from the repository root:

    agenteval run --agent examples.simple_agent:agent --dataset sample
"""

from __future__ import annotations

import ast
import operator
import re

from agenteval import Agent, evaluate, trace_tool

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNOPS:
        return _UNOPS[type(node.op)](_eval_node(node.operand))
    raise ValueError("unsupported expression")


@trace_tool
def calculator(expression: str) -> str:
    tree = ast.parse(expression, mode="eval")
    value = _eval_node(tree)
    if float(value).is_integer():
        return str(int(value))
    return str(value)


class DemoAgent(Agent):
    """Tiny agent that answers a few QA items and uses a calculator tool."""

    name = "demo-agent"

    _FACTS = {
        "capital of france": "Paris",
        "largest planet": "Jupiter",
        "product launch": "2024",
        "when did the product": "2024",
    }

    async def run(self, task: str) -> str:
        expression = _extract_math(task)
        if expression is not None:
            return calculator(expression)
        lowered = task.casefold()
        for key, value in self._FACTS.items():
            if key in lowered:
                return value
        return "I don't know"


def _extract_math(text: str) -> str | None:
    if not re.search(r"\d", text):
        return None
    cleaned = text.replace("What is", "").replace("Compute", "").replace("?", "")
    cleaned = cleaned.replace("×", "*").replace("÷", "/")
    cleaned = re.sub(r"[^0-9+\-*/().\s]", "", cleaned).strip()
    if not cleaned or not re.search(r"[+\-*/]", cleaned):
        return None
    return cleaned


agent = DemoAgent()


if __name__ == "__main__":
    results = evaluate(
        agent=agent,
        dataset="sample",
        evaluators=[
            "task_success",
            "tool_accuracy",
            "trajectory",
            "hallucination",
            "latency",
            "cost",
        ],
    )
    print(results)
