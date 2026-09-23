from agenteval.datasets.loader import load_dataset


def test_load_builtin_sample() -> None:
    dataset = load_dataset("sample")
    assert dataset.name == "sample"
    assert len(dataset.tasks) >= 5
    assert dataset.tasks[0].id == "qa_001"
