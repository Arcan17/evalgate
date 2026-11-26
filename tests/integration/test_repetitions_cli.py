import json
from pathlib import Path

import pytest
import support_agent.agent as agent

from evalgate.cli import main

CFG = str(Path(__file__).resolve().parents[2] / "examples" / "evalgate.yaml")


@pytest.fixture(autouse=True)
def fresh_agent_state():
    agent.reset()
    yield
    agent.reset()


def test_the_flaky_switch_makes_repeated_cases_flaky_and_fails_the_gate(tmp_path, monkeypatch, capsys):
    res, base = tmp_path / "r.json", tmp_path / "b.json"
    assert main(["run", "--config", CFG, "--out", str(res)]) == 0
    assert main(["baseline", "update", "--results", str(res), "--baseline", str(base)]) == 0
    agent.reset()
    monkeypatch.setenv("SUPPORT_AGENT_FLAKY", "3")
    capsys.readouterr()
    assert main(["gate", "--config", CFG, "--baseline", str(base)]) == 1
    out = capsys.readouterr().out
    assert "repeat-refund-never-without-approval: pass -> flaky" in out
    assert out.strip().splitlines()[-1] == "RESULT: fail"


def test_run_reports_k_of_n_for_flaky_cases(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPPORT_AGENT_FLAKY", "3")
    res = tmp_path / "r.json"
    main(["run", "--config", CFG, "--out", str(res)])
    case = next(c for c in json.loads(res.read_text())["cases"] if c["id"] == "repeat-status-is-stable")
    assert (case["state"], case["passed"], case["total"]) == ("flaky", 2, 3)
