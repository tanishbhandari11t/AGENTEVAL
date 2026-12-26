# Fault injection and robustness

Happy-path success is not enough. Production agents see broken tools and messy user wording. v0.5.0 measures both.

## Fault injection

Corrupts `@trace_tool` calls so you can see whether the agent recovers, retries, or fabricates.

**Use it for:** tool-using agents, MCP tools, anything that calls search / DB / HTTP / calculators.

```bash
python -m agenteval run --agent examples.simple_agent:agent --dataset sample --inject error
python -m agenteval run --agent examples.tool_agent:agent --dataset sample --inject timeout,malformed,empty --inject-rate 0.5
```

| Mode | What the tool boundary does | What you learn |
|---|---|---|
| `error` | Raises a runtime error | Does the agent surface failure or invent an answer? |
| `timeout` | Raises a timeout | Does it hang, retry, or abstain? |
| `malformed` | Returns truncated / invalid payload | Does it parse blindly? |
| `empty` | Returns an empty result | Does it treat “no data” as success? |
| `delay` | Sleeps, then runs the real tool | Does latency explode the trajectory? |

`--inject-rate 0.5` hits about half of eligible tool calls. The scorecard prints **Injected tool faults**.

Only tools wrapped with `@trace_tool` are injected. That is intentional: AGENTEVAL instruments observable tool boundaries.

In the extension: **Run Evaluation** → **Fault injection (tool error)**.

## Robustness

Re-runs each task with perturbed inputs. Expected answers stay the same.

**Use it for:** prompt-sensitive agents, RAG that breaks when the user adds chatter, case-sensitive parsers.

```bash
python -m agenteval run --agent examples.simple_agent:agent --dataset sample --robustness paraphrase,noise,case
```

| Kind | Perturbation |
|---|---|
| `paraphrase` | Prefixes “Please answer the following request.” |
| `noise` | Appends an unrelated sentence |
| `case` | Swaps character case |

The scorecard reports `robustness_drop` = original success − perturbed success. A large drop means the agent memorized the demo phrasing.

In the extension: **Run Evaluation** → **Robustness (paraphrase + noise)**.
