"""Input perturbations for robustness evaluation."""

from __future__ import annotations

from collections.abc import Callable

from agenteval.core.task import Task
from agenteval.datasets.schema import Dataset

PERTURBATIONS: dict[str, Callable[[str], str]] = {
    "paraphrase": lambda text: f"Please answer the following request. {text}",
    "noise": lambda text: f"{text} Unrelated note: Lisbon weather is mild today.",
    "case": lambda text: text.swapcase(),
}

ROBUSTNESS_KINDS = tuple(PERTURBATIONS)


def parse_robustness(value: str | list[str] | bool | None) -> list[str]:
    if value is True:
        return list(ROBUSTNESS_KINDS)
    if not value:
        return []
    parts = value if isinstance(value, list) else str(value).replace(" ", "").split(",")
    kinds: list[str] = []
    for part in parts:
        name = part.strip().casefold()
        if not name or name in {"1", "true", "yes", "all"}:
            return list(ROBUSTNESS_KINDS)
        if name not in PERTURBATIONS:
            known = ", ".join(ROBUSTNESS_KINDS)
            raise ValueError(f"Unknown robustness kind {name!r}. Known: {known}")
        if name not in kinds:
            kinds.append(name)
    return kinds


def expand_robustness(dataset: Dataset, kinds: list[str]) -> Dataset:
    if not kinds:
        return dataset
    tasks: list[Task] = []
    for task in dataset.tasks:
        original = task.model_copy(deep=True)
        original.metadata = {**original.metadata, "robustness": "original"}
        tasks.append(original)
        for kind in kinds:
            clone = task.model_copy(deep=True)
            clone.id = f"{task.id}__{kind}"
            clone.input = PERTURBATIONS[kind](task.input)
            clone.metadata = {
                **clone.metadata,
                "robustness": kind,
                "source_task": task.id,
            }
            tasks.append(clone)
    return Dataset(
        name=f"{dataset.name}+robustness",
        description=dataset.description,
        version=dataset.version,
        tasks=tasks,
    )


def robustness_metrics(tasks: list) -> dict[str, float | None]:
    original = [item for item in tasks if (item.metadata or {}).get("robustness") == "original"]
    perturbed = [
        item
        for item in tasks
        if (item.metadata or {}).get("robustness") not in {None, "original"}
    ]
    if not original or not perturbed:
        return {}
    orig_rate = sum(1 for item in original if item.success) / len(original)
    pert_rate = sum(1 for item in perturbed if item.success) / len(perturbed)
    by_kind: dict[str, list] = {}
    for item in perturbed:
        kind = str((item.metadata or {}).get("robustness"))
        by_kind.setdefault(kind, []).append(item)
    kind_rates = {
        kind: (sum(1 for item in items if item.success) / len(items) if items else 0.0)
        for kind, items in by_kind.items()
    }
    return {
        "robustness_original_success": orig_rate,
        "robustness_perturbed_success": pert_rate,
        "robustness_drop": orig_rate - pert_rate,
        "robustness_by_kind": kind_rates,
    }
