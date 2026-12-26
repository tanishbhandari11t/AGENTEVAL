"""Project config: .agenteval/config.yaml"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class AgentConfig(BaseModel):
    name: str | None = None
    adapter: str = "python"
    entrypoint: str | None = None
    url: str | None = None
    method: str = "POST"
    request_template: dict[str, Any] = Field(default_factory=lambda: {"task": "{{task}}"})
    answer_path: str = "answer"
    mcp_tool: str | None = None


class BenchmarkConfig(BaseModel):
    dataset: str = "agenteval-100"
    trials: int = 1
    evaluators: list[str] = Field(
        default_factory=lambda: [
            "task_success",
            "tool_accuracy",
            "trajectory",
            "groundedness",
            "latency",
            "cost",
        ]
    )
    inject: list[str] = Field(default_factory=list)
    inject_rate: float = 1.0
    robustness: list[str] = Field(default_factory=list)


class RegressionConfig(BaseModel):
    enabled: bool = True
    baseline: str | None = None
    max_success_drop: float = 0.03


class AgentEvalConfig(BaseModel):
    version: int = 1
    agent: AgentConfig = Field(default_factory=AgentConfig)
    benchmark: BenchmarkConfig = Field(default_factory=BenchmarkConfig)
    regression: RegressionConfig = Field(default_factory=RegressionConfig)

    @classmethod
    def load(cls, path: str | Path | None = None) -> AgentEvalConfig:
        target = Path(path) if path else find_config()
        if target is None or not target.is_file():
            return cls()
        text = target.read_text(encoding="utf-8")
        data = _parse_yaml(text)
        return cls.model_validate(data or {})

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_dump_yaml(self.model_dump(mode="json")), encoding="utf-8")


def find_config(start: Path | None = None) -> Path | None:
    cur = (start or Path.cwd()).resolve()
    for directory in [cur, *cur.parents]:
        candidate = directory / ".agenteval" / "config.yaml"
        if candidate.is_file():
            return candidate
        if directory.parent == directory:
            break
    return None


def _parse_yaml(text: str) -> dict[str, Any]:
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        if not isinstance(data, dict):
            raise ValueError("config root must be a mapping")
        return data
    except ImportError:
        return _parse_simple_yaml(text)


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Minimal YAML subset for when PyYAML is not installed."""
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any] | list[Any]]] = [(-1, root)]
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if line.startswith("- "):
            value = _scalar(line[2:].strip())
            if isinstance(parent, list):
                parent.append(value)
            continue
        if ":" not in line:
            continue
        key, _, rest = line.partition(":")
        key = key.strip()
        rest = rest.strip()
        if rest == "":
            child: dict[str, Any] | list[Any] = {}
            if isinstance(parent, dict):
                parent[key] = child
            stack.append((indent, child))
        else:
            if isinstance(parent, dict):
                if rest.startswith("[") and rest.endswith("]"):
                    items = [ _scalar(x.strip()) for x in rest[1:-1].split(",") if x.strip()]
                    parent[key] = items
                else:
                    parent[key] = _scalar(rest)
    return root


def _scalar(value: str) -> Any:
    if value in {"true", "True"}:
        return True
    if value in {"false", "False"}:
        return False
    if value in {"null", "None", "~"}:
        return None
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value


def _dump_yaml(data: Any, indent: int = 0) -> str:
    try:
        import yaml  # type: ignore

        return yaml.safe_dump(data, sort_keys=False, default_flow_style=False)
    except ImportError:
        return _dump_simple_yaml(data, indent)


def _dump_simple_yaml(data: Any, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(data, dict):
        lines = []
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                lines.append(f"{pad}{key}:")
                lines.append(_dump_simple_yaml(value, indent + 1))
            else:
                lines.append(f"{pad}{key}: {_format_scalar(value)}")
        return "\n".join(lines) + ("\n" if indent == 0 else "")
    if isinstance(data, list):
        lines = []
        for item in data:
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}-")
                lines.append(_dump_simple_yaml(item, indent + 1))
            else:
                lines.append(f"{pad}- {_format_scalar(item)}")
        return "\n".join(lines)
    return f"{pad}{_format_scalar(data)}"


def _format_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    return str(value)
