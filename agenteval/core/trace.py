"""Observable agent traces — events, not private chain-of-thought."""

from __future__ import annotations

import contextvars
import time
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class StepType(str, Enum):
    LLM_CALL = "LLM_CALL"
    TOOL_CALL = "TOOL_CALL"
    TOOL_RESULT = "TOOL_RESULT"
    AGENT_THINKING = "AGENT_THINKING"
    RETRIEVAL = "RETRIEVAL"
    MEMORY_READ = "MEMORY_READ"
    MEMORY_WRITE = "MEMORY_WRITE"
    FINAL_RESPONSE = "FINAL_RESPONSE"
    ERROR = "ERROR"


_current_trace: contextvars.ContextVar[Trace | None] = contextvars.ContextVar(
    "agenteval_current_trace",
    default=None,
)


def get_current_trace() -> Trace | None:
    """Return the trace bound to the current execution context, if any."""
    return _current_trace.get()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TraceStep(BaseModel):
    step_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    type: StepType
    name: str | None = None
    timestamp: datetime = Field(default_factory=utcnow)
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = 0.0
    tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    model: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Trace(BaseModel):
    """A structured record of one agent execution on one task."""

    trace_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    agent_name: str
    task_id: str
    start_time: datetime = Field(default_factory=utcnow)
    end_time: datetime | None = None
    status: str = "running"
    steps: list[TraceStep] = Field(default_factory=list)
    total_tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    estimated_cost: float = 0.0
    final_answer: Any = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    model: str | None = None

    def record(
        self,
        type: StepType | str,
        *,
        name: str | None = None,
        input: dict[str, Any] | None = None,
        output: dict[str, Any] | None = None,
        latency_ms: float = 0.0,
        tokens: int = 0,
        input_tokens: int = 0,
        output_tokens: int = 0,
        model: str | None = None,
        error: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TraceStep:
        step_type = type if isinstance(type, StepType) else StepType(type)
        step = TraceStep(
            type=step_type,
            name=name,
            input=input or {},
            output=output or {},
            latency_ms=latency_ms,
            tokens=tokens or (input_tokens + output_tokens),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            model=model,
            error=error,
            metadata=metadata or {},
        )
        self.steps.append(step)
        self.total_tokens += step.tokens
        self.input_tokens += step.input_tokens
        self.output_tokens += step.output_tokens
        if model and not self.model:
            self.model = model
        return step

    def tool_names(self) -> list[str]:
        return [step.name for step in self.steps if step.type is StepType.TOOL_CALL and step.name]

    def steps_of(self, *types: StepType) -> list[TraceStep]:
        wanted = set(types)
        return [step for step in self.steps if step.type in wanted]

    def finish(
        self,
        *,
        status: str = "success",
        final_answer: Any = None,
        error: str | None = None,
        estimated_cost: float | None = None,
    ) -> Trace:
        self.end_time = utcnow()
        self.status = status
        if final_answer is not None:
            self.final_answer = final_answer
        if error is not None:
            self.error = error
        if estimated_cost is not None:
            self.estimated_cost = estimated_cost
        self.latency_ms = max(
            0.0,
            (self.end_time - self.start_time).total_seconds() * 1000.0,
        )
        return self


class TraceSpan:
    """Context manager that binds a :class:`Trace` to the current context."""

    def __init__(self, trace: Trace) -> None:
        self.trace = trace
        self._token: contextvars.Token[Trace | None] | None = None
        self._started = time.perf_counter()

    def __enter__(self) -> Trace:
        self._token = _current_trace.set(self.trace)
        return self.trace

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc is not None and self.trace.status == "running":
            self.trace.record(
                StepType.ERROR,
                name="agent.run",
                error=f"{exc_type.__name__}: {exc}" if exc_type else str(exc),
            )
            self.trace.finish(status="error", error=str(exc))
        elif self.trace.status == "running":
            self.trace.finish()
        if self._token is not None:
            _current_trace.reset(self._token)

    async def __aenter__(self) -> Trace:
        return self.__enter__()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.__exit__(exc_type, exc, tb)

    def record(self, *args: Any, **kwargs: Any) -> TraceStep:
        return self.trace.record(*args, **kwargs)

    def finish(self, **kwargs: Any) -> Trace:
        return self.trace.finish(**kwargs)


class Tracer:
    """Factory for traces bound to a task/agent pair."""

    def start_trace(self, task_id: str, *, agent_name: str, **metadata: Any) -> TraceSpan:
        trace = Trace(agent_name=agent_name, task_id=task_id, metadata=dict(metadata))
        return TraceSpan(trace)
