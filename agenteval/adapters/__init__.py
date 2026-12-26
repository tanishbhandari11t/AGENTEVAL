"""Resolve agents from config / discovery specs."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path
from typing import Any

from agenteval.adapters.anthropic import AnthropicAdapter
from agenteval.adapters.base import AgentAdapter
from agenteval.adapters.generic import GenericAdapter, as_agent
from agenteval.adapters.http import HttpAdapter
from agenteval.adapters.langgraph import LangGraphAdapter
from agenteval.adapters.mcp import McpAdapter
from agenteval.adapters.openai import OpenAIAdapter
from agenteval.config import AgentConfig, AgentEvalConfig
from agenteval.core.agent import Agent


def load_object(spec: str) -> Any:
    if ":" not in spec:
        raise ValueError("Entrypoint must look like 'module:attr' or 'path.py:attr'.")
    target, attr = spec.split(":", 1)
    path = Path(target)
    if path.suffix == ".py" and path.exists():
        module_name = f"agenteval_user_{path.stem}_{abs(hash(path.resolve())) % 10_000}"
        module_spec = importlib.util.spec_from_file_location(module_name, path.resolve())
        if module_spec is None or module_spec.loader is None:
            raise ValueError(f"Could not load {path}")
        module = importlib.util.module_from_spec(module_spec)
        sys.modules[module_name] = module
        module_spec.loader.exec_module(module)
    else:
        if str(Path.cwd()) not in sys.path:
            sys.path.insert(0, str(Path.cwd()))
        module = importlib.import_module(target)
    return getattr(module, attr)


def resolve_from_config(config: AgentEvalConfig | AgentConfig) -> Agent:
    agent_cfg = config.agent if isinstance(config, AgentEvalConfig) else config
    adapter = (agent_cfg.adapter or "python").casefold()
    if adapter == "mcp":
        command = agent_cfg.entrypoint or agent_cfg.url
        if not command:
            raise ValueError("MCP adapter requires agent.entrypoint (stdio command)")
        return McpAdapter(command, name=agent_cfg.name, tool=agent_cfg.mcp_tool)
    if adapter == "http":
        if not agent_cfg.url:
            raise ValueError("HTTP adapter requires agent.url")
        return HttpAdapter(
            agent_cfg.url,
            name=agent_cfg.name,
            method=agent_cfg.method,
            request_template=agent_cfg.request_template,
            answer_path=agent_cfg.answer_path,
        )
    if not agent_cfg.entrypoint:
        raise ValueError("agent.entrypoint is required for non-HTTP adapters")
    obj = load_object(agent_cfg.entrypoint)
    if isinstance(obj, type) and issubclass(obj, Agent):
        obj = obj()
    name = agent_cfg.name
    if adapter == "langgraph":
        return LangGraphAdapter(obj, name=name)
    if adapter in {"openai", "openai_agents"}:
        return OpenAIAdapter(obj, name=name)
    if adapter == "anthropic":
        return AnthropicAdapter(obj, name=name)
    return as_agent(obj, name=name)


def resolve_agent(
    *,
    agent: str | None = None,
    adapter: str | None = None,
    config: AgentEvalConfig | None = None,
) -> Agent:
    if agent:
        if adapter == "mcp" or agent.startswith("mcp:"):
            return McpAdapter(agent)
        if adapter == "http" or (agent.startswith("http://") or agent.startswith("https://")):
            return HttpAdapter(agent)
        obj = load_object(agent)
        if isinstance(obj, type) and issubclass(obj, Agent):
            obj = obj()
        if adapter == "langgraph":
            return LangGraphAdapter(obj)
        if adapter == "openai":
            return OpenAIAdapter(obj)
        if adapter == "anthropic":
            return AnthropicAdapter(obj)
        return as_agent(obj)
    if config is not None:
        return resolve_from_config(config)
    cfg = AgentEvalConfig.load()
    if cfg.agent.entrypoint or cfg.agent.url:
        return resolve_from_config(cfg)
    raise ValueError("No agent specified. Pass --agent or configure .agenteval/config.yaml")


__all__ = [
    "AgentAdapter",
    "AnthropicAdapter",
    "GenericAdapter",
    "HttpAdapter",
    "LangGraphAdapter",
    "McpAdapter",
    "OpenAIAdapter",
    "as_agent",
    "load_object",
    "resolve_agent",
    "resolve_from_config",
]
