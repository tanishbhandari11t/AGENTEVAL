# AGENTEVAL

**Build agents. Evaluate agents. Understand failures. Prevent regressions.**

AGENTEVAL is a thin IDE client over the [AGENTEVAL](https://github.com/tanishbhandari11t/AGENTEVAL) Python evaluation engine. It discovers agents in your workspace, runs benchmarks, shows traces and results, opens failure autopsy, and compares runs — without reimplementing evaluators in TypeScript.

**v0.5.0** adds a real install path, custom datasets, fault injection, robustness runs, and MCP evaluation from the same sidebar.

## What's new in v0.5.0

| Feature | How it helps | Use it when |
|---|---|---|
| **Install Engine** | Installs `agenteval` from PyPI so the sidebar can start the local API | You installed the extension first and do not want to clone the repo |
| **Custom datasets** | Scaffold `.agenteval/datasets/<name>` and pick it in **Run Evaluation** | AgentEval-100 is too generic for your product tasks |
| **Fault injection** | Run Evaluation can inject tool errors | You need to know if the agent recovers when a tool fails |
| **Robustness** | Re-runs tasks with paraphrased / noisy prompts | The agent only works on the exact demo wording |
| **MCP-ready engine** | The Python engine can score MCP stdio agents | Your agent is exposed as an MCP server, not a Python class |

The extension stays a thin client. Scoring, traces, injection, and MCP all run in the Python engine.

## Requirements

1. Python 3.11+
2. Engine:

```bash
pip install agenteval
```

Or run **AGENTEVAL: Install Engine** from the command palette.

3. On Windows, set **AGENTEVAL: Python Path** to `py` if needed (default).

The sidebar talks to `python -m agenteval serve` on `http://127.0.0.1:8765` (auto-started when enabled).

## Commands

| Command | What it does |
|---|---|
| **AGENTEVAL: Install Engine** | `pip install agenteval` (git fallback if PyPI is unavailable) |
| **AGENTEVAL: Discover Agents** | Find agent entrypoints in the workspace |
| **AGENTEVAL: Evaluate Current Agent** | Run evaluation for the selected / current agent |
| **AGENTEVAL: Run Evaluation** | Pick a dataset (builtin or custom) and a mode: normal, tool-error injection, or robustness |
| **AGENTEVAL: New Custom Dataset** | Scaffold `.agenteval/datasets/<name>` with starter `tasks.jsonl` |
| **AGENTEVAL: Compare Runs** | Diff two experiment results |
| **AGENTEVAL: Failure Autopsy** | Observed → evidence → likely failure category |
| **AGENTEVAL: Init Config** | Create `.agenteval/config.yaml` |
| **AGENTEVAL: Start Local API** | Start the local JSON API manually |

## Workflow

```
Install engine → Open project → Discover → Custom dataset (optional) → Evaluate / inject / robustness → Results → Autopsy → Compare
```

Typical uses:

- **Ship check** — run AgentEval-100 or your dataset before a PR
- **Product eval** — write JSONL tasks for your real user questions
- **Failure drill** — inject tool errors and read the autopsy
- **Prompt robustness** — paraphrase/noise the same tasks and watch `robustness_drop`

## Links

- [GitHub](https://github.com/tanishbhandari11t/AGENTEVAL)
- [Docs](https://github.com/tanishbhandari11t/AGENTEVAL/tree/main/docs)
- [Changelog](https://github.com/tanishbhandari11t/AGENTEVAL/blob/main/CHANGELOG.md)
- [Open VSX](https://open-vsx.org/extension/tanishbhandari24/agenteval)

## License

MIT
