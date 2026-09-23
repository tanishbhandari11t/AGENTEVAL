# Reproducibility

Every run persists an **experiment** record:

| Field | Source |
|---|---|
| `run_id` | Generated |
| `timestamp` | `started_at` / `ended_at` |
| `agent_name` | Agent |
| `adapter` | Adapter class / config |
| `dataset` / `dataset_version` | Benchmark manifest |
| `model` | From LLM trace steps when present |
| `git_commit` | `git rev-parse` when available |
| `evaluator_version` | Package version |
| `trials` | CLI / config |
| `config` | Optional `.agenteval/config.yaml` snapshot |
| `environment` | Python version, platform |

Artifacts:

- SQLite index: `.agenteval/runs.db`
- Full JSON: `.agenteval/results/<run_id>.json`

## Reproduce a run

1. Note `dataset`, `dataset_version`, `evaluator_version`, `git_commit`, `trials`, agent entrypoint from the JSON.
2. Check out the same commit (or note drift).
3. Re-run with the same agent + dataset + trials.
4. Compare with `agenteval compare`.

## Benchmark versioning

AgentEval-100 uses `manifest.json` → `version`. Changing tasks bumps the dataset version. Do not silently edit published task IDs.

## Limitations

- Toy agents often have **unavailable** cost/tokens — that is honest.
- Offline hallucination checks are lexical, not semantic entailment.
- Coding tasks do not execute arbitrary generated code in a sandbox (v0.4).
- Stochastic agents need enough trials for CIs to be meaningful.
