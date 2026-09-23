from pathlib import Path

from agenteval.config import AgentEvalConfig
from agenteval.discovery import discover


def test_discover_finds_examples() -> None:
    result = discover(Path(__file__).resolve().parents[1])
    entrypoints = {a.entrypoint for a in result.agents}
    assert any("simple_agent" in e or "gold_agent" in e for e in entrypoints)


def test_config_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    cfg = AgentEvalConfig()
    cfg.agent.name = "demo"
    cfg.agent.entrypoint = "examples.simple_agent:agent"
    cfg.benchmark.dataset = "sample"
    cfg.benchmark.trials = 2
    cfg.save(path)
    loaded = AgentEvalConfig.load(path)
    assert loaded.agent.entrypoint == "examples.simple_agent:agent"
    assert loaded.benchmark.trials == 2
