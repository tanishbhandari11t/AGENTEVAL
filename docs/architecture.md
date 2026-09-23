# Architecture

```
Agent  →  Adapter  →  Benchmark  →  Trace  →  Evaluators  →  Metrics
                                              ↓
                                         Failure Autopsy
                                              ↓
                                    Experiment Store (SQLite + JSON)
                                              ↓
                              Compare / Regression / CI / Extension API
```

## Layers

| Layer | Role |
|---|---|
| **Core** | `Agent`, `Task`, `Trace`, decorators (`@trace_tool`, `@trace_llm`) |
| **Adapters** | Python callable, LangGraph, HTTP, OpenAI, Anthropic |
| **Benchmark** | AgentEval-100 + smaller fixtures (`sample`, category splits) |
| **Evaluators** | Deterministic first; optional LLM judge with calibration hooks |
| **Runner** | Trials, bootstrap CIs, experiment metadata |
| **Analysis** | Autopsy (Observed → Evidence → Inference), compare |
| **Storage** | `.agenteval/runs.db` + JSON result files |
| **CLI / serve** | Human + IDE clients over the same engine |
| **Extension** | Thin VS Code / Antigravity UX (~30%) |

AGENTEVAL does **not** ship a production agent. Reference agents under `examples/` validate the harness only.
