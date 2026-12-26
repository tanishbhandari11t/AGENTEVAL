from pathlib import Path

from agenteval.adapters.mcp import McpAdapter
from agenteval.datasets.custom import create_dataset, list_datasets
from agenteval.datasets.loader import load_dataset
from agenteval.inject import InjectPolicy
from agenteval import evaluate
from examples.simple_agent import agent as simple_agent


def test_custom_dataset_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    path = create_dataset("team-eval")
    loaded = load_dataset("team-eval")
    assert path.is_dir()
    assert len(loaded.tasks) == 2
    names = {row["name"] for row in list_datasets(tmp_path)}
    assert "team-eval" in names
    assert "sample" in names


def test_fault_injection_records_tool_errors() -> None:
    result = evaluate(
        agent=simple_agent,
        dataset="sample",
        evaluators=["task_success", "tool_accuracy"],
        inject=InjectPolicy(modes=["error"], rate=1.0),
    )
    injection = result.metrics.get("injection") or {}
    assert injection.get("injected", 0) >= 1
    errors = [
        step
        for task in result.tasks
        for step in task.trace.steps
        if step.error and "injected tool error" in (step.error or "")
    ]
    assert errors


def test_robustness_expands_and_reports_drop() -> None:
    result = evaluate(
        agent=simple_agent,
        dataset="sample",
        evaluators=["task_success"],
        robustness=["paraphrase"],
    )
    assert result.metrics["tasks"] == 10  # 5 original + 5 paraphrased
    assert "robustness_drop" in result.metrics
    kinds = {(item.metadata or {}).get("robustness") for item in result.tasks}
    assert "original" in kinds
    assert "paraphrase" in kinds


def test_mcp_adapter_sample() -> None:
    root = Path(__file__).resolve().parents[1]
    adapter = McpAdapter([__import__("sys").executable, str(root / "examples" / "mcp_agent.py")])
    try:
        result = evaluate(
            agent=adapter,
            dataset=[
                {
                    "id": "qa_001",
                    "input": "What is the capital of France?",
                    "expected_output": "Paris",
                    "match_mode": "contains",
                }
            ],
            evaluators=["task_success"],
        )
    finally:
        adapter.close()
    assert result.metrics["success_rate"] == 1.0
