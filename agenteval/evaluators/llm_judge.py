"""LLM-as-a-judge evaluator with calibration hooks.

Does not call a model unless ``judge_fn`` or ``AGENTEVAL_JUDGE=1`` with an
optional OpenAI-compatible endpoint is configured. Default is a deterministic
rubric fallback so the suite stays offline-first.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import Trace
from agenteval.evaluators.base import Evaluator
from agenteval.evaluators.task_success import _normalize_text, _unwrap_output, outputs_match
from agenteval.core.task import MatchMode


JudgeFn = Callable[[str, str, str | None], dict[str, Any]]


class LLMJudgeEvaluator(Evaluator):
    name = "llm_judge"

    def __init__(self, judge_fn: JudgeFn | None = None, *, model: str | None = None) -> None:
        self.judge_fn = judge_fn
        self.model = model or os.getenv("AGENTEVAL_JUDGE_MODEL", "gpt-4o-mini")

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        actual = _unwrap_output(result if result is not None else trace.final_answer)
        expected = task.expected_output
        question = task.input

        if self.judge_fn is not None:
            verdict = self.judge_fn(question, str(actual), str(expected) if expected is not None else None)
        elif os.getenv("AGENTEVAL_JUDGE", "").strip() in {"1", "true", "yes"}:
            verdict = _http_judge(question, str(actual), expected, model=self.model)
        else:
            verdict = _offline_judge(task, actual)

        score = float(verdict.get("score", 0.0))
        confidence = float(verdict.get("confidence", 0.5))
        reason = str(verdict.get("reason", ""))
        passed = bool(verdict.get("passed", score >= 0.7))
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=passed,
            explanation=reason,
            metadata={
                "confidence": confidence,
                "model": verdict.get("model", self.model),
                "mode": verdict.get("mode", "offline"),
                "rubric": verdict.get("rubric"),
            },
        )


def _offline_judge(task: Task, actual: Any) -> dict[str, Any]:
    """Deterministic stand-in when no judge model is configured."""
    if task.expected_output is None:
        return {
            "score": 0.5,
            "passed": False,
            "confidence": 0.3,
            "reason": "No expected output; offline judge abstains.",
            "mode": "offline",
        }
    mode = task.match_mode if task.match_mode is not MatchMode.CRITERIA else MatchMode.EXACT
    matched = outputs_match(task.expected_output, actual, mode)
    return {
        "score": 1.0 if matched else 0.0,
        "passed": matched,
        "confidence": 0.85 if matched else 0.8,
        "reason": "Offline rubric: exact/structured match against expected_output.",
        "mode": "offline",
        "model": "offline-rubric",
    }


def _http_judge(question: str, answer: str, expected: Any, *, model: str) -> dict[str, Any]:
    """Optional OpenAI-compatible chat completions judge."""
    from urllib import request

    api_key = os.getenv("OPENAI_API_KEY")
    base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    if not api_key:
        return {
            "score": 0.0,
            "passed": False,
            "confidence": 0.0,
            "reason": "AGENTEVAL_JUDGE=1 but OPENAI_API_KEY is missing.",
            "mode": "error",
        }
    prompt = {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an evaluation judge. Score the agent answer 0-1. "
                    "Return JSON: {\"score\": float, \"passed\": bool, \"confidence\": float, \"reason\": str}."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"question": question, "expected": expected, "answer": answer},
                    default=str,
                ),
            },
        ],
    }
    req = request.Request(
        f"{base}/chat/completions",
        data=json.dumps(prompt).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    content = payload["choices"][0]["message"]["content"]
    match = re.search(r"\{.*\}", content, flags=re.DOTALL)
    data = json.loads(match.group(0) if match else content)
    data["mode"] = "llm"
    data["model"] = model
    return data


class JudgeCalibration:
    """Compare judge scores to human labels."""

    def __init__(self) -> None:
        self.pairs: list[tuple[float, float]] = []

    def add(self, human: float, judge: float) -> None:
        self.pairs.append((human, judge))

    def summary(self) -> dict[str, Any]:
        if not self.pairs:
            return {"n": 0, "agreement": None, "mae": None, "bias": None}
        diffs = [j - h for h, j in self.pairs]
        mae = sum(abs(d) for d in diffs) / len(diffs)
        bias = sum(diffs) / len(diffs)
        agreement = sum(1 for h, j in self.pairs if abs(h - j) <= 0.15) / len(self.pairs)
        return {"n": len(self.pairs), "agreement": agreement, "mae": mae, "bias": bias}
