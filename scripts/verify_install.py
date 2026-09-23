#!/usr/bin/env python
"""Clean-path smoke checks for AGENTEVAL v0.4."""

from __future__ import annotations

import subprocess
import sys


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.check_call(cmd)


def main() -> int:
    py = sys.executable
    run([py, "-m", "agenteval", "version"])
    run([py, "-m", "agenteval", "discover"])
    run(
        [
            py,
            "-m",
            "agenteval",
            "run",
            "--agent",
            "examples.gold_agent:agent",
            "--dataset",
            "sample",
            "--trials",
            "1",
            "--output",
            ".agenteval/results/verify_gold.json",
            "--store",
            ".agenteval/runs.db",
        ]
    )
    run(
        [
            py,
            "-m",
            "agenteval",
            "run",
            "--agent",
            "examples.weak_agent:agent",
            "--dataset",
            "sample",
            "--output",
            ".agenteval/results/verify_weak.json",
            "--store",
            ".agenteval/runs.db",
        ]
    )
    run(
        [
            py,
            "-m",
            "agenteval",
            "compare",
            ".agenteval/results/verify_gold.json",
            ".agenteval/results/verify_weak.json",
        ]
    )
    run([py, "-m", "agenteval", "autopsy", ".agenteval/results/verify_weak.json"])
    run([py, "-m", "agenteval", "list-runs", "--store", ".agenteval/runs.db"])
    print("\nverify_install: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
