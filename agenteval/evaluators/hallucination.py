"""Lightweight hallucination check against provided evidence.

This v0.1 implementation is lexical, not an LLM judge. It flags answers
that contradict ``expected_output`` or have little overlap with ``evidence``.
"""

from __future__ import annotations

import re
from typing import Any

from agenteval.core.result import EvaluationResult
from agenteval.core.task import Task
from agenteval.core.trace import StepType, Trace
from agenteval.evaluators.base import Evaluator

_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "of",
    "to",
    "in",
    "is",
    "it",
    "for",
    "on",
    "with",
    "that",
    "this",
    "as",
    "by",
    "at",
    "from",
    "be",
    "are",
    "was",
    "were",
}


def _tokens(text: Any) -> set[str]:
    return {tok for tok in _TOKEN.findall(str(text).casefold()) if tok not in _STOPWORDS and len(tok) > 1}


def _numbers(text: Any) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", str(text)))


class HallucinationEvaluator(Evaluator):
    name = "hallucination"

    def evaluate(self, task: Task, trace: Trace, result: Any) -> EvaluationResult:
        answer = result if result is not None else trace.final_answer
        evidence_parts: list[str] = []
        if isinstance(task.evidence, list):
            evidence_parts.extend(str(item) for item in task.evidence)
        elif task.evidence:
            evidence_parts.append(str(task.evidence))
        for step in trace.steps_of(StepType.RETRIEVAL, StepType.TOOL_RESULT):
            if step.output:
                evidence_parts.append(str(step.output))
        if task.expected_output is not None:
            evidence_parts.append(str(task.expected_output))

        if not evidence_parts or answer is None:
            return EvaluationResult(
                evaluator=self.name,
                score=1.0,
                passed=True,
                explanation="No evidence available; hallucination not scored.",
                metadata={"hallucination_rate": 0.0, "unsupported_claim_rate": 0.0},
            )

        evidence_text = " ".join(evidence_parts)
        answer_tokens = _tokens(answer)
        evidence_tokens = _tokens(evidence_text)
        if not answer_tokens:
            return EvaluationResult(
                evaluator=self.name,
                score=1.0,
                passed=True,
                explanation="Empty answer; nothing to contradict.",
                metadata={"hallucination_rate": 0.0},
            )

        overlap = len(answer_tokens & evidence_tokens) / len(answer_tokens)
        answer_nums = _numbers(answer)
        evidence_nums = _numbers(evidence_text)
        contradicted = bool(answer_nums - evidence_nums) and bool(evidence_nums)
        expected = str(task.expected_output or "").casefold().strip()
        got = str(answer).casefold().strip()
        if expected and expected != got and expected not in got:
            contradicted = True

        unsupported = max(0.0, 1.0 - overlap)
        hallucination_rate = 1.0 if contradicted else unsupported
        score = max(0.0, 1.0 - hallucination_rate)
        passed = hallucination_rate <= 0.35
        return EvaluationResult(
            evaluator=self.name,
            score=score,
            passed=passed,
            explanation=(
                "Contradiction with expected answer or evidence."
                if contradicted
                else f"Unsupported-claim rate {unsupported:.1%} (lexical overlap)."
            ),
            metadata={
                "hallucination_rate": hallucination_rate,
                "unsupported_claim_rate": unsupported,
                "contradiction_rate": 1.0 if contradicted else 0.0,
                "overlap": overlap,
            },
        )
