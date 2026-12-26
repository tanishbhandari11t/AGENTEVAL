"""Run an agent over a dataset, collect traces, and score them."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from agenteval.analysis.autopsy import autopsy
from agenteval.core.agent import Agent, invoke_on_task
from agenteval.core.experiment import build_experiment_meta, collect_environment
from agenteval.core.pricing import estimate_cost
from agenteval.core.result import RunResult, TaskResult
from agenteval.core.task import Task, _current_task
from agenteval.core.trace import StepType, Tracer
from agenteval.datasets.loader import load_dataset
from agenteval.datasets.schema import Dataset
from agenteval.evaluators.base import Evaluator
from agenteval.evaluators.registry import resolve_evaluators
from agenteval.inject import InjectPolicy, injection_summary, parse_inject, start_injection, stop_injection
from agenteval.metrics.aggregation import aggregate_run
from agenteval.metrics.stats import enrich_with_statistics
from agenteval.robustness import expand_robustness, parse_robustness, robustness_metrics

ProgressCallback = Callable[[int, int, Task], None]


class BenchmarkRunner:
    def __init__(
        self,
        *,
        evaluators: list[str] | list[Evaluator] | None = None,
        persist: Any | None = None,
        adapter: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.evaluators = resolve_evaluators(evaluators)
        self.persist = persist
        self.tracer = Tracer()
        self.adapter = adapter
        self.config = config or {}

    async def run(
        self,
        agent: Agent,
        dataset: str | Dataset | list[Task],
        *,
        repeats: int | None = None,
        trials: int | None = None,
        on_progress: ProgressCallback | None = None,
        run_id: str | None = None,
        with_autopsy: bool = True,
        inject: InjectPolicy | str | list[str] | dict[str, Any] | None = None,
        robustness: str | list[str] | bool | None = None,
    ) -> RunResult:
        n = max(1, trials if trials is not None else (repeats if repeats is not None else 1))
        loaded = load_dataset(dataset)
        kinds = parse_robustness(robustness)
        if kinds:
            loaded = expand_robustness(loaded, kinds)
        policy = _coerce_inject(inject)
        inject_token = start_injection(policy)
        try:
            return await self._run_loaded(
                agent,
                loaded,
                n=n,
                on_progress=on_progress,
                run_id=run_id,
                with_autopsy=with_autopsy,
                kinds=kinds,
            )
        finally:
            stop_injection(inject_token)
            closer = getattr(agent, "close", None)
            if callable(closer):
                closer()

    async def _run_loaded(
        self,
        agent: Agent,
        loaded: Dataset,
        *,
        n: int,
        on_progress: ProgressCallback | None,
        run_id: str | None,
        with_autopsy: bool,
        kinds: list[str],
    ) -> RunResult:
        rid = run_id or uuid.uuid4().hex[:12]
        agent_name = getattr(agent, "name", agent.__class__.__name__)
        adapter = self.adapter or getattr(agent, "adapter_name", None) or type(agent).__name__
        env = collect_environment()
        env["trials"] = n
        meta = build_experiment_meta(
            run_id=rid,
            agent_name=agent_name,
            dataset=loaded.name,
            dataset_version=loaded.version,
            trials=n,
            adapter=str(adapter),
            config=self.config,
        )
        result = RunResult(
            run_id=rid,
            agent_name=agent_name,
            dataset=loaded.name,
            dataset_version=loaded.version,
            started_at=datetime.now(timezone.utc),
            environment=env,
            experiment=meta.to_dict(),
            adapter=str(adapter),
            trials=n,
            config=self.config,
        )

        planned: list[Task] = []
        for _ in range(n):
            planned.extend(loaded.tasks)
        total = len(planned)
        for index, task in enumerate(planned, start=1):
            result.tasks.append(await self._run_one(agent, task))
            if on_progress is not None:
                on_progress(index, total, task)

        for task in result.tasks:
            if task.trace.model:
                result.model = task.trace.model
                result.experiment["model"] = task.trace.model
                break

        result.ended_at = datetime.now(timezone.utc)
        result.metrics = aggregate_run(result.tasks)
        result.metrics = enrich_with_statistics(result.metrics, result.tasks, trials=n)
        result.metrics.update(robustness_metrics(result.tasks))
        injection = injection_summary()
        if injection:
            result.metrics["injection"] = injection
            result.config = {**result.config, "inject": injection, "robustness": kinds}
        elif kinds:
            result.config = {**result.config, "robustness": kinds}
        if with_autopsy:
            report = autopsy(result)
            result.metrics["failures"] = report.total_failures
            result.metrics["failure_patterns"] = report.patterns
            result.metrics["autopsy_recommendation"] = report.recommendation
        if self.persist is not None:
            self.persist.save_run(result)
        return result

    async def _run_one(self, agent: Agent, task: Task) -> TaskResult:
        agent_name = getattr(agent, "name", agent.__class__.__name__)
        span = self.tracer.start_trace(task.id, agent_name=agent_name)
        output: Any = None
        status = "success"
        token = _current_task.set(task)
        with span as trace:
            try:
                output = await invoke_on_task(agent, task)
                trace.record(
                    StepType.FINAL_RESPONSE,
                    name="final",
                    output=_as_output(output),
                )
                if trace.estimated_cost <= 0.0 and (trace.input_tokens or trace.output_tokens):
                    trace.estimated_cost = estimate_cost(
                        trace.input_tokens,
                        trace.output_tokens,
                        model=trace.model,
                    )
                trace.finish(status="success", final_answer=output)
            except Exception as exc:  # noqa: BLE001
                status = "error"
                trace.record(StepType.ERROR, name="agent.run", error=str(exc))
                trace.finish(status="error", error=str(exc))
                output = None
            finally:
                _current_task.reset(token)

        evaluations = [evaluator.evaluate(task, trace, output) for evaluator in self.evaluators]
        return TaskResult(
            task_id=task.id,
            status=status,
            output=output,
            trace=trace,
            evaluations=evaluations,
            category=task.category.value if task.category else None,
            difficulty=task.difficulty.value if task.difficulty else None,
            capabilities=list(task.capabilities),
            metadata=dict(task.metadata),
        )


def _coerce_inject(inject: InjectPolicy | str | list[str] | dict[str, Any] | None) -> InjectPolicy | None:
    if inject is None:
        return None
    if isinstance(inject, InjectPolicy):
        return inject
    if isinstance(inject, dict):
        modes = parse_inject(inject.get("modes") or inject.get("inject"))
        return InjectPolicy(modes=modes, rate=float(inject.get("rate", 1.0))) if modes else None
    modes = parse_inject(inject)
    return InjectPolicy(modes=modes) if modes else None


def _as_output(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {"answer": value}
