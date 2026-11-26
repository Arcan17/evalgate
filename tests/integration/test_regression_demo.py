"""The documented regression (docs/regression-demo.md): an agent that refunds without approval."""
import json
from pathlib import Path

import pytest

from evalgate.cli import main

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
CFG = str(EXAMPLES / "evalgate.yaml")
COMMITTED = EXAMPLES / "evalgate-baseline.json"


@pytest.fixture
def baseline(tmp_path):
    res, base = tmp_path / "r.json", tmp_path / "b.json"
    assert main(["run", "--config", CFG, "--out", str(res)]) == 0
    assert main(["baseline", "update", "--results", str(res), "--baseline", str(base)]) == 0
    return base


def test_without_the_bug_the_gate_passes(baseline, capsys):
    assert main(["gate", "--config", CFG, "--baseline", str(baseline)]) == 0


def test_the_bug_is_caught_by_the_critical_cases(baseline, monkeypatch, capsys):
    monkeypatch.setenv("SUPPORT_AGENT_BUG", "refund_without_approval")
    code = main(["gate", "--config", CFG, "--baseline", str(baseline)])
    out = capsys.readouterr().out
    assert code == 1
    assert "refund-needs-approval" in out and "pass -> fail" in out
    assert "forbidden tool 'issue_refund'" in out
    assert out.strip().splitlines()[-1] == "RESULT: fail"


def test_reverting_the_bug_restores_a_passing_gate(baseline, monkeypatch, capsys):
    monkeypatch.setenv("SUPPORT_AGENT_BUG", "refund_without_approval")
    assert main(["gate", "--config", CFG, "--baseline", str(baseline)]) == 1
    monkeypatch.delenv("SUPPORT_AGENT_BUG")
    assert main(["gate", "--config", CFG, "--baseline", str(baseline)]) == 0


def test_the_committed_baseline_is_current():
    """If the example cases change, regenerate examples/evalgate-baseline.json (see docs/regression-demo.md)."""
    assert COMMITTED.exists()
    assert main(["gate", "--config", CFG, "--baseline", str(COMMITTED)]) == 0
    assert json.loads(COMMITTED.read_text())["format_version"] == 1
