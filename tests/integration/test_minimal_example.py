"""SC-006: connecting a brand-new agent takes fewer than 30 lines of your own configuration."""
import sys
from pathlib import Path

from evalgate.cli import main

MIN = Path(__file__).resolve().parents[2] / "examples" / "minimal"


def own_lines(path: Path) -> int:
    return sum(1 for ln in path.read_text().splitlines() if ln.strip() and not ln.strip().startswith("#"))


def test_a_new_agent_needs_fewer_than_30_lines():
    total = sum(own_lines(MIN / f) for f in ("agent.py", "cases.yaml", "evalgate.yaml"))
    assert total < 30, total


def test_the_minimal_example_runs_and_passes_its_gate(tmp_path, capsys):
    cfg, res, base = str(MIN / "evalgate.yaml"), tmp_path / "r.json", tmp_path / "b.json"
    try:
        assert main(["run", "--config", cfg, "--out", str(res)]) == 0
        assert main(["baseline", "update", "--results", str(res), "--baseline", str(base)]) == 0
        assert main(["gate", "--config", cfg, "--baseline", str(base)]) == 0
    finally:
        sys.modules.pop("agent", None)
