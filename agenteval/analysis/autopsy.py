"""Rule-based failure autopsy.

Architecture:
  OBSERVED events  →  Evidence  →  Inference (likely category)

Inferences are labeled as *likely*, never as proven causes.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from pydantic import BaseModel, Field

from agenteval.core.result import RunResult, TaskResult
from agenteval.core.trace import StepType


TAXONOMY = (
    "tool_selection_failure",
    "argument_failure",
    "retrieval_failure",
    "planning_failure",
    "state_tracking_failure",
    "error_recovery_failure",
    "answer_mismatch",
    "other",
)


class FailureCase(BaseModel):
    task_id: str
    category: str | None = None
    difficulty: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    failure_category: str
    """Likely category — inference, not proven causality."""

    confidence: float = 0.5
    observed: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    inference: str = ""
    expected_tools: list[str] = Field(default_factory=list)
    actual_tools: list[str] = Field(default_factory=list)
    affected_capabilities: list[str] = Field(default_factory=list)


class AutopsyReport(BaseModel):
    run_id: str
    agent_name: str
    total_failures: int
    patterns: dict[str, int] = Field(default_factory=dict)
    cases: list[FailureCase] = Field(default_factory=list)
    recommendation: str = ""
    note: str = (
        "Failure categories are inferred from observable evidence. "
        "They are likely explanations, not proven causal claims."
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def _observed_timeline(task: TaskResult) -> list[str]:
    lines: list[str] = []
    for step in task.trace.steps:
        mark = "x" if step.type is StepType.ERROR or step.error else "+"
        label = step.name or step.type.value
        if step.type is StepType.TOOL_CALL:
            lines.append(f"{mark} Tool call: {label}")
        elif step.type is StepType.TOOL_RESULT:
            lines.append(f"{mark} Tool result: {label}")
        elif step.type is StepType.LLM_CALL:
            lines.append(f"{mark} LLM call: {label}")
        elif step.type is StepType.RETRIEVAL:
            lines.append(f"{mark} Retrieval: {label}")
        elif step.type is StepType.FINAL_RESPONSE:
            lines.append(f"{mark} Final response")
        elif step.type is StepType.ERROR:
            lines.append(f"x Error: {step.error or label}")
        else:
            lines.append(f"{mark} {step.type.value}: {label}")
    if task.status == "error" and not any("Error" in line for line in lines):
        lines.append(f"x Agent error: {task.trace.error or 'unknown'}")
    if not task.success:
        lines.append("x Task marked FAILED by evaluators")
    return lines


def _no_recovery_after_error(task: TaskResult) -> bool:
    saw_error = False
    for step in task.trace.steps:
        if step.type is StepType.ERROR or step.error:
            saw_error = True
            continue
        if saw_error and step.type in {StepType.TOOL_CALL, StepType.LLM_CALL}:
            return False
    return saw_error


def classify_failure(task: TaskResult) -> FailureCase:
    observed = _observed_timeline(task)
    evidence: list[str] = []
    tools_used = task.trace.tool_names()
    expected: list[str] = []
    affected = list(task.capabilities)

    tool_eval = next((e for e in task.evaluations if e.evaluator == "tool_accuracy"), None)
    traj_eval = next((e for e in task.evaluations if e.evaluator == "trajectory"), None)
    ground_eval = next((e for e in task.evaluations if e.evaluator == "groundedness"), None)
    success_eval = next((e for e in task.evaluations if e.evaluator == "task_success"), None)

    if tool_eval:
        expected = list(tool_eval.metadata.get("required") or [])
        missing = tool_eval.metadata.get("missing") or []
        incorrect = tool_eval.metadata.get("incorrect") or []
        if missing:
            evidence.append(f"Missing required tools: {missing}")
        if incorrect:
            evidence.append(f"Unexpected tools: {incorrect}")
        if expected:
            evidence.append(f"expected_tools = {expected}")
            evidence.append(f"actual_tools = {tools_used}")

    def finish(
        category: str,
        *,
        confidence: float,
        inference: str,
        extra_evidence: list[str] | None = None,
    ) -> FailureCase:
        ev = list(evidence)
        if extra_evidence:
            ev.extend(extra_evidence)
        caps = affected
        if category == "tool_selection_failure" and "tool_selection" not in caps:
            caps = [*caps, "tool_selection"]
        if category == "error_recovery_failure" and "error_recovery" not in caps:
            caps = [*caps, "error_recovery"]
        return FailureCase(
            task_id=task.task_id,
            category=task.category,
            difficulty=task.difficulty,
            capabilities=task.capabilities,
            failure_category=category,
            confidence=confidence,
            observed=observed,
            evidence=ev,
            inference=inference,
            expected_tools=expected,
            actual_tools=tools_used,
            affected_capabilities=caps,
        )

    if task.status == "error":
        evidence.append(f"Agent raised/returned error: {task.trace.error or 'unknown'}")
        return finish(
            "error_recovery_failure",
            confidence=0.85,
            inference="Likely category: error recovery — the run ended in an error state.",
        )

    if _no_recovery_after_error(task):
        evidence.append("An ERROR step occurred and no subsequent tool/LLM call followed.")
        return finish(
            "error_recovery_failure",
            confidence=0.8,
            inference=(
                "Likely category: error recovery — a failure was visible in the trace "
                "but the agent did not attempt a follow-up action."
            ),
        )

    if tool_eval and not tool_eval.passed and (
        tool_eval.metadata.get("missing") or tool_eval.metadata.get("incorrect")
    ):
        return finish(
            "tool_selection_failure",
            confidence=0.85,
            inference="Likely category: tool selection — required tools were missing or wrong tools were used.",
        )

    if traj_eval and not traj_eval.passed:
        invalid = traj_eval.metadata.get("invalid_actions") or []
        redundant = traj_eval.metadata.get("redundant_actions") or 0
        if invalid:
            evidence.append(f"Invalid actions: {invalid}")
            return finish(
                "argument_failure" if any("arg" in str(x).casefold() for x in invalid) else "planning_failure",
                confidence=0.7,
                inference="Likely category: planning/arguments — trajectory contained invalid actions.",
            )
        if redundant:
            evidence.append(f"Redundant actions: {redundant}")
            return finish(
                "planning_failure",
                confidence=0.65,
                inference="Likely category: planning — redundant tool loops observed.",
            )

    if ground_eval and ground_eval.metadata.get("scored") and not ground_eval.passed:
        missing = ground_eval.metadata.get("missing") or []
        evidence.append(f"Missing citations: {missing}")
        return finish(
            "retrieval_failure",
            confidence=0.8,
            inference="Likely category: retrieval — required evidence was not cited in retrieve/read steps.",
        )

    if "state_tracking" in task.capabilities and success_eval and not success_eval.passed:
        evidence.append("Task tagged state_tracking failed after tool activity.")
        return finish(
            "state_tracking_failure",
            confidence=0.6,
            inference="Likely category: state tracking — multi-step state was not preserved correctly.",
        )

    if success_eval and not success_eval.passed:
        evidence.append(success_eval.explanation or "Task success evaluator failed")
        return finish(
            "answer_mismatch",
            confidence=0.75,
            inference="Likely category: answer mismatch — final output did not meet success criteria.",
        )

    evidence.append("Task failed without a more specific observable pattern")
    return finish(
        "other",
        confidence=0.4,
        inference="Likely category: other — insufficient evidence for a sharper label.",
    )


def autopsy(run: RunResult) -> AutopsyReport:
    failures = [t for t in run.tasks if not t.success]
    cases = [classify_failure(t) for t in failures]
    patterns = dict(Counter(c.failure_category for c in cases).most_common())
    top = next(iter(patterns), None)
    recommendation = ""
    if top == "tool_selection_failure":
        recommendation = "Investigate tool routing / planner tool choice."
    elif top == "retrieval_failure":
        recommendation = "Investigate retriever ranking and citation enforcement."
    elif top == "planning_failure":
        recommendation = "Investigate multi-step planning and redundant tool loops."
    elif top == "error_recovery_failure":
        recommendation = "Add recovery policy after tool/LLM errors."
    elif top == "state_tracking_failure":
        recommendation = "Persist intermediate state across tool steps."
    elif top == "answer_mismatch":
        recommendation = "Inspect final-answer formatting and success criteria."
    elif top:
        recommendation = f"Review failures labeled {top}."

    return AutopsyReport(
        run_id=run.run_id,
        agent_name=run.agent_name,
        total_failures=len(cases),
        patterns=patterns,
        cases=cases,
        recommendation=recommendation,
    )
