from agenteval import Agent, Task, evaluate
from agenteval.analysis import autopsy
from agenteval.metrics.compare import compare_runs
from agenteval.metrics.stats import bootstrap_ci


class AlwaysPass(Agent):
    name = "pass"

    async def run(self, task: str) -> str:
        if "capital" in task.casefold():
            return "Paris"
        return "ok"


class AlwaysFail(Agent):
    name = "fail"

    async def run(self, task: str) -> str:
        return "wrong"


def test_trials_and_bootstrap_ci() -> None:
    results = evaluate(
        agent=AlwaysPass(),
        dataset=[Task(id="a", input="What is the capital of France?", expected_output="Paris")],
        evaluators=["task_success"],
        trials=3,
    )
    assert results.metrics["trials"] == 3
    assert results.metrics["tasks"] == 3
    assert results.metrics["success_rate"] == 1.0
    assert "success_rate_ci95" in results.metrics
    m, low, high = bootstrap_ci([1.0, 1.0, 0.0])
    assert m is not None and low is not None and high is not None
    assert low <= m <= high


def test_compare_detects_regression() -> None:
    good = evaluate(
        agent=AlwaysPass(),
        dataset=[Task(id="a", input="What is the capital of France?", expected_output="Paris")],
        evaluators=["task_success"],
    )
    bad = evaluate(
        agent=AlwaysFail(),
        dataset=[Task(id="a", input="What is the capital of France?", expected_output="Paris")],
        evaluators=["task_success"],
    )
    report = compare_runs(good, bad)
    assert report.regression_detected
    assert "a" in report.regressed_tasks


def test_compare_small_drop_within_threshold() -> None:
    good = evaluate(
        agent=AlwaysPass(),
        dataset=[
            Task(id=f"t{i}", input="What is the capital of France?", expected_output="Paris")
            for i in range(20)
        ],
        evaluators=["task_success"],
    )
    # Identical run — no regression
    same = compare_runs(good, good, regression_threshold=0.03)
    assert not same.regression_detected
    assert same.unchanged_tasks


def test_autopsy_patterns() -> None:
    bad = evaluate(
        agent=AlwaysFail(),
        dataset=[
            Task(
                id="t1",
                input="x",
                expected_output="y",
                tools=["calculator"],
                expected_trajectory=["calculator"],
                capabilities=["tool_selection"],
            )
        ],
        evaluators=["task_success", "tool_accuracy"],
    )
    report = autopsy(bad)
    assert report.total_failures == 1
    assert report.cases[0].failure_category in {
        "tool_selection_failure",
        "other",
    }
