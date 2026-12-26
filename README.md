<p align="center">
  <img src="assets/logo.jpg" alt="AGENTEVAL" width="280" />
</p>

# AGENTEVAL

**Build agents. Evaluate agents. Understand failures. Prevent regressions.**

Open-source evaluation infrastructure for AI agents. Current release: **v0.5.0**.

```
Agent → Adapter → Benchmark → Trace → Evaluation → Autopsy → Compare → Regression
```

The extension is the **interface**. The Python engine is the **product**.
AGENTEVAL evaluates **any** agent through adapters — it does not embed a specific coding agent.

---

## What's new in v0.5.0

v0.5.0 is about getting off the install wall and evaluating **your** agent, not only the bundled demo.

| Added | Why it helps | What you use it for |
|---|---|---|
| **PyPI + Install Engine** | `pip install agenteval` instead of cloning and editable-installing from the repo | First-run setup on a laptop, CI, or the IDE command palette |
| **Custom datasets** | AgentEval-100 is a harness. Product quality lives in tasks you own | Support bots, RAG over your docs, internal tool agents, internship/project evals |
| **Fault injection** | Break `@trace_tool` calls on purpose (`error`, `timeout`, `malformed`, `empty`, `delay`) | See whether the agent retries, abstains, or hallucinates when a tool fails |
| **Robustness** | Re-run the same tasks with paraphrase / noise / case changes | Catch agents that only work on the exact prompt wording |
| **MCP adapter** | Talk to an MCP stdio server as a normal eval target | Score Cursor/Claude/custom MCP agents without rewriting them as Python classes |

```bash
pip install agenteval
python -m agenteval new-dataset my-agent-tasks
python -m agenteval run --agent your.module:agent --dataset my-agent-tasks
python -m agenteval run --agent your.module:agent --dataset my-agent-tasks --inject error
python -m agenteval run --agent your.module:agent --dataset my-agent-tasks --robustness paraphrase,noise
python -m agenteval run --adapter mcp --agent "py -3 path/to/mcp_server.py" --dataset my-agent-tasks
```

Deep dives: [custom datasets](docs/custom-datasets.md) · [fault injection](docs/fault-injection.md) · [MCP](docs/mcp.md) · [changelog](CHANGELOG.md)

---

## What it does

AGENTEVAL runs your agent against a fixed benchmark, records what the agent actually did (tools, messages, latency — not private chain-of-thought), scores that run with evaluators, and stores the experiment so you can compare versions and catch regressions.

In practice it answers:

| Question | How AGENTEVAL helps |
|---|---|
| Does my agent solve the tasks? | Success rate on AgentEval-100 **or your own JSONL dataset** |
| Where does it break? | Failure autopsy: observed facts → evidence → likely category |
| Did this change help or hurt? | `compare` between two runs (improved / regressed / unchanged tasks) |
| Does it survive messy inputs? | `--robustness paraphrase,noise,case` and `robustness_drop` |
| Does it survive broken tools? | `--inject error,timeout,malformed,empty,delay` |
| Can I score an MCP agent? | `--adapter mcp` over stdio JSON-RPC |
| Is the score noise? | `--trials` + bootstrap confidence intervals |
| Can CI block a bad PR? | `agenteval test` / GitHub Action with a max success-rate drop |

It is **not** another agent framework and **not** a dashboard-first product. It is evaluation infrastructure you wire to agents you already build.

---

## How it works

```
┌──────────┐    ┌──────────┐    ┌─────────────┐    ┌─────────┐
│  Agent   │───▶│ Adapter  │───▶│  Benchmark  │───▶│  Trace  │
│ (yours)  │    │ Python / │    │ AgentEval-  │    │ tools,  │
│          │    │ MCP / …  │    │ 100 / yours │    │ timings │
└──────────┘    └──────────┘    └─────────────┘    └────┬────┘
                                                       │
                                                       ▼
┌──────────┐    ┌──────────┐    ┌─────────────┐    ┌─────────┐
│ Compare  │◀───│  Store   │◀───│  Autopsy    │◀───│Evaluate │
│ / CI     │    │ JSON+DB  │    │ Observed →  │    │ metrics │
│ gate     │    │ metadata │    │ Inference   │    │ + CIs   │
└──────────┘    └──────────┘    └─────────────┘    └─────────┘
```

1. **Adapter** — wraps your agent (Python callable, LangGraph, HTTP, OpenAI/Anthropic-style providers, **MCP stdio**) so the runner can call it the same way every time.
2. **Benchmark** — loads AgentEval-100 or a **custom dataset** under `.agenteval/datasets/`. Each task has inputs, expected tools/answers, and capability tags.
3. **Trace** — while the agent runs, AGENTEVAL records observable events (tool calls, results, final output, latency, tokens if present). No private CoT required.
4. **Stress** — optional **fault injection** on `@trace_tool` and **input perturbations** so you measure recovery and prompt robustness, not only the happy path.
5. **Evaluators** — score the trace: task success, tool accuracy, trajectory, groundedness, hallucination, latency, cost. Deterministic checks first; optional LLM judge with calibration hooks.
6. **Stats** — with `--trials N`, the same tasks run multiple times; you get mean success and a 95% bootstrap CI instead of a single lucky/unlucky number.
7. **Autopsy** — for failures, separates **Observed** (what happened) from **Inferred** (likely failure category). Inferences are not claimed as proven causality.
8. **Store + compare** — every run keeps agent, dataset version, config, evaluator version, trial count, and metrics. `compare RUN_A RUN_B` shows metric deltas and which tasks improved or regressed.
9. **CI / IDE** — same engine behind the CLI, a local HTTP API (`serve`), and a thin VS Code / Antigravity extension.

Telemetry stays honest: if no token usage was recorded, cost/tokens show as **unavailable**, not `$0.00`.

---

## Install

```bash
pip install agenteval
# Windows: py -3 -m pip install agenteval
```

From a clone (development):

```bash
cd AGENTEVAL   # repo root (not extension/)
pip install -e ".[dev]"
python scripts/verify_install.py
```

The VS Code / Antigravity extension can install the engine with **AGENTEVAL: Install Engine**.

## 60-second start

```bash
python -m agenteval run --agent examples.gold_agent:agent --dataset sample
python -m agenteval run --agent examples.weak_agent:agent --dataset sample
python -m agenteval compare .agenteval/results/<gold>.json .agenteval/results/<weak>.json
python -m agenteval autopsy .agenteval/results/<weak>.json
```

```python
from agenteval import evaluate
from examples.gold_agent import agent

print(evaluate(agent=agent, dataset="agenteval-100", trials=1))
```

Gold should score high; weak should score low — that proves the benchmark differentiates agents.

## What you get

| Layer | Capability |
|---|---|
| **AI/ML** | AgentEval-100, custom datasets, evaluators, trials + bootstrap CIs, robustness drop, failure taxonomy, LLM-judge hooks |
| **Systems** | Tracing, fault injection, adapters (Python / LangGraph / HTTP / OpenAI / Anthropic / MCP), SQLite+JSON experiments, CLI, GitHub Action |
| **UX** | VS Code / Antigravity extension: install engine → discover → custom dataset → evaluate / inject / robustness → autopsy → compare |

## Reference agents

Independent fixtures under `examples/` (not a production agent):

| Agent | Purpose |
|---|---|
| `examples.gold_agent` | Harness validity (high success) |
| `examples.weak_agent` | Differentiation (low success) |
| `examples.tool_agent` | Tool-use path |
| `examples.rag_agent` | Retrieval / groundedness |
| `examples.multi_step_agent` | Trajectory / state |
| `examples.stochastic_agent` | Trial variance + CIs |
| `examples.http_agent` | HTTP adapter (`python -m examples.http_agent serve`) |
| `examples.mcp_agent` | MCP stdio adapter |

## CLI

```bash
python -m agenteval discover
python -m agenteval init
python -m agenteval datasets
python -m agenteval new-dataset my-agent-tasks
python -m agenteval run --agent examples.tool_agent:agent --dataset tool_use --trials 3
python -m agenteval run --agent examples.simple_agent:agent --dataset sample --inject error
python -m agenteval run --agent examples.simple_agent:agent --dataset sample --robustness paraphrase,noise
python -m agenteval run --adapter mcp --agent "py -3 examples/mcp_agent.py" --dataset sample
python -m agenteval compare RUN_A RUN_B
python -m agenteval autopsy RUN_ID
python -m agenteval test --agent ... --baseline RUN_A   # regression gate
python -m agenteval serve                               # IDE API :8765
```

## Docs

- [Architecture](docs/architecture.md)
- [Custom datasets](docs/custom-datasets.md)
- [Fault injection](docs/fault-injection.md)
- [MCP adapter](docs/mcp.md)
- [Benchmark](docs/benchmark.md)
- [Evaluation](docs/evaluation.md)
- [Metrics](docs/metrics.md)
- [Failure taxonomy](docs/failure-taxonomy.md)
- [Reproducibility](docs/reproducibility.md)
- [Demo recording](docs/demo.md)
- [Release checklist](docs/release.md)
- [Extension](extension/README.md)
- [Changelog](CHANGELOG.md)

## License

MIT
