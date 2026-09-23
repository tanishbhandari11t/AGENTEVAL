# Release checklist — AGENTEVAL v0.4.0

## Preflight (already green in this tree)

- [x] `pytest` ≥ 50 (54 passed)
- [x] `python scripts/verify_install.py`
- [x] Gold vs weak on AgentEval-100 (100% vs 0%)
- [x] Compare + autopsy
- [x] Stochastic trials show bootstrap CI
- [x] Extension `npm run compile`
- [x] Version `0.4.0` (package + extension)
- [x] Docs: architecture, benchmark, evaluation, metrics, failure taxonomy, reproducibility, demo

## You still do (publish surface)

1. Record demo → `assets/demo.mp4` ([script](demo.md))
2. Capture screenshot → `assets/screenshot-results.png`
3. `git tag v0.4.0` and GitHub Release with CHANGELOG notes
4. Make the repo public (if not already)
5. Post showcase (LinkedIn / X) with README tagline + demo link

## Local publish smoke

```powershell
pip install -e ".[dev]"
python scripts/verify_install.py
pytest -q
python -m agenteval run --agent examples.gold_agent:agent --dataset sample
```
