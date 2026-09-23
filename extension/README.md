# AGENTEVAL

**Build agents. Evaluate agents. Understand failures. Prevent regressions.**

AGENTEVAL is a thin IDE client over the [AGENTEVAL](https://github.com/tanishbhandari11t/AGENTEVAL) Python evaluation engine. It discovers agents in your workspace, runs benchmarks, shows traces and results, opens failure autopsy, and compares runs — without reimplementing evaluators in TypeScript.

## Requirements

1. Python 3.11+ with the engine installed from the repo (or PyPI when available):

```bash
pip install -e ".[dev]"
```

2. On Windows, set **AGENTEVAL: Python Path** to `py` if needed (default).

The sidebar talks to `python -m agenteval serve` on `http://127.0.0.1:8765` (auto-started when enabled).

## Commands

| Command | What it does |
|---|---|
| **AGENTEVAL: Discover Agents** | Find agent entrypoints in the workspace |
| **AGENTEVAL: Evaluate Current Agent** | Run evaluation for the selected / current agent |
| **AGENTEVAL: Run Evaluation** | Start a benchmark run |
| **AGENTEVAL: Compare Runs** | Diff two experiment results |
| **AGENTEVAL: Failure Autopsy** | Observed → evidence → likely failure category |
| **AGENTEVAL: Init Config** | Create `.agenteval/config.yaml` |
| **AGENTEVAL: Start Local API** | Start the local JSON API manually |

## Workflow

```
Open project → Discover → Select agent → Evaluate → Results → Autopsy → Compare
```

## Links

- [GitHub](https://github.com/tanishbhandari11t/AGENTEVAL)
- [Docs](https://github.com/tanishbhandari11t/AGENTEVAL/tree/main/docs)
- [Changelog](https://github.com/tanishbhandari11t/AGENTEVAL/blob/main/CHANGELOG.md)

## License

MIT
