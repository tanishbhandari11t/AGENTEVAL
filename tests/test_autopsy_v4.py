"""Failure autopsy observed vs inference separation."""

from __future__ import annotations

from agenteval import Agent, Task, evaluate
from agenteval.analysis import autopsy


class BoomAgent(Agent):
    name = "boom"

    async def run(self, task: str):
        raise RuntimeError("tool exploded")


class SilentFailAgent(Agent):
    name = "silent"

    async def run(self, task: str) -> str:
        return "nope"


def test_autopsy_error_recovery_has_observed_and_inference() -> None:
    result = evaluate(
        agent=BoomAgent(),
        dataset=[Task(id="e1", input="x", expected_output="y", capabilities=["error_recovery"])],
        evaluators=["task_success"],
    )
    report = autopsy(result)
    assert report.total_failures == 1
    case = report.cases[0]
    assert case.failure_category == "error_recovery_failure"
    assert case.observed
    assert case.evidence
    assert "Likely" in case.inference
    assert "proven" not in case.inference.casefold()
    assert "inferred" in report.note.casefold() or "likely" in report.note.casefold()


def test_autopsy_answer_mismatch() -> None:
    result = evaluate(
        agent=SilentFailAgent(),
        dataset=[Task(id="a1", input="capital?", expected_output="Paris")],
        evaluators=["task_success"],
    )
    report = autopsy(result)
    assert report.cases[0].failure_category == "answer_mismatch"
    assert report.cases[0].confidence <= 1.0


def test_autopsy_tool_selection() -> None:
    result = evaluate(
        agent=SilentFailAgent(),
        dataset=[
            Task(
                id="t1",
                input="calc",
                expected_output="1",
                tools=["calculator"],
                expected_trajectory=["calculator"],
                capabilities=["tool_selection"],
            )
        ],
        evaluators=["task_success", "tool_accuracy"],
    )
    report = autopsy(result)
    assert report.cases[0].failure_category in {"tool_selection_failure", "answer_mismatch"}
