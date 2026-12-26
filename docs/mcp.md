# MCP adapter

Evaluate an agent that speaks MCP over stdio. Same runner, traces, metrics, autopsy, inject, and custom datasets as a Python agent.

**Use it for:** MCP servers you already ship, local tool servers, agents wrapped as `run_task` / `chat` / `ask`.

```bash
python -m agenteval run --adapter mcp --agent "py -3 examples/mcp_agent.py" --dataset sample
```

Or:

```bash
python -m agenteval run --agent "mcp:py -3 examples/mcp_agent.py" --dataset sample
```

Protocol: newline-delimited JSON-RPC. AGENTEVAL sends `initialize`, `tools/list`, then `tools/call` with `{"task": "<input>"}`.

Tool selection order: configured `mcp_tool`, then `run_task` / `run` / `agent` / `evaluate` / `chat` / `ask`, then the first listed tool.

The example server is `examples/mcp_agent.py` (stdlib only, no extra packages). Point `--agent` at **your** stdio command the same way.

Config:

```yaml
agent:
  name: mcp-agent
  adapter: mcp
  entrypoint: py -3 examples/mcp_agent.py
  mcp_tool: run_task
```

The adapter records `tools/list` and each `tools/call` on the trace. If the server never answers, the call fails after the timeout instead of hanging the run.
