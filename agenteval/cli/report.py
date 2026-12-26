"""Terminal scorecards for runs, comparisons, and autopsies."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from agenteval.analysis.autopsy import AutopsyReport
from agenteval.core.result import RunResult
from agenteval.metrics.compare import ComparisonResult


def render_run(console: Console, result: RunResult) -> None:
    metrics = result.metrics
    title = "AGENTEVAL-100" if "100" in (result.dataset or "") else "AGENTEVAL"
    console.print()
    console.print(f"[bold]{title}[/bold]")
    console.print(
        f"Agent  {result.agent_name}    Dataset  {result.dataset} v{result.dataset_version or '?'}"
    )
    if metrics.get("trials", 1) > 1:
        console.print(f"Trials {metrics['trials']}    {metrics.get('success_rate_display', '')}")
    console.print()

    by_category = metrics.get("by_category") or {}
    if by_category:
        split = Table(show_header=True, box=None, pad_edge=False)
        split.add_column("Split")
        split.add_column("Done", justify="right")
        split.add_column("Success", justify="right")
        for name, stats in by_category.items():
            split.add_row(
                name.replace("_", " ").title(),
                f"{stats['tasks']}/{stats['tasks']}",
                f"{stats['success_rate'] * 100:.1f}%",
            )
        split.add_row(
            "Total",
            f"{metrics.get('tasks', 0)}/{metrics.get('tasks', 0)}",
            f"{metrics.get('success_rate', 0) * 100:.1f}%",
        )
        console.print(split)
        console.print()

    table = Table(show_header=False, box=None, pad_edge=False)
    table.add_column(style="bold")
    table.add_column(justify="right")
    table.add_row("Success", f"{metrics.get('success_rate', 0) * 100:.1f}%")
    if metrics.get("tool_accuracy") is not None:
        table.add_row("Tool Accuracy", f"{metrics['tool_accuracy'] * 100:.1f}%")
    if metrics.get("trajectory") is not None:
        table.add_row("Trajectory", f"{metrics['trajectory'] * 100:.1f}%")
    if metrics.get("groundedness") is not None:
        table.add_row("Groundedness", f"{metrics['groundedness'] * 100:.1f}%")
    if metrics.get("avg_latency_s") is not None:
        table.add_row("Avg Latency", f"{metrics['avg_latency_s']:.2f}s")
    if metrics.get("p95_latency_s") is not None:
        table.add_row("P95 Latency", f"{metrics['p95_latency_s']:.2f}s")
    if metrics.get("avg_tokens") is not None:
        table.add_row("Avg Tokens", f"{metrics['avg_tokens']:,.0f}")
    else:
        table.add_row("Avg Tokens", "unavailable")
    if metrics.get("avg_cost_available") is False or metrics.get("avg_cost") is None:
        table.add_row("Avg Cost", "unavailable")
    elif metrics.get("avg_cost") is not None:
        table.add_row("Avg Cost", f"${metrics['avg_cost']:.4f}")
    if metrics.get("robustness_drop") is not None:
        table.add_row("Robustness drop", f"{metrics['robustness_drop'] * 100:.1f}%")
        table.add_row(
            "Perturbed success",
            f"{metrics.get('robustness_perturbed_success', 0) * 100:.1f}%",
        )
    injection = metrics.get("injection") or {}
    if injection:
        table.add_row("Injected tool faults", str(injection.get("injected", 0)))
    console.print(table)

    patterns = metrics.get("failure_patterns") or {}
    if patterns:
        console.print()
        console.print("[bold]Failure patterns[/bold]")
        for name, count in patterns.items():
            console.print(f"  {name:<28} {count}")

    by_capability = metrics.get("by_capability") or {}
    if by_capability:
        console.print()
        console.print("[bold]Capability report[/bold]")
        cap = Table(show_header=False, box=None, pad_edge=False)
        cap.add_column()
        cap.add_column(justify="right")
        for name, stats in by_capability.items():
            bar = "#" * round(stats["success_rate"] * 18)
            cap.add_row(f"{name:<22} {bar:<18}", f"{stats['success_rate'] * 100:.0f}%")
        console.print(cap)

    env = result.environment
    console.print()
    console.print(
        f"Run ID: {result.run_id}    Git: {env.get('git_commit') or 'n/a'}    "
        f"Evaluators: {env.get('evaluator_version', '?')}"
    )


def render_comparison(console: Console, report: ComparisonResult) -> None:
    console.print()
    console.print("[bold]AGENTEVAL COMPARISON[/bold]")
    console.print(f"{report.baseline_agent} ({report.baseline_id})  ->  {report.candidate_agent} ({report.candidate_id})")
    console.print()

    table = Table()
    table.add_column("Metric")
    table.add_column("Baseline", justify="right")
    table.add_column("Candidate", justify="right")
    table.add_column("Delta", justify="right")
    for item in report.metrics:
        table.add_row(
            item.metric,
            _fmt(item.baseline, item.metric),
            _fmt(item.candidate, item.metric),
            _fmt_delta(item.delta, item.metric, item.improved),
        )
    console.print(table)

    if report.by_category:
        console.print()
        console.print("[bold]By category[/bold]")
        cat = Table()
        cat.add_column("Category")
        cat.add_column("Baseline", justify="right")
        cat.add_column("Candidate", justify="right")
        cat.add_column("Delta", justify="right")
        for name, stats in report.by_category.items():
            cat.add_row(
                name,
                _pct(stats.get("baseline")),
                _pct(stats.get("candidate")),
                _fmt_delta(stats.get("delta"), "success_rate", (stats.get("delta") or 0) > 0),
            )
        console.print(cat)

    console.print()
    console.print(
        f"Improved: {len(report.improved_tasks)}   "
        f"Regressed: {len(report.regressed_tasks)}   "
        f"Unchanged: {len(report.unchanged_tasks)}"
    )
    if report.regression_detected:
        console.print("[red]REGRESSION DETECTED[/red]")
    else:
        console.print("[green]No success-rate regression[/green]")


def render_autopsy(console: Console, report: AutopsyReport) -> None:
    console.print()
    console.print("[bold]FAILURE AUTOPSY[/bold]")
    console.print(f"Run {report.run_id}  ·  {report.agent_name}")
    console.print(f"Failures: {report.total_failures}")
    console.print(f"[dim]{report.note}[/dim]")
    console.print()
    for name, count in report.patterns.items():
        bar = "#" * min(count, 20)
        console.print(f"  {name:<28} {bar} {count}")
    if report.recommendation:
        console.print()
        console.print(f"Recommendation: {report.recommendation}")
    if report.cases:
        console.print()
        console.print("[bold]Cases[/bold]")
        for case in report.cases[:8]:
            console.print()
            console.print(f"  Task: {case.task_id}")
            console.print(f"  Likely category: {case.failure_category}  (confidence {case.confidence:.2f})")
            if case.observed:
                console.print("  Observed:")
                for line in case.observed[:8]:
                    console.print(f"    {line}")
            if case.evidence:
                console.print("  Evidence:")
                for line in case.evidence[:4]:
                    console.print(f"    - {line}")
            if case.inference:
                console.print(f"  Inference: {case.inference}")
            if case.affected_capabilities:
                console.print(f"  Affected: {', '.join(case.affected_capabilities)}")


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def _fmt(value: float | None, metric: str) -> str:
    if value is None:
        return "n/a"
    if metric in {"avg_latency_s"}:
        return f"{value:.2f}s"
    if metric in {"avg_cost"}:
        return f"${value:.4f}"
    if metric in {"avg_tokens"}:
        return f"{value:,.0f}"
    if value <= 1.0:
        return f"{value * 100:.1f}%"
    return f"{value:.3f}"


def _fmt_delta(delta: float | None, metric: str, improved: bool | None) -> str:
    if delta is None:
        return "n/a"
    sign = "+" if delta > 0 else ""
    if metric in {"avg_latency_s"}:
        text = f"{sign}{delta:.2f}s"
    elif metric in {"avg_cost"}:
        text = f"{sign}${delta:.4f}"
    elif metric in {"avg_tokens"}:
        text = f"{sign}{delta:,.0f}"
    elif abs(delta) <= 1.5:
        text = f"{sign}{delta * 100:.1f}%"
    else:
        text = f"{sign}{delta:.3f}"
    if improved is True:
        return f"{text} ^"
    if improved is False:
        return f"{text} v"
    return text
