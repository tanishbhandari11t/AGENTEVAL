"""Automatic capture of tool and LLM events into the active trace."""

from __future__ import annotations

import asyncio
import functools
import inspect
import time
from collections.abc import Callable
from typing import Any

from agenteval.core.trace import StepType, get_current_trace
from agenteval.inject import maybe_inject


def _safe(value: Any, *, max_len: int = 4000) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value if len(value) <= max_len else value[:max_len] + "…"
    if isinstance(value, (list, tuple)):
        return [_safe(item, max_len=max_len) for item in value[:50]]
    if isinstance(value, dict):
        return {str(key): _safe(item, max_len=max_len) for key, item in list(value.items())[:50]}
    text = repr(value)
    return {"repr": text if len(text) <= max_len else text[:max_len] + "…"}


def _bind_args(fn: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]) -> dict[str, Any]:
    try:
        signature = inspect.signature(fn)
        bound = signature.bind_partial(*args, **kwargs)
        bound.apply_defaults()
        payload = {key: _safe(value) for key, value in bound.arguments.items() if key != "self"}
        return payload
    except (TypeError, ValueError):
        return {"args": _safe(args), "kwargs": _safe(kwargs)}


def _as_output(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return {str(key): _safe(item) for key, item in value.items()}
    return {"result": _safe(value)}


def _usage_from_response(value: Any) -> tuple[int, int, int, str | None]:
    usage = getattr(value, "usage", None)
    if usage is None and isinstance(value, dict):
        usage = value.get("usage")
    if usage is None:
        return 0, 0, 0, getattr(value, "model", None) if not isinstance(value, dict) else value.get("model")
    input_tokens = int(
        getattr(usage, "prompt_tokens", None)
        or getattr(usage, "input_tokens", None)
        or (usage.get("prompt_tokens") or usage.get("input_tokens") if isinstance(usage, dict) else 0)
        or 0
    )
    output_tokens = int(
        getattr(usage, "completion_tokens", None)
        or getattr(usage, "output_tokens", None)
        or (usage.get("completion_tokens") or usage.get("output_tokens") if isinstance(usage, dict) else 0)
        or 0
    )
    total = int(
        getattr(usage, "total_tokens", None)
        or (usage.get("total_tokens") if isinstance(usage, dict) else 0)
        or (input_tokens + output_tokens)
    )
    model = None
    if not isinstance(value, dict):
        model = getattr(value, "model", None)
    elif "model" in value:
        model = value.get("model")
    return total, input_tokens, output_tokens, model


def _maybe_inject(tool_name: str) -> tuple[str, Any] | None:
    return maybe_inject(tool_name)


def _wrap(fn: Callable[..., Any], *, event: str, name: str | None) -> Callable[..., Any]:
    label = name or fn.__name__

    def _record_start(args: tuple[Any, ...], kwargs: dict[str, Any]) -> float:
        trace = get_current_trace()
        if trace is not None and event == "tool":
            payload = _bind_args(fn, args, kwargs)
            trace.record(StepType.TOOL_CALL, name=label, input=payload)
        return time.perf_counter()

    def _record_success(started: float, value: Any, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
        trace = get_current_trace()
        if trace is None:
            return value
        latency_ms = (time.perf_counter() - started) * 1000.0
        if event == "llm":
            tokens, input_tokens, output_tokens, model = _usage_from_response(value)
            model = model or kwargs.get("model")
            trace.record(
                StepType.LLM_CALL,
                name=label,
                input=_bind_args(fn, args, kwargs),
                output=_as_output(value),
                latency_ms=latency_ms,
                tokens=tokens,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                model=model,
            )
        else:
            trace.record(
                StepType.TOOL_RESULT,
                name=label,
                output=_as_output(value),
                latency_ms=latency_ms,
            )
        return value

    def _record_error(started: float, exc: BaseException) -> None:
        trace = get_current_trace()
        if trace is None:
            return
        latency_ms = (time.perf_counter() - started) * 1000.0
        trace.record(
            StepType.ERROR,
            name=label,
            error=f"{type(exc).__name__}: {exc}",
            latency_ms=latency_ms,
        )

    def _apply_injection(
        started: float,
        injected: tuple[str, Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> Any:
        _mode, payload = injected
        if isinstance(payload, BaseException):
            _record_error(started, payload)
            raise payload
        return _record_success(started, payload, args, kwargs)

    if asyncio.iscoroutinefunction(fn):

        @functools.wraps(fn)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            started = _record_start(args, kwargs)
            injected = _maybe_inject(label) if event == "tool" else None
            if injected is not None:
                return _apply_injection(started, injected, args, kwargs)
            try:
                value = await fn(*args, **kwargs)
            except Exception as exc:
                _record_error(started, exc)
                raise
            return _record_success(started, value, args, kwargs)

        return async_wrapper

    @functools.wraps(fn)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        started = _record_start(args, kwargs)
        injected = _maybe_inject(label) if event == "tool" else None
        if injected is not None:
            return _apply_injection(started, injected, args, kwargs)
        try:
            value = fn(*args, **kwargs)
        except Exception as exc:
            _record_error(started, exc)
            raise
        return _record_success(started, value, args, kwargs)

    return sync_wrapper


def trace_tool(func: Callable[..., Any] | None = None, *, name: str | None = None):
    """Record tool input, output, latency, and exceptions on the active trace."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        return _wrap(fn, event="tool", name=name)

    if func is None:
        return decorator
    return decorator(func)


def trace_llm(func: Callable[..., Any] | None = None, *, name: str | None = None):
    """Record model name, tokens, latency, and response on the active trace."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        return _wrap(fn, event="llm", name=name)

    if func is None:
        return decorator
    return decorator(func)
