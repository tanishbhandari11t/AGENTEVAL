# Release checklist — AGENTEVAL v0.5.0

## Preflight

- [x] `pytest` green including `tests/test_v05.py`
- [x] `python scripts/verify_install.py`
- [x] Wheel contains AgentEval-100 (`agenteval/datasets/bundled`)
- [x] Extension `npm run compile` and `vsce package` at `0.5.0`
- [x] Open VSX `tanishbhandari24.agenteval` 0.5.0

## Still open

- PyPI `agenteval` upload
- VS Code Marketplace publish
- Git tag `v0.5.0` and GitHub Release with CHANGELOG notes

## Local publish smoke

```powershell
pip install -e ".[dev]"
python scripts/verify_install.py
pytest -q
python -m agenteval run --agent examples.gold_agent:agent --dataset sample
python -m agenteval run --adapter mcp --agent "py -3 examples/mcp_agent.py" --dataset sample
```
