from agenteval import Task, Trace
from agenteval.core.trace import StepType
from agenteval.evaluators.hallucination import HallucinationEvaluator
from agenteval.evaluators.task_success import TaskSuccessEvaluator
from agenteval.evaluators.tool_accuracy import ToolAccuracyEvaluator
from agenteval.evaluators.trajectory import TrajectoryEvaluator


def _trace_with_tools(*names: str) -> Trace:
    trace = Trace(agent_name="demo", task_id="t")
    for name in names:
        trace.record(StepType.TOOL_CALL, name=name, input={})
        trace.record(StepType.TOOL_RESULT, name=name, output={"ok": True})
    trace.finish(final_answer="done")
    return trace


def test_numeric_and_list_match() -> None:
    task = Task(id="n", input="avg", expected_output=18)
    assert TaskSuccessEvaluator().evaluate(task, _trace_with_tools(), "18").passed
    listed = Task(id="l", input="top", expected_output=["Gadget", "Widget"], match_mode="list")
    assert TaskSuccessEvaluator().evaluate(listed, _trace_with_tools(), ["Gadget", "Widget"]).passed


def test_exact_match_success() -> None:
    task = Task(id="q", input="capital?", expected_output="Paris")
    result = TaskSuccessEvaluator().evaluate(task, _trace_with_tools(), "Paris")
    assert result.passed
    assert result.score == 1.0


def test_contains_match() -> None:
    task = Task(id="q", input="capital?", expected_output="Paris", match_mode="contains")
    result = TaskSuccessEvaluator().evaluate(task, _trace_with_tools(), "The capital is Paris.")
    assert result.passed


def test_tool_accuracy_partial() -> None:
    task = Task(
        id="t",
        input="fix it",
        tools=["search_code", "read_file", "run_tests"],
    )
    trace = _trace_with_tools("search_code", "search_code", "random_tool")
    result = ToolAccuracyEvaluator().evaluate(task, trace, None)
    assert result.metadata["correct"] == ["search_code"]
    assert "read_file" in result.metadata["missing"]
    assert result.score < 1.0


def test_trajectory_allows_extra_steps() -> None:
    task = Task(
        id="t",
        input="fix it",
        tools=["search", "read", "edit", "test"],
        expected_trajectory=["search", "read", "edit", "test"],
    )
    trace = _trace_with_tools("search", "search", "search", "read", "random_api", "edit", "test")
    result = TrajectoryEvaluator().evaluate(task, trace, None)
    assert result.metadata["goal_completion"] == 1.0
    assert result.metadata["redundant_actions"] == 2
    assert result.score > 0.5


def test_hallucination_detects_year_contradiction() -> None:
    task = Task(
        id="r",
        input="When did it launch?",
        expected_output="2024",
        evidence="The product launched in 2024.",
    )
    result = HallucinationEvaluator().evaluate(task, _trace_with_tools(), "The product launched in 2023.")
    assert result.metadata["contradiction_rate"] == 1.0
    assert result.passed is False
