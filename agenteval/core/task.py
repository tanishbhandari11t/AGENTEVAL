"""Benchmark task schema."""

from __future__ import annotations

import contextvars
from collections.abc import Callable
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class MatchMode(str, Enum):
    """How :class:`~agenteval.evaluators.task_success.TaskSuccessEvaluator` scores output."""

    EXACT = "exact"
    CONTAINS = "contains"
    REGEX = "regex"
    JSON = "json"
    FUNCTION = "function"
    CRITERIA = "criteria"
    LIST = "list"


class Category(str, Enum):
    TOOL_USE = "tool_use"
    RAG = "rag"
    CODING = "coding"
    DATA_ANALYSIS = "data_analysis"
    MULTI_STEP = "multi_step"
    CUSTOM = "custom"
    SAFETY = "safety"


class Difficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    ADVERSARIAL = "adversarial"


_current_task: contextvars.ContextVar[Task | None] = contextvars.ContextVar(
    "agenteval_current_task",
    default=None,
)


def get_current_task() -> Task | None:
    """Return the task bound to the current evaluation, if any."""
    return _current_task.get()


class Task(BaseModel):
    """A single benchmark item.

    Every AgentEval-100 task should declare *what capability it tests*
    via ``category``, ``difficulty``, and ``capabilities``.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str
    input: str
    category: Category | None = None
    difficulty: Difficulty | None = None
    capabilities: list[str] = Field(default_factory=list)
    expected_output: Any = None
    available_tools: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    expected_trajectory: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    match_mode: MatchMode = MatchMode.EXACT
    validator: Callable[[Any, "Task"], bool] | None = Field(default=None, exclude=True)
    evidence: str | list[str] | None = None
    required_evidence: list[str] = Field(default_factory=list)
    assets: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("category", mode="before")
    @classmethod
    def _coerce_category(cls, value: Any) -> Any:
        return value.casefold() if isinstance(value, str) else value

    @field_validator("difficulty", mode="before")
    @classmethod
    def _coerce_difficulty(cls, value: Any) -> Any:
        return value.casefold() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _promote_metadata(self) -> Task:
        if self.category is None and self.metadata.get("category"):
            try:
                self.category = Category(str(self.metadata["category"]).casefold())
            except ValueError:
                pass
        if self.difficulty is None and self.metadata.get("difficulty"):
            try:
                self.difficulty = Difficulty(str(self.metadata["difficulty"]).casefold())
            except ValueError:
                pass
        if not self.capabilities and self.metadata.get("capabilities"):
            self.capabilities = list(self.metadata["capabilities"])
        return self

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Task:
        payload = dict(data)
        if "description" in payload and "input" not in payload:
            payload["input"] = payload.pop("description")
        if "question" in payload and "input" not in payload:
            payload["input"] = payload.pop("question")
        if "expected" in payload and "expected_output" not in payload:
            payload["expected_output"] = payload.pop("expected")
        if "expected_answer" in payload and "expected_output" not in payload:
            payload["expected_output"] = payload.pop("expected_answer")
        category = payload.get("category") or (payload.get("metadata") or {}).get("category")
        if isinstance(category, str):
            try:
                Category(category.casefold())
            except ValueError:
                payload.setdefault("metadata", {})
                if isinstance(payload["metadata"], dict):
                    payload["metadata"]["category"] = category
                payload["category"] = Category.CUSTOM.value
        if "expected_tools" in payload:
            expected_tools = payload.pop("expected_tools")
            payload.setdefault("tools", expected_tools)
            payload.setdefault("expected_trajectory", expected_tools)
        evaluation = payload.pop("evaluation", None)
        if isinstance(evaluation, dict) and "type" in evaluation and "match_mode" not in payload:
            payload["match_mode"] = evaluation["type"]
        return cls.model_validate(payload)
