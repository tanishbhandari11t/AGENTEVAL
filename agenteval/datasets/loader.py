"""Load tasks from JSON, JSONL, or a named benchmark split."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agenteval.core.task import Task
from agenteval.datasets.schema import Dataset

PACKAGE_DATASETS = Path(__file__).resolve().parent / "builtin"
BUNDLED_DATASETS = Path(__file__).resolve().parent / "bundled"
REPO_DATASETS = Path(__file__).resolve().parents[2] / "datasets"

BENCHMARK_ALIASES = {
    "agenteval-100": "agenteval_100",
    "agenteval_100": "agenteval_100",
    "ae100": "agenteval_100",
}

SPLIT_NAMES = ("tool_use", "rag", "coding", "data_analysis", "multi_step")


def _search_roots() -> list[Path]:
    cwd = Path.cwd()
    return [
        PACKAGE_DATASETS,
        BUNDLED_DATASETS,
        REPO_DATASETS,
        cwd / "datasets",
        cwd / ".agenteval" / "datasets",
    ]


def resolve_dataset_path(name_or_path: str) -> Path:
    candidate = Path(name_or_path)
    if candidate.is_file():
        return candidate
    if candidate.is_dir():
        for filename in ("tasks.jsonl", "tasks.json"):
            nested = candidate / filename
            if nested.is_file():
                return nested
        if (candidate / "manifest.json").is_file():
            return candidate

    stem = BENCHMARK_ALIASES.get(name_or_path, name_or_path.replace("-", "_"))
    search_names = [stem, name_or_path, stem.replace("_", "-")]

    for root in _search_roots():
        for name in search_names:
            directory = root / name
            if directory.is_dir():
                for filename in ("tasks.jsonl", "tasks.json"):
                    nested = directory / filename
                    if nested.is_file():
                        return nested
                if (directory / "manifest.json").is_file():
                    return directory
            if name in SPLIT_NAMES:
                split = root / "agenteval_100" / name / "tasks.json"
                if split.is_file():
                    return split
            custom_dir = root / name
            if custom_dir.is_dir():
                for filename in ("tasks.jsonl", "tasks.json"):
                    custom_file = custom_dir / filename
                    if custom_file.is_file():
                        return custom_file
            for filename in (
                f"{name}.json",
                f"{name}.jsonl",
                Path(name) / "tasks.json",
                Path(name) / "tasks.jsonl",
            ):
                path = root / filename
                if path.is_file():
                    return path
    raise FileNotFoundError(
        f"Dataset {name_or_path!r} not found. Looked in {', '.join(str(p) for p in _search_roots())}."
    )


def _tasks_from_raw(raw: Any) -> list[Task]:
    if isinstance(raw, list):
        return [Task.from_dict(item) for item in raw]
    if isinstance(raw, dict):
        items = raw.get("tasks", raw.get("items", []))
        return [Task.from_dict(item) for item in items]
    raise TypeError("Dataset file must contain a list of tasks or an object with a 'tasks' field.")


def _load_json(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return json.loads(text)


def _load_benchmark_dir(path: Path) -> Dataset:
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    tasks_file = manifest.get("tasks_file")
    if tasks_file:
        task_path = path / str(tasks_file)
        raw = _load_json(task_path)
        return _parse_payload(
            raw if isinstance(raw, dict) else {"name": manifest.get("name", path.name), "tasks": raw, "version": manifest.get("version", "0.1")},
            default_name=manifest.get("name", path.name),
            version=str(manifest.get("version", "0.1")),
        )
    splits = manifest.get("splits")
    if not splits:
        for filename in ("tasks.jsonl", "tasks.json"):
            task_path = path / filename
            if task_path.is_file():
                raw = _load_json(task_path)
                return _parse_payload(
                    raw,
                    default_name=manifest.get("name", path.name),
                    version=str(manifest.get("version", "0.1")),
                )
        splits = SPLIT_NAMES
    tasks: list[Task] = []
    for split in splits:
        split_path = path / split / "tasks.json"
        if not split_path.is_file():
            raise FileNotFoundError(f"Benchmark split missing: {split_path}")
        tasks.extend(_tasks_from_raw(_load_json(split_path)))
    return Dataset(
        name=manifest.get("name", path.name),
        description=manifest.get("description", ""),
        version=str(manifest.get("version", "1.0.0")),
        tasks=tasks,
    )


def _parse_payload(raw: Any, *, default_name: str, version: str = "0.1") -> Dataset:
    if isinstance(raw, list):
        return Dataset(name=default_name, version=version, tasks=_tasks_from_raw(raw))
    if isinstance(raw, dict):
        return Dataset(
            name=raw.get("name", default_name),
            description=raw.get("description", ""),
            version=str(raw.get("version", version)),
            tasks=_tasks_from_raw(raw),
        )
    raise TypeError("Dataset file must contain a list of tasks or an object with a 'tasks' field.")


def load_dataset(source: str | Path | list[Task] | list[dict[str, Any]] | Dataset) -> Dataset:
    if isinstance(source, Dataset):
        return source
    if isinstance(source, list):
        tasks = [item if isinstance(item, Task) else Task.from_dict(item) for item in source]
        return Dataset(name="inline", tasks=tasks)
    path = resolve_dataset_path(str(source))
    if path.is_dir():
        return _load_benchmark_dir(path)
    raw = _load_json(path)
    parent_manifest = path.parent.parent / "manifest.json"
    version = "0.1"
    name = path.stem
    if path.name == "tasks.json" and parent_manifest.is_file():
        manifest = json.loads(parent_manifest.read_text(encoding="utf-8"))
        version = str(manifest.get("version", version))
        name = path.parent.name
    return _parse_payload(raw, default_name=name, version=version)


def benchmark_root() -> Path:
    """Directory that holds AgentEval-100 assets (docs, CSVs, fixtures)."""
    for root in _search_roots():
        candidate = root / "agenteval_100"
        if candidate.is_dir():
            return candidate
        nested = root / "agenteval_100"
        if nested.is_dir():
            return nested
    raise FileNotFoundError("AgentEval-100 assets not found.")
