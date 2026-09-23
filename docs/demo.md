# Demo recording checklist (2–3 min)

Record the real product — not a trailer.

| Time | Action |
|------|--------|
| 00:00 | Open an agent project in VS Code / Antigravity |
| 00:10 | Command palette → **AGENTEVAL: Discover Agents** |
| 00:20 | Select AgentEval-100 (or sample for a short take) |
| 00:30 | **AGENTEVAL: Evaluate Current Agent** |
| 00:55 | Show results panel (success, capabilities, CIs) |
| 01:10 | Open a failed task (use weak agent if gold has none) |
| 01:25 | Inspect observable trace |
| 01:40 | **AGENTEVAL: Failure Autopsy** — Observed vs Inferred |
| 02:00 | Compare gold vs weak run |
| 02:20 | Show CI / `agenteval test` regression gate |
| 02:40 | End on README tagline |

## CLI fallback (if recording without extension)

```powershell
py -3 -m agenteval serve
py -3 -m agenteval run --agent examples.gold_agent:agent --dataset agenteval-100 --trials 1
py -3 -m agenteval run --agent examples.weak_agent:agent --dataset agenteval-100 --trials 1
py -3 -m agenteval compare .agenteval/results/v04_gold.json .agenteval/results/v04_weak.json
py -3 -m agenteval autopsy .agenteval/results/v04_weak.json
```

Save video as `assets/demo.mp4` and a results screenshot as `assets/screenshot-results.png`.
