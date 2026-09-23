from agenteval import Agent, Task, evaluate, trace_tool


@trace_tool
def calculator(expression: str) -> str:
    return str(eval(expression))  # noqa: S307 — test-only arithmetic


class MathAgent(Agent):
    name = "math-agent"

    async def run(self, task: str) -> str:
        if "17 * 24" in task:
            return calculator("17 * 24")
        if "capital" in task.casefold():
            return "Paris"
        return "no"


def test_evaluate_end_to_end() -> None:
    results = evaluate(
        agent=MathAgent(),
        dataset=[
            Task(id="qa", input="What is the capital of France?", expected_output="Paris"),
            Task(
                id="math",
                input="What is 17 * 24?",
                expected_output="408",
                tools=["calculator"],
                expected_trajectory=["calculator"],
            ),
        ],
        evaluators=["task_success", "tool_accuracy", "trajectory", "latency", "cost"],
    )
    assert results.metrics["tasks"] == 2
    assert results.metrics["success_rate"] == 1.0
    assert results.metrics["tool_accuracy"] == 1.0
    text = str(results)
    assert "AGENTEVAL" in text
    assert "Success rate" in text
    assert "100.0%" in text


def test_evaluate_records_failure() -> None:
    results = evaluate(
        agent=MathAgent(),
        dataset=[Task(id="bad", input="Who is the president?", expected_output="n/a")],
        evaluators=["task_success"],
    )
    assert results.success_count == 0
    assert results.tasks[0].evaluations[0].passed is False
