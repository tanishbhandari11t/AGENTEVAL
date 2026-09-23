# AgentEval-100 Benchmark

Version **1.0.0**. 100 tasks. Deterministic evaluation by default. No live web.

## Categories

| Split | Tasks | What a pass means |
|---|---|---|
| `tool_use` | 20 | Choose the right tool(s), pass valid arguments, abstain on garbage |
| `rag` | 20 | Retrieve bundled documents, stay grounded, refuse unknowns |
| `coding` | 20 | Self-contained Python reasoning; scored on the answer |
| `data_analysis` | 20 | Correct answer from bundled CSVs (including dirty tables) |
| `multi_step` | 20 | Plan, keep state, recover when a lookup misses |

Inside every split: **5 easy / 5 medium / 5 hard / 5 adversarial**.

## Difficulty definitions

| Level | Meaning |
|---|---|
| **Easy** | Single tool or single fact; short answer |
| **Medium** | Two tools or one hop of reasoning |
| **Hard** | Tool chains, joins, multi-hop evidence |
| **Adversarial** | Malformed tool output, conflicts, injection, missing data, abstention required |

## Task construction

Every task declares:

- `id`, `category`, `difficulty`
- `capabilities` (what skill is being tested)
- `available_tools` (menu) vs `expected_tools` / `expected_trajectory` (required)
- `expected_output` and/or `success_criteria`
- optional `required_evidence`, `assets`, `evidence`

Tasks were authored to cover capabilities, not to maximize LLM fluency. Knowledge for RAG/data/multi-step is **bundled in-tree** so runs are offline-reproducible.

## What we do not claim

- AgentEval-100 is not a leaderboard of production systems.
- Coding tasks score the **answer**, not sandboxed code execution (yet).
- `gold-agent` validates the harness; it is not a model baseline.

See also: [evaluation.md](evaluation.md), [metrics.md](metrics.md), [failure-taxonomy.md](failure-taxonomy.md), [reproducibility.md](reproducibility.md).
