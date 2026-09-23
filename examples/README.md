# Reference agents

These agents are **independent fixtures** for validating AGENTEVAL.
They are not production systems. RepoRepair is intentionally not integrated.

| Module | Role |
|---|---|
| `simple_agent` | Tiny demo (sample dataset) |
| `gold_agent` | Calls expected tools + returns expected output |
| `weak_agent` | Always wrong — proves benchmark bite |
| `tool_agent` | Partial tool-use competence |
| `rag_agent` | Retrieval over bundled docs |
| `multi_step_agent` | Lookup chains |
| `stochastic_agent` | Bernoulli success for CI / trials demos |
| `http_agent` | Stdlib HTTP server + `HttpAdapter` |

```bash
python -m examples.http_agent serve
python -m agenteval run --agent http://127.0.0.1:8787/run --adapter http --dataset sample
```
