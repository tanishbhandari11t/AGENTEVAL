from agenteval.adapters.http import HttpAdapter, _dig, _render
from agenteval.evaluators.llm_judge import JudgeCalibration, LLMJudgeEvaluator
from agenteval import Task, Trace


def test_http_template_render() -> None:
    payload = _render({"task": "{{task}}", "n": 1}, "hello")
    assert payload == {"task": "hello", "n": 1}
    assert _dig({"answer": {"text": "x"}}, "answer.text") == "x"


def test_llm_judge_offline() -> None:
    task = Task(id="j", input="capital?", expected_output="Paris")
    trace = Trace(agent_name="t", task_id="j")
    result = LLMJudgeEvaluator().evaluate(task, trace, "Paris")
    assert result.passed
    assert result.metadata["mode"] == "offline"


def test_judge_calibration() -> None:
    cal = JudgeCalibration()
    cal.add(1.0, 0.9)
    cal.add(0.4, 0.8)
    summary = cal.summary()
    assert summary["n"] == 2
    assert summary["mae"] is not None
