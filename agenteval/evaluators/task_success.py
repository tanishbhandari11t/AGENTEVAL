"""Task-success evaluators: exact match, contains, regex, JSON, lists, criteria."""

from __future__ import annotations

import json
import re
from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import MatchMode, Task
from agenteval.core.trace import Trace
from agenteval.evaluators.base import Evaluator


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, default=str)
    return str(value).strip()


def _unwrap_output(value: Any) -> Any:
    if isinstance(value, dict):
        for key in ("answer", "output", "final_answer", "result"):
            if key in value:
                return value[key]
    return value


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    if text.endswith("%"):
        try:
            return float(text[:-1])
        except ValueError:
            return None
    try:
        return float(text)
    except ValueError:
        return None


def outputs_match(expected: Any, actual: Any, mode: MatchMode) -> bool:
    if mode is MatchMode.CONTAINS:
        needle = _normalize_text(expected).casefold()
        return bool(needle) and needle in _normalize_text(actual).casefold()
    if mode is MatchMode.REGEX:
        try:
            return bool(expected) and re.search(str(expected), _normalize_text(actual), flags=re.IGNORECASE)
        except re.error:
            return False
    if mode is MatchMode.JSON:
        got = actual
        if isinstance(got, str):
            try:
                got = json.loads(got)
            except json.JSONDecodeError:
                return False
        if isinstance(expected, dict) and isinstance(got, dict):
            return all(key in got and got[key] == expected[key] for key in expected)
        return expected == got
    if mode is MatchMode.LIST or isinstance(expected, list):
        got = actual
        if isinstance(got, str):
            try:
                parsed = json.loads(got)
                got = parsed if isinstance(parsed, list) else [part.strip() for part in got.split(",")]
            except json.JSONDecodeError:
                got = [part.strip() for part in got.split(",")]
        if not isinstance(got, list):
            return False
        if len(got) != len(expected):
            return False
        return all(outputs_match(left, right, MatchMode.EXACT) for left, right in zip(expected, got, strict=True))
    left = _as_float(expected)
    right = _as_float(actual)
    if left is not None and right is not None:
        return abs(left - right) <= 1e-6
    return _normalize_text(expected).casefold() == _normalize_text(actual).casefold()


class TaskSuccessEvaluator(Evaluator):
    name = "task_success"

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        actual = _unwrap_output(result if result is not None else trace.final_answer)
        mode = task.match_mode

        if mode is MatchMode.FUNCTION or task.validator is not None:
            return self._eval_function(task, actual)
        if task.success_criteria or mode is MatchMode.CRITERIA:
            return self._eval_criteria(task, actual, trace)
        if mode is MatchMode.REGEX:
            return self._result(task, actual, outputs_match(task.expected_output, actual, mode), "regex")
        if mode is MatchMode.JSON:
            return self._result(task, actual, outputs_match(task.expected_output, actual, mode), "json")
        if mode is MatchMode.CONTAINS:
            return self._result(task, actual, outputs_match(task.expected_output, actual, mode), "contains")
        if mode is MatchMode.LIST:
            return self._result(task, actual, outputs_match(task.expected_output, actual, mode), "list")
        return self._result(task, actual, outputs_match(task.expected_output, actual, MatchMode.EXACT), "exact")

    def _result(self, task: Task, actual: Any, passed: bool, mode: str) -> EvaluationResult:
        return EvaluationResult(
            evaluator=self.name,
            score=1.0 if passed else 0.0,
            passed=passed,
            explanation="Output matched." if passed else f"Expected {task.expected_output!r}, got {actual!r}.",
            metadata={"mode": mode, "expected": task.expected_output, "actual": actual},
        )

    def _eval_function(self, task: Task, actual: Any) -> EvaluationResult:
        if task.validator is None:
            return EvaluationResult(
                evaluator=self.name,
                score=0.0,
                passed=False,
                explanation="match_mode=function but no validator was provided.",
                metadata={"mode": "function"},
            )
        try:
            passed = bool(task.validator(actual, task))
        except Exception as exc:  # noqa: BLE001 — evaluator must not crash the run
            return EvaluationResult(
                evaluator=self.name,
                score=0.0,
                passed=False,
                explanation=f"Validator raised {type(exc).__name__}: {exc}",
                metadata={"mode": "function"},
            )
        return EvaluationResult(
            evaluator=self.name,
            score=1.0 if passed else 0.0,
            passed=passed,
            explanation="Custom validator passed." if passed else "Custom validator rejected the output.",
            metadata={"mode": "function"},
        )

    def _eval_criteria(self, task: Task, actual: Any, trace: Trace) -> EvaluationResult:
        criteria = list(task.success_criteria)
        if task.expected_output is not None and "correct_answer" not in criteria:
            criteria = ["correct_answer", *criteria]
        if not criteria:
            passed = outputs_match(task.expected_output, actual, MatchMode.EXACT)
            return self._result(task, actual, passed, "exact")

        hits: list[str] = []
        misses: list[str] = []
        used_tools = set(trace.tool_names())
        output_text = _normalize_text(actual).casefold()
        answer_mode = task.match_mode if task.match_mode is not MatchMode.CRITERIA else MatchMode.EXACT

        for criterion in criteria:
            key = criterion.casefold()
            ok = False
            if key == "correct_answer":
                ok = outputs_match(task.expected_output, actual, answer_mode)
            elif key in {"tests_pass", "tests_passed"}:
                ok = any(
                    "pass" in _normalize_text(step.output).casefold()
                    and "fail" not in _normalize_text(step.output).casefold()
                    for step in trace.steps
                    if step.name in {"run_tests", "pytest", "test"}
                )
            elif key in {"calculator_used", "search_used", "retrieve_used", "read_document_used", "query_csv_used"}:
                tool = key.removesuffix("_used")
                aliases = {
                    "retrieve": {"retrieve", "search_docs", "read_document"},
                    "query_csv": {"query_csv", "load_csv", "read_csv"},
                }
                ok = tool in used_tools or bool(aliases.get(tool, set()) & used_tools)
            elif key.endswith("_used"):
                ok = key.removesuffix("_used") in used_tools
            elif key.startswith("tool:"):
                ok = key.split(":", 1)[1] in used_tools
            elif key in {"citation", "evidence_cited", "grounded"}:
                required = task.required_evidence or []
                ok = all(doc.casefold() in output_text or _cited_in_trace(trace, doc) for doc in required)
            elif key in {"abstention", "unknown_ok"}:
                ok = any(token in output_text for token in ("unknown", "insufficient", "cannot determine", "conflict"))
            elif key.startswith("file:") or "expected_file_modified" in key:
                target = str(task.metadata.get("expected_file") or criterion)
                ok = target.casefold() in output_text or any(
                    target.casefold() in _normalize_text(step.input).casefold() for step in trace.steps
                )
            else:
                ok = key.replace("_", " ") in output_text
            (hits if ok else misses).append(criterion)

        score = len(hits) / len(criteria)
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=score >= 1.0,
            explanation="All success criteria met." if not misses else f"Unmet criteria: {misses}.",
            metadata={"mode": "criteria", "met": hits, "unmet": misses, "actual": actual},
        )


def _cited_in_trace(trace: Trace, doc: str) -> bool:
    needle = doc.casefold()
    for step in trace.steps:
        blob = f"{step.name} {_normalize_text(step.input)} {_normalize_text(step.output)}".casefold()
        if needle in blob:
            return True
    return False
