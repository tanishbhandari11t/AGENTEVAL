# Metrics

## Primary

- **Success rate** — fraction of tasks where `task_success` passed
- **Tool accuracy** — mean tool-selection / tool-success score
- **Trajectory** — mean trajectory quality score
- **Groundedness** — mean citation score (only tasks with `required_evidence`)

## Efficiency

- **Avg / P50 / P95 latency** — from trace wall-clock
- **Avg tokens / cost** — from recorded usage; if no tokens were recorded, reported as **unavailable** (not `$0.00`)

## Repeated trials

```bash
python -m agenteval run --agent ... --dataset ... --trials 5
```

Runs the full dataset N times. Metrics include:

- `success_rate_mean`
- `success_rate_std`
- `success_rate_ci95` — bootstrap 95% interval over trial (or task) rates

## Bootstrap CI

Resample observed rates with replacement, compute percentile interval. Seeded for reproducibility. This is a **descriptive** uncertainty estimate, not a license to over-claim significance.

## Capability / category rollups

Every task tags `capabilities` and `category`. Runs report success by both, so you can see *what* got better — not only the headline rate.

## Compare

`agenteval compare A B` reports absolute Δ, improved/regressed/unchanged task IDs, and category/capability deltas.
