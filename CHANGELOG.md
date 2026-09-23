# Changelog

## 0.4.0 — Production-ready evaluation infrastructure

### Added
- Reference agents: `weak_agent`, `tool_agent`, `rag_agent`, `multi_step_agent`, `stochastic_agent`, `http_agent`
- Failure autopsy with **Observed → Evidence → Likely inference** separation
- Experiment metadata on every run (adapter, trials, git, evaluator version, config)
- Bootstrap CIs and trial statistics (`--trials`)
- Honest telemetry: cost/tokens reported as **unavailable** when unused
- Methodology docs: evaluation, metrics, failure taxonomy, reproducibility
- Expanded test suite (50+ tests)
- CI workflow with evaluation artifact upload
- `scripts/verify_install.py` clean-path checker

### Changed
- Cost evaluator no longer pretends `$0.00` when no usage was recorded
- CLI reports print unavailable cost/tokens clearly
- Discovery skips package/test internals; prefers project `examples/`

### Notes
- RepoRepair is **not** integrated — AGENTEVAL evaluates any agent via adapters
- `gold-agent` remains a harness validator, not a model baseline

## 0.3.0

Adapters, discover/init, compare, autopsy, local API, VS Code extension scaffold, AgentEval-100.

## 0.2.0

AgentEval-100 benchmark + capability reporting.

## 0.1.0

Core SDK, tracing, evaluators, CLI.
