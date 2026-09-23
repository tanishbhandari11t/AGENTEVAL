"""Statistical trials, reference agents, telemetry honesty."""

from __future__ import annotations

from agenteval import Task, evaluate
from agenteval.metrics.stats import bootstrap_ci, stdev
from examples.gold_agent import GoldAgent
from examples.stochastic_agent import StochasticAgent
from examples.weak_agent import WeakAgent


def test_stochastic_trials_produce_ci() -> None:
    agent = StochasticAgent(p_success=0.7, seed=42)
    tasks = [
        Task(id=f"t{i}", input=f"q{i}", expected_output="yes")
        for i in range(20)
    ]
    result = evaluate(agent=agent, dataset=tasks, evaluators=["task_success"], trials=5)
    assert result.metrics["trials"] == 5
    assert result.metrics["tasks"] == 100
    ci = result.metrics["success_rate_ci95"]
    assert ci["low"] is not None and ci["high"] is not None
    assert ci["low"] <= result.metrics["success_rate"] <= ci["high"]
    assert result.metrics["success_rate_std"] is not None


def test_bootstrap_ci_bounds() -> None:
    values = [0.6, 0.7, 0.65, 0.8, 0.55]
    m, low, high = bootstrap_ci(values, samples=500)
    assert m is not None and low is not None and high is not None
    assert low <= m <= high
    assert stdev(values) is not None


def test_gold_beats_weak_on_sample() -> None:
    gold = evaluate(
        agent=GoldAgent(),
        dataset="sample",
        evaluators=["task_success", "tool_accuracy"],
    )
    weak = evaluate(
        agent=WeakAgent(),
        dataset="sample",
        evaluators=["task_success", "tool_accuracy"],
    )
    assert gold.metrics["success_rate"] > weak.metrics["success_rate"]
    assert gold.metrics["success_rate"] == 1.0


def test_cost_unavailable_for_toy_agents() -> None:
    result = evaluate(
        agent=WeakAgent(),
        dataset=[Task(id="a", input="q", expected_output="x")],
        evaluators=["task_success", "cost"],
    )
    assert result.metrics.get("avg_cost_available") is False
    assert result.metrics.get("avg_cost") is None


def test_experiment_metadata_present() -> None:
    result = evaluate(
        agent=GoldAgent(),
        dataset=[Task(id="a", input="capital of France?", expected_output="Paris")],
        evaluators=["task_success"],
        trials=2,
    )
    assert result.experiment.get("run_id") == result.run_id
    assert result.experiment.get("trials") == 2
    assert result.experiment.get("evaluator_version")
    assert result.trials == 2
