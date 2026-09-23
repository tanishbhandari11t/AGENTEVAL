from agenteval import Category, Difficulty, MatchMode, Task


def test_task_from_dict_aliases() -> None:
    task = Task.from_dict(
        {
            "id": "t1",
            "description": "Find the capital of France.",
            "expected": "Paris",
            "evaluation": {"type": "contains"},
        }
    )
    assert task.input == "Find the capital of France."
    assert task.expected_output == "Paris"
    assert task.match_mode is MatchMode.CONTAINS


def test_task_defaults() -> None:
    task = Task(id="t2", input="hello")
    assert task.tools == []
    assert task.expected_trajectory == []
    assert task.match_mode is MatchMode.EXACT


def test_benchmark_fields_and_expected_tools() -> None:
    task = Task.from_dict(
        {
            "id": "tool_001",
            "category": "tool_use",
            "difficulty": "easy",
            "capabilities": ["tool_selection"],
            "question": "Calculate the average of 12, 18 and 24.",
            "available_tools": ["calculator", "weather"],
            "expected_tools": ["calculator"],
            "expected_answer": 18,
        }
    )
    assert task.category is Category.TOOL_USE
    assert task.difficulty is Difficulty.EASY
    assert task.available_tools == ["calculator", "weather"]
    assert task.tools == ["calculator"]
    assert task.expected_trajectory == ["calculator"]
    assert task.expected_output == 18


def test_unknown_metadata_category_is_ignored() -> None:
    task = Task(id="x", input="q", metadata={"category": "general_qa", "difficulty": "easy"})
    assert task.category is None
    assert task.difficulty is Difficulty.EASY
