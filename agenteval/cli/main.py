"""CLI: run, compare, discover, autopsy, serve, init, test."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Annotated, Any, Optional

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table

from agenteval import __version__
from agenteval.adapters import resolve_agent
from agenteval.analysis.autopsy import autopsy
from agenteval.cli.report import render_autopsy, render_comparison, render_run
from agenteval.config import AgentEvalConfig
from agenteval.datasets.custom import create_dataset, list_datasets
from agenteval.discovery import discover
from agenteval.evaluators.registry import DEFAULT_EVALUATORS
from agenteval.inject import InjectPolicy, parse_inject
from agenteval.metrics.compare import compare_runs
from agenteval.robustness import parse_robustness
from agenteval.runner.executor import BenchmarkRunner
from agenteval.storage.sqlite import SQLiteStore

app = typer.Typer(
    name="agenteval",
    help="Evaluate, trace, benchmark, and diagnose AI agents.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _default_store(path: Path | None) -> SQLiteStore:
    return SQLiteStore(path or Path(".agenteval/runs.db"))


@app.callback()
def main() -> None:
    """AGENTEVAL — evaluation infrastructure for AI agents."""


@app.command()
def version() -> None:
    """Print the installed AGENTEVAL version."""
    console.print(f"agenteval {__version__}")


@app.command("init")
def init_config(
    force: Annotated[bool, typer.Option("--force", help="Overwrite existing config")] = False,
) -> None:
    """Create .agenteval/config.yaml in the current project."""
    path = Path(".agenteval/config.yaml")
    if path.exists() and not force:
        console.print(f"[yellow]Already exists:[/yellow] {path}")
        raise typer.Exit(0)
    found = discover()
    cfg = AgentEvalConfig()
    if found.agents:
        top = found.agents[0]
        cfg.agent.name = top.name
        cfg.agent.adapter = top.adapter
        cfg.agent.entrypoint = top.entrypoint
    cfg.save(path)
    console.print(f"[green]Wrote[/green] {path}")
    if found.agents:
        console.print(f"Connected agent: {cfg.agent.entrypoint} ({cfg.agent.adapter})")


@app.command("discover")
def discover_agents(
    root: Annotated[Path | None, typer.Option("--root", help="Workspace root")] = None,
) -> None:
    """Scan the workspace for agent entrypoints."""
    result = discover(root)
    console.print(f"\n[bold]AGENTEVAL discovery[/bold]  ({len(result.agents)} candidate(s))\n")
    if not result.agents:
        console.print("No agents detected. Use --agent module:attr or HTTP URL.")
        return
    table = Table()
    table.add_column("#")
    table.add_column("Name")
    table.add_column("Adapter")
    table.add_column("Entrypoint")
    table.add_column("Confidence", justify="right")
    for i, agent in enumerate(result.agents, start=1):
        table.add_row(str(i), agent.name, agent.adapter, agent.entrypoint, f"{agent.confidence:.2f}")
    console.print(table)
    if result.config_found:
        console.print(f"\nConfig: {result.config_path}")


@app.command()
def run(
    agent: Annotated[
        Optional[str],
        typer.Option("--agent", "-a", help="module:attr, path.py:attr, or http://..."),
    ] = None,
    dataset: Annotated[
        Optional[str],
        typer.Option("--dataset", "-d", help="Builtin name or JSON path"),
    ] = None,
    adapter: Annotated[Optional[str], typer.Option("--adapter", help="python|langgraph|http|openai|anthropic|mcp")] = None,
    evaluators: Annotated[
        Optional[str],
        typer.Option("--evaluators", "-e", help="Comma-separated evaluator names"),
    ] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Write JSON results")] = None,
    store: Annotated[Path | None, typer.Option("--store", help="SQLite path")] = None,
    trials: Annotated[int, typer.Option("--trials", help="Repeat full dataset this many times")] = 1,
    repeats: Annotated[int | None, typer.Option("--repeats", help="Alias for --trials")] = None,
    config: Annotated[Path | None, typer.Option("--config", help="Path to config.yaml")] = None,
    inject: Annotated[Optional[str], typer.Option("--inject", help="Fault modes: error,timeout,malformed,empty,delay")] = None,
    inject_rate: Annotated[float, typer.Option("--inject-rate", help="Fraction of tool calls to corrupt")] = 1.0,
    robustness: Annotated[Optional[str], typer.Option("--robustness", help="paraphrase,noise,case or 'all'")] = None,
) -> None:
    """Run an agent against a dataset and print a scorecard."""
    cfg = AgentEvalConfig.load(config)
    resolved = resolve_agent(agent=agent, adapter=adapter or cfg.agent.adapter, config=cfg if not agent else None)
    ds = dataset or cfg.benchmark.dataset
    names = (
        [x.strip() for x in evaluators.split(",") if x.strip()]
        if evaluators
        else list(cfg.benchmark.evaluators or DEFAULT_EVALUATORS)
    )
    n_trials = repeats if repeats is not None else (trials if trials > 1 else cfg.benchmark.trials)
    persist = _default_store(store)
    runner = BenchmarkRunner(evaluators=names, persist=persist)
    inject_modes = parse_inject(inject) if inject else list(cfg.benchmark.inject)
    inject_policy = (
        InjectPolicy(modes=inject_modes, rate=inject_rate if inject else cfg.benchmark.inject_rate)
        if inject_modes
        else None
    )
    robustness_kinds = parse_robustness(robustness) if robustness else list(cfg.benchmark.robustness)

    console.print("\n[bold]AGENTEVAL[/bold]")
    console.print(
        f"Running [cyan]{resolved.name}[/cyan] on [cyan]{ds}[/cyan]  "
        f"(trials={n_trials})...\n"
    )

    with Progress(
        TextColumn("{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console,
    ) as progress:
        bar = progress.add_task("Evaluating", total=1)

        def on_progress(done: int, total: int, _task: Any) -> None:
            progress.update(bar, completed=done, total=total)

        result = asyncio.run(
            runner.run(
                resolved,
                ds,
                trials=max(1, n_trials),
                on_progress=on_progress,
                inject=inject_policy,
                robustness=robustness_kinds or None,
            )
        )

    render_run(console, result)
    out = output or persist.result_path_for(result.run_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
    console.print(f"\nResults: {out}")


@app.command()
def compare(
    baseline: Annotated[str, typer.Argument(help="Baseline run id or JSON path")],
    candidate: Annotated[str, typer.Argument(help="Candidate run id or JSON path")],
    store: Annotated[Path | None, typer.Option("--store")] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    fail_on_regression: Annotated[bool, typer.Option("--fail-on-regression")] = False,
) -> None:
    """Compare two evaluation runs."""
    persist = _default_store(store)
    left = persist.load_run(baseline)
    right = persist.load_run(candidate)
    cfg = AgentEvalConfig.load()
    report = compare_runs(left, right, regression_threshold=cfg.regression.max_success_drop)
    render_comparison(console, report)
    if output:
        output.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    if fail_on_regression and report.regression_detected:
        raise typer.Exit(code=1)


@app.command("autopsy")
def autopsy_run(
    run_id: Annotated[str, typer.Argument(help="Run id or JSON path")],
    store: Annotated[Path | None, typer.Option("--store")] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
) -> None:
    """Failure autopsy for a completed run."""
    persist = _default_store(store)
    result = persist.load_run(run_id)
    report = autopsy(result)
    render_autopsy(console, report)
    if output:
        output.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")


@app.command("test")
def regression_test(
    agent: Annotated[Optional[str], typer.Option("--agent", "-a")] = None,
    dataset: Annotated[Optional[str], typer.Option("--dataset", "-d")] = None,
    baseline: Annotated[Optional[str], typer.Option("--baseline", help="Baseline run id/path")] = None,
    trials: Annotated[int, typer.Option("--trials")] = 1,
    store: Annotated[Path | None, typer.Option("--store")] = None,
    config: Annotated[Path | None, typer.Option("--config")] = None,
) -> None:
    """CI regression gate: run eval and fail if success drops vs baseline."""
    cfg = AgentEvalConfig.load(config)
    resolved = resolve_agent(agent=agent, adapter=cfg.agent.adapter, config=cfg if not agent else None)
    ds = dataset or cfg.benchmark.dataset
    persist = _default_store(store)
    runner = BenchmarkRunner(evaluators=cfg.benchmark.evaluators, persist=persist)
    result = asyncio.run(runner.run(resolved, ds, trials=max(1, trials or cfg.benchmark.trials)))
    render_run(console, result)

    base_ref = baseline or cfg.regression.baseline
    if not base_ref:
        console.print("[yellow]No baseline configured — run recorded, gate skipped.[/yellow]")
        raise typer.Exit(0)

    left = persist.load_run(base_ref)
    report = compare_runs(left, result, regression_threshold=cfg.regression.max_success_drop)
    render_comparison(console, report)
    if report.regression_detected:
        console.print("\n[red]REGRESSION DETECTED — evaluation gate failed[/red]")
        raise typer.Exit(1)
    console.print("\n[green]No regression — gate passed[/green]")


@app.command()
def serve(
    host: Annotated[str, typer.Option("--host")] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port")] = 8765,
    store: Annotated[Path | None, typer.Option("--store")] = None,
) -> None:
    """Local JSON API for the VS Code / Antigravity extension."""
    from agenteval.server.app import run_server

    run_server(host=host, port=port, store_path=store)


@app.command("list-runs")
def list_runs(
    store: Annotated[Path | None, typer.Option("--store")] = None,
    limit: Annotated[int, typer.Option("--limit")] = 20,
) -> None:
    """List recent evaluation runs."""
    persist = _default_store(store)
    rows = persist.list_runs(limit=limit)
    table = Table(title="Recent runs")
    table.add_column("Run")
    table.add_column("Agent")
    table.add_column("Dataset")
    table.add_column("Success", justify="right")
    for row in rows:
        rate = row.get("success_rate")
        table.add_row(
            row["run_id"],
            row["agent_name"],
            row["dataset"],
            f"{rate * 100:.1f}%" if rate is not None else "n/a",
        )
    console.print(table)


@app.command("new-dataset")
def new_dataset(
    name: Annotated[str, typer.Argument(help="Dataset slug, e.g. my-agent-tasks")],
) -> None:
    """Create a custom JSONL dataset under .agenteval/datasets/."""
    path = create_dataset(name)
    console.print(f"[green]Created[/green] {path}")
    console.print(f"Edit {path / 'tasks.jsonl'} then run with --dataset {path.name}")


@app.command("datasets")
def datasets_cmd() -> None:
    """List builtin and local custom datasets."""
    rows = list_datasets()
    table = Table(title="Datasets")
    table.add_column("Name")
    table.add_column("Source")
    table.add_column("Tasks", justify="right")
    table.add_column("Version")
    for row in rows:
        table.add_row(
            str(row.get("name")),
            str(row.get("source")),
            "—" if row.get("tasks") is None else str(row.get("tasks")),
            str(row.get("version") or "—"),
        )
    console.print(table)
