"""Workspace agent discovery."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class DiscoveredAgent(BaseModel):
    name: str
    adapter: str
    entrypoint: str
    framework: str = "python"
    path: str
    confidence: float = 0.5
    tools_hint: int = 0
    reason: str = ""


class DiscoveryResult(BaseModel):
    agents: list[DiscoveredAgent] = Field(default_factory=list)
    config_found: bool = False
    config_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


_SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    ".agenteval",
    "extension",
    "tests",
    "agenteval",
}


def discover(root: str | Path | None = None) -> DiscoveryResult:
    base = Path(root or Path.cwd()).resolve()
    agents: list[DiscoveredAgent] = []
    config_path = base / ".agenteval" / "config.yaml"
    config_found = config_path.is_file()

    if config_found:
        from agenteval.config import AgentEvalConfig

        cfg = AgentEvalConfig.load(config_path)
        if cfg.agent.entrypoint or cfg.agent.url:
            agents.append(
                DiscoveredAgent(
                    name=cfg.agent.name or "configured-agent",
                    adapter=cfg.agent.adapter,
                    entrypoint=cfg.agent.entrypoint or cfg.agent.url or "",
                    framework=cfg.agent.adapter,
                    path=str(config_path),
                    confidence=1.0,
                    reason="from .agenteval/config.yaml",
                )
            )

    for path in _iter_python(base):
        agents.extend(_scan_file(path, base))

    # Deduplicate by entrypoint
    seen: set[str] = set()
    unique: list[DiscoveredAgent] = []
    for agent in sorted(agents, key=lambda a: (-a.confidence, a.name)):
        key = f"{agent.adapter}:{agent.entrypoint}"
        if key in seen:
            continue
        seen.add(key)
        unique.append(agent)

    return DiscoveryResult(
        agents=unique,
        config_found=config_found,
        config_path=str(config_path) if config_found else None,
    )


def _iter_python(root: Path):
    for path in root.rglob("*.py"):
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        yield path


def _scan_file(path: Path, base: Path) -> list[DiscoveredAgent]:
    try:
        source = path.read_text(encoding="utf-8")
    except OSError:
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    found: list[DiscoveredAgent] = []
    rel = str(path.relative_to(base)).replace("\\", "/")
    module = rel[:-3].replace("/", ".")
    has_langgraph = "langgraph" in source or "StateGraph" in source or ".compile()" in source
    has_openai = "openai" in source.lower() or "OpenAI" in source
    has_anthropic = "anthropic" in source.lower() or "Anthropic" in source
    tools_hint = len(re.findall(r"@trace_tool|def \w+\(.*\):", source))

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            bases = [_name(b) for b in node.bases]
            if any(b in {"Agent", "AgentAdapter", "BaseAgent"} for b in bases):
                found.append(
                    DiscoveredAgent(
                        name=node.name,
                        adapter="python",
                        entrypoint=f"{module}:{node.name}",
                        framework="python",
                        path=rel,
                        confidence=0.9,
                        tools_hint=tools_hint,
                        reason=f"subclass of {', '.join(bases)}",
                    )
                )
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if not isinstance(target, ast.Name):
                    continue
                name = target.id
                if name in {"agent", "graph", "app", "workflow", "compiled"} or name.endswith("_agent") or name.endswith("_graph"):
                    adapter = "langgraph" if has_langgraph and ("graph" in name or "workflow" in name or "compile" in ast.dump(node.value)) else "python"
                    if has_langgraph and ".compile(" in source and name in {"graph", "workflow", "app", "agent"}:
                        adapter = "langgraph"
                    framework = "langgraph" if adapter == "langgraph" else ("openai" if has_openai else ("anthropic" if has_anthropic else "python"))
                    found.append(
                        DiscoveredAgent(
                            name=name,
                            adapter=adapter,
                            entrypoint=f"{module}:{name}",
                            framework=framework,
                            path=rel,
                            confidence=0.75 if name == "agent" else 0.6,
                            tools_hint=tools_hint,
                            reason="entrypoint-like assignment",
                        )
                    )
    return found


def _name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""
