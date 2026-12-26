# Custom datasets

AgentEval-100 is a **harness**. It proves the evaluator can tell a strong agent from a weak one. It is not your product spec.

Use a custom dataset when you need to answer: *does this agent do the job my users actually ask?*

## Why this helps

- You keep gold answers, expected tools, and match rules next to the repo
- Runs stay comparable (`compare`, `test`, autopsy) because the dataset is versioned JSONL
- The IDE **New Custom Dataset** command writes the same layout the CLI uses

## Create and run

```bash
pip install agenteval
python -m agenteval new-dataset my-agent-tasks
python -m agenteval datasets
```

This writes:

```
.agenteval/datasets/my-agent-tasks/
  tasks.jsonl
  manifest.json
  README.md
```

Each JSONL line is one task:

```json
{"id": "t1", "input": "Refund window for order 19?", "expected_output": "30", "tools": ["lookup_order"], "match_mode": "contains"}
```

Useful fields: `id`, `input`, `expected_output`, `tools`, `expected_trajectory`, `match_mode` (`exact` / `contains` / `regex`), `success_criteria`, `evidence`.

```bash
python -m agenteval run --agent your.module:agent --dataset my-agent-tasks
python -m agenteval run --agent your.module:agent --dataset my-agent-tasks --inject error
python -m agenteval run --agent your.module:agent --dataset my-agent-tasks --robustness paraphrase,noise
```

## What to put in the suite

| Goal | Dataset shape |
|---|---|
| Support / ops agent | Real tickets + expected policy answers |
| RAG over internal docs | Questions + required evidence snippets |
| Tool-using agent | Prompts + `tools` / `expected_trajectory` |
| Safety / abstention | Unanswerable or injected prompts that must **not** invent facts |

Loader search order: explicit path, builtin package data, `datasets/`, `.agenteval/datasets/`.
