"""AGENTEVAL — evaluation and observability infrastructure for AI agents."""

from agenteval._version import __version__
from agenteval.core.agent import Agent, FunctionAgent
from agenteval.core.result import EvaluationResult, RunResult
from agenteval.core.run import evaluate, evaluate_async
from agenteval.core.task import Category, Difficulty, MatchMode, Task, get_current_task
from agenteval.core.trace import StepType, Trace, TraceStep, Tracer, get_current_trace
from agenteval.sdk.decorators import trace_llm, trace_tool

__all__ = [
    "Agent",
    "Category",
    "Difficulty",
    "EvaluationResult",
    "FunctionAgent",
    "MatchMode",
    "RunResult",
    "StepType",
    "Task",
    "Trace",
    "TraceStep",
    "Tracer",
    "evaluate",
    "evaluate_async",
    "get_current_task",
    "get_current_trace",
    "trace_llm",
    "trace_tool",
    "__version__",
]
