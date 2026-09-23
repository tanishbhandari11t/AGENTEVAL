"""Adversarial / edge-case evaluator coverage for v0.4."""

from __future__ import annotations

from agenteval import Task, Trace
from agenteval.core.trace import StepType
from agenteval.evaluators.cost import CostEvaluator
from agenteval.evaluators.groundedness import GroundednessEvaluator
from agenteval.evaluators.hallucination import HallucinationEvaluator
from agenteval.evaluators.latency import LatencyEvaluator
from agenteval.evaluators.task_success import TaskSuccessEvaluator
from agenteval.evaluators.tool_accuracy import ToolAccuracyEvaluator
from agenteval.evaluators.trajectory import TrajectoryEvaluator


def _trace(*tool_names: str, error: bool = False, tokens: int = 0) -> Trace:
    trace = Trace(agent_name="t", task_id="x")
    for name in tool_names:
        trace.record(StepType.TOOL_CALL, name=name, input={})
        if error:
            trace.record(StepType.ERROR, name=name, error="boom")
        else:
            trace.record(StepType.TOOL_RESULT, name=name, output={"ok": True})
    if tokens:
        trace.record(
            StepType.LLM_CALL,
            name="model",
            input_tokens=tokens // 2,
            output_tokens=tokens // 2,
            tokens=tokens,
            model="gpt-4o-mini",
        )
    trace.finish(final_answer="done")
    return trace


def test_correct_and_wrong_and_empty_answer() -> None:
    task = Task(id="a", input="q", expected_output="Paris")
    ev = TaskSuccessEvaluator()
    assert ev.evaluate(task, _trace(), "Paris").passed
    assert not ev.evaluate(task, _trace(), "London").passed
    assert not ev.evaluate(task, _trace(), "").passed
    assert not ev.evaluate(task, _trace(), None).passed


def test_partial_contains_answer() -> None:
    task = Task(id="a", input="q", expected_output="Paris", match_mode="contains")
    assert TaskSuccessEvaluator().evaluate(task, _trace(), "The capital is Paris.").passed


def test_wrong_tool_and_missing_tool() -> None:
    task = Task(id="t", input="x", tools=["calculator"], expected_trajectory=["calculator"])
    wrong = ToolAccuracyEvaluator().evaluate(task, _trace("weather"), None)
    assert not wrong.passed
    assert "calculator" in wrong.metadata["missing"]
    missing = ToolAccuracyEvaluator().evaluate(task, _trace(), None)
    assert not missing.passed


def test_tool_error_lowers_success_rate() -> None:
    task = Task(id="t", input="x", tools=["calculator"], expected_trajectory=["calculator"])
    result = ToolAccuracyEvaluator().evaluate(task, _trace("calculator", error=True), None)
    assert result.metadata["tool_success_rate"] < 1.0


def test_redundant_trajectory() -> None:
    task = Task(
        id="t",
        input="x",
        tools=["a", "b"],
        expected_trajectory=["a", "b"],
    )
    trace = _trace("a", "a", "a", "b")
    result = TrajectoryEvaluator().evaluate(task, trace, None)
    assert result.metadata["redundant_actions"] >= 2


def test_groundedness_missing_and_present() -> None:
    task = Task(id="r", input="q", required_evidence=["refund_policy.md"], expected_output="30")
    miss = GroundednessEvaluator().evaluate(task, _trace(), "30")
    assert not miss.passed
    hit_trace = _trace("retrieve")
    hit_trace.steps[0].input = {"query": "refund"}
    hit_trace.steps[1].output = {"document": "refund_policy.md"}
    # Also put in answer
    ok = GroundednessEvaluator().evaluate(task, hit_trace, "30 (refund_policy.md)")
    assert ok.passed


def test_hallucination_contradiction() -> None:
    task = Task(id="h", input="when?", expected_output="2024", evidence="Launched in 2024.")
    bad = HallucinationEvaluator().evaluate(task, _trace(), "Launched in 2023.")
    assert bad.metadata["contradiction_rate"] == 1.0
    assert not bad.passed


def test_cost_unavailable_without_tokens() -> None:
    task = Task(id="c", input="q")
    result = CostEvaluator().evaluate(task, _trace(), "x")
    assert result.metadata["available"] is False
    assert "unavailable" in result.explanation.casefold()


def test_cost_available_with_tokens() -> None:
    task = Task(id="c", input="q")
    result = CostEvaluator().evaluate(task, _trace(tokens=100), "x")
    assert result.metadata["available"] is True
    assert result.metadata["estimated_cost"] is not None
    assert result.metadata["estimated_cost"] > 0


def test_latency_budget() -> None:
    task = Task(id="l", input="q", metadata={"latency_budget_ms": 1})
    trace = _trace()
    trace.latency_ms = 5000
    result = LatencyEvaluator().evaluate(task, trace, "x")
    assert not result.passed
