from collections import Counter

from agenteval import evaluate
from agenteval.datasets.loader import load_dataset
from examples.gold_agent import GoldAgent


def test_agenteval_100_shape() -> None:
    dataset = load_dataset("agenteval-100")
    assert dataset.name == "agenteval-100"
    assert dataset.version == "1.0.0"
    assert len(dataset.tasks) == 100
    assert len({task.id for task in dataset.tasks}) == 100

    by_category = Counter(task.category.value for task in dataset.tasks if task.category)
    assert by_category == {
        "tool_use": 20,
        "rag": 20,
        "coding": 20,
        "data_analysis": 20,
        "multi_step": 20,
    }

    for category in by_category:
        split = [task for task in dataset.tasks if task.category and task.category.value == category]
        difficulty = Counter(task.difficulty.value for task in split if task.difficulty)
        assert difficulty == {"easy": 5, "medium": 5, "hard": 5, "adversarial": 5}, category
        assert all(task.capabilities for task in split)


def test_split_loaders() -> None:
    assert len(load_dataset("tool_use").tasks) == 20
    assert len(load_dataset("rag").tasks) == 20
    assert len(load_dataset("coding").tasks) == 20


def test_gold_agent_solves_benchmark() -> None:
    results = evaluate(
        agent=GoldAgent(),
        dataset="agenteval-100",
        evaluators=["task_success", "tool_accuracy", "trajectory", "groundedness"],
    )
    assert results.metrics["tasks"] == 100
    assert results.metrics["success_rate"] == 1.0
    assert results.metrics["by_category"]["coding"]["success_rate"] == 1.0
    assert results.metrics["groundedness"] == 1.0


def test_sales_q3_top3_matches_csv() -> None:
    import csv
    from pathlib import Path

    path = Path("datasets/agenteval_100/data_analysis/data/sales.csv")
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    revenue: dict[str, float] = {}
    for row in rows:
        month = int(row["date"].split("-")[1])
        if month in {7, 8, 9}:
            revenue[row["product"]] = revenue.get(row["product"], 0) + float(row["quantity"]) * float(row["unit_price"])
    ranking = [name for name, _ in sorted(revenue.items(), key=lambda item: item[1], reverse=True)]
    assert ranking[:3] == ["Gadget", "Widget", "Gizmo"]
    assert sum(float(r["quantity"]) * float(r["unit_price"]) for r in rows) == 2455
