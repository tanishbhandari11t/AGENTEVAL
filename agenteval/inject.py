"""Fault injection for tool calls — timeout, error, malformed, empty, delay."""

from __future__ import annotations

import random
import time
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from typing import Any

INJECT_MODES = ("error", "timeout", "malformed", "empty", "delay")


@dataclass
class InjectPolicy:
    modes: list[str] = field(default_factory=list)
    rate: float = 1.0
    delay_s: float = 0.05
    tools: list[str] | None = None
    seed: int = 0

    def enabled(self) -> bool:
        return bool(self.modes)


@dataclass
class InjectionState:
    policy: InjectPolicy
    rng: random.Random
    injected: int = 0
    skipped: int = 0
    by_mode: dict[str, int] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {
            "modes": list(self.policy.modes),
            "rate": self.policy.rate,
            "injected": self.injected,
            "skipped": self.skipped,
            "by_mode": dict(self.by_mode),
        }


_state: ContextVar[InjectionState | None] = ContextVar("agenteval_inject", default=None)


def parse_inject(value: str | list[str] | None) -> list[str]:
    if not value:
        return []
    parts = value if isinstance(value, list) else value.replace(" ", "").split(",")
    modes = []
    for part in parts:
        name = part.strip().casefold()
        if not name:
            continue
        if name not in INJECT_MODES:
            known = ", ".join(INJECT_MODES)
            raise ValueError(f"Unknown inject mode {name!r}. Known: {known}")
        if name not in modes:
            modes.append(name)
    return modes


def start_injection(policy: InjectPolicy | None) -> Token[InjectionState | None]:
    if policy is None or not policy.enabled():
        return _state.set(None)
    return _state.set(InjectionState(policy=policy, rng=random.Random(policy.seed)))


def injection_summary() -> dict[str, Any] | None:
    current = _state.get()
    return current.summary() if current is not None else None


def stop_injection(token: Token[InjectionState | None]) -> dict[str, Any] | None:
    summary = injection_summary()
    _state.reset(token)
    return summary


def maybe_inject(tool_name: str) -> tuple[str, Any] | None:
    """Return ``(mode, payload)`` when this tool call should be corrupted.

    Payload is an exception instance for error/timeout, otherwise a fake result.
    """
    state = _state.get()
    if state is None:
        return None
    policy = state.policy
    if policy.tools and tool_name not in policy.tools:
        state.skipped += 1
        return None
    if policy.rate < 1.0 and state.rng.random() > policy.rate:
        state.skipped += 1
        return None
    mode = policy.modes[state.injected % len(policy.modes)]
    state.injected += 1
    state.by_mode[mode] = state.by_mode.get(mode, 0) + 1
    if mode == "error":
        return mode, RuntimeError(f"injected tool error in {tool_name}")
    if mode == "timeout":
        return mode, TimeoutError(f"injected timeout in {tool_name}")
    if mode == "malformed":
        return mode, "{malformed: true"
    if mode == "empty":
        return mode, ""
    if mode == "delay":
        time.sleep(max(0.0, policy.delay_s))
        return None
    return None
