from typer.testing import CliRunner

from agenteval.cli.main import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "agenteval" in result.stdout


def test_run_demo_agent() -> None:
    result = runner.invoke(
        app,
        [
            "run",
            "--agent",
            "examples.simple_agent:agent",
            "--dataset",
            "sample",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Success" in result.stdout


def test_discover_cli() -> None:
    result = runner.invoke(app, ["discover"])
    assert result.exit_code == 0, result.output
    assert "AGENTEVAL discovery" in result.stdout


def test_compare_cli(tmp_path) -> None:
    store = tmp_path / "runs.db"
    a = runner.invoke(
        app,
        [
            "run",
            "--agent",
            "examples.simple_agent:agent",
            "--dataset",
            "sample",
            "--store",
            str(store),
            "--output",
            str(tmp_path / "a.json"),
        ],
    )
    assert a.exit_code == 0, a.output
    b = runner.invoke(
        app,
        [
            "run",
            "--agent",
            "examples.simple_agent:agent",
            "--dataset",
            "sample",
            "--store",
            str(store),
            "--output",
            str(tmp_path / "b.json"),
        ],
    )
    assert b.exit_code == 0, b.output
    cmp = runner.invoke(
        app,
        ["compare", str(tmp_path / "a.json"), str(tmp_path / "b.json"), "--store", str(store)],
    )
    assert cmp.exit_code == 0, cmp.output
    assert "COMPARISON" in cmp.stdout
