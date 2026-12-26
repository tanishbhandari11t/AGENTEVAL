"""Scaffold and discover user-owned evaluation datasets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agenteval.datasets.loader import load_dataset

TEMPLATE_TASKS = [
    {
        "id": "custom_001",
        "input": "What is the capital of France?",
        "expected_output": "Paris",
        "match_mode": "contains",
        "metadata": {"category": "custom", "difficulty": "easy"},
    },
    {
        "id": "custom_002",
        "input": "Return the sum of 2 and 2.",
        "expected_output": "4",
        "match_mode": "contains",
        "tools": ["calculator"],
        "metadata": {"category": "custom", "difficulty": "easy"},
    },
]


def dataset_roots(cwd: Path | None = None) -> list[Path]:
    base = cwd or Path.cwd()
    return [
        base / ".agenteval" / "datasets",
        base / "datasets",
    ]


def create_dataset(name: str, *, root: Path | None = None) -> Path:
    slug = name.strip().replace(" ", "-")
    if not slug:
        raise ValueError("Dataset name is required.")
    target_root = root or (Path.cwd() / ".agenteval" / "datasets")
    path = target_root / slug
    path.mkdir(parents=True, exist_ok=True)
    tasks_path = path / "tasks.jsonl"
    if not tasks_path.exists():
        lines = [json.dumps(item, ensure_ascii=False) for item in TEMPLATE_TASKS]
        tasks_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    readme = path / "README.md"
    if not readme.exists():
        readme.write_text(
            f"# {slug}\n\n"
            "Custom AGENTEVAL dataset. Edit `tasks.jsonl` (one task per line).\n\n"
            "Required fields: `id`, `input`. Optional: `expected_output`, `tools`, "
            "`expected_trajectory`, `match_mode`, `success_criteria`.\n\n"
            f"Run:\n\n```bash\npython -m agenteval run --agent your.module:agent --dataset {slug}\n```\n",
            encoding="utf-8",
        )
    manifest = path / "manifest.json"
    if not manifest.exists():
        manifest.write_text(
            json.dumps({"name": slug, "version": "0.1", "tasks_file": "tasks.jsonl"}, indent=2)
            + "\n",
            encoding="utf-8",
        )
    return path


def list_datasets(cwd: Path | None = None) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(name: str, source: str, path: str | None = None) -> None:
        key = name.casefold()
        if key in seen:
            return
        seen.add(key)
        row: dict[str, Any] = {"name": name, "source": source}
        if path:
            row["path"] = path
        try:
            loaded = load_dataset(name if source == "builtin" else (path or name))
            row["tasks"] = len(loaded.tasks)
            row["version"] = loaded.version
        except Exception:
            row["tasks"] = None
        found.append(row)

    for builtin in ("sample", "agenteval-100", "tool_use", "rag", "coding", "data_analysis", "multi_step"):
        add(builtin, "builtin")

    for root in dataset_roots(cwd):
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if child.is_dir() and (
                (child / "tasks.jsonl").is_file()
                or (child / "tasks.json").is_file()
                or (child / "manifest.json").is_file()
            ):
                add(child.name, "custom", str(child))
            elif child.suffix in {".json", ".jsonl"}:
                add(child.stem, "custom", str(child))
    return found
