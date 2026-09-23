<p align="center">
  <img src="assets/logo.jpg" alt="AGENTEVAL" width="280" />
</p>

# AGENTEVAL

**Build agents. Evaluate agents. Understand failures. Prevent regressions.**

Open-source evaluation infrastructure for AI agents — benchmarks, observable traces, deterministic evaluators, statistical trials, failure autopsy, experiment compare, adapters, CI gates, and a thin VS Code / Antigravity extension.

```
Agent → Adapter → Benchmark → Trace → Evaluation → Autopsy → Compare → Regression
```

The extension is the **interface**. The Python engine is the **product**.
AGENTEVAL evaluates **any** agent through adapters — it does not embed a specific coding agent.

## Install

```bash
pip install -e ".[dev]"
python scripts/verify_install.py
```

## 60-second start

```bash
python -m agenteval run --agent examples.gold_agent:agent --dataset sample
python -m agenteval run --agent examples.weak_agent:agent --dataset sample
python -m agenteval compare .agenteval/results/<gold>.json .agenteval/results/<weak>.json
```

```python
from agenteval import evaluate
from examples.gold_agent import agent

print(evaluate(agent=agent, dataset="agenteval-100", trials=1))
```

## What you get

| Layer | Capability |
|---|---|
| **AI/ML** | AgentEval-100, evaluators, trials + bootstrap CIs, failure taxonomy, LLM-judge hooks |
| **Systems** | Tracing, adapters (Python / LangGraph / HTTP / OpenAI / Anthropic), SQLite+JSON experiments, CLI, GitHub Action |
| **UX** | VS Code extension: discover → evaluate → results → autopsy → compare |

## Reference agents (no RepoRepair)

| Agent | Purpose |
|---|---|
| `examples.gold_agent` | Harness validity (high success) |
| `examples.weak_agent` | Differentiation (low success) |
| `examples.tool_agent` | Tool-use path |
| `examples.rag_agent` | Retrieval / groundedness |
| `examples.multi_step_agent` | Trajectory / state |
| `examples.stochastic_agent` | Trial variance + CIs |
| `examples.http_agent` | HTTP adapter (`python -m examples.http_agent serve`) |

## CLI

```bash
python -m agenteval discover
python -m agenteval init
python -m agenteval run --agent examples.tool_agent:agent --dataset tool_use --trials 3
python -m agenteval compare RUN_A RUN_B
python -m agenteval autopsy RUN_ID
python -m agenteval test --agent ... --baseline RUN_A   # regression gate
python -m agenteval serve                               # IDE API :8765
```

## Docs

- [Architecture](docs/architecture.md)
- [Benchmark](docs/benchmark.md)
- [Evaluation](docs/evaluation.md)
- [Metrics](docs/metrics.md)
- [Failure taxonomy](docs/failure-taxonomy.md)
- [Reproducibility](docs/reproducibility.md)
- [Demo recording](docs/demo.md)
- [Release checklist](docs/release.md)
- [Extension](extension/README.md)
- [Changelog](CHANGELOG.md)

## Telemetry honesty

If an agent records no token usage, cost/tokens are **unavailable** — not `$0.00`.

## License

MIT
