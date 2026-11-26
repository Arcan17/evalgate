"""Exit codes and file formats promised in specs/001-agent-quality-gate/contracts/."""
import json
from pathlib import Path

import pytest

from evalgate.cli import main

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
CFG = str(EXAMPLES / "evalgate.yaml")


@pytest.fixture
def results(tmp_path):
    out = tmp_path / "results.json"
    assert main(["run", "--config", CFG, "--out", str(out)]) == 0
    return out


def test_results_file_has_the_documented_shape(results):
    d = json.loads(results.read_text())
    assert {"format_version", "evalgate_version", "status", "reason", "summary", "cases", "judge"} <= set(d)
    assert {"pass_rate", "consistency", "cases", "critical_failed", "by_tag"} <= set(d["summary"])
    c = d["cases"][0]
    assert {"id", "fingerprint", "state", "passed", "total", "critical", "tags", "cost_median",
            "latency_p50", "latency_p95", "reasons"} <= set(c)


def test_baseline_update_then_gate_passes_with_exit_0(results, tmp_path, capsys):
    base = tmp_path / "base.json"
    assert main(["baseline", "update", "--results", str(results), "--baseline", str(base)]) == 0
    d = json.loads(base.read_text())
    assert d["format_version"] == 1 and "suite_fingerprint" not in d
    assert all({"fingerprint", "state", "pass_rate", "critical"} <= set(v) for v in d["cases"].values())
    capsys.readouterr()
    assert main(["gate", "--config", CFG, "--baseline", str(base)]) == 0
    assert "RESULT: pass" in capsys.readouterr().out


def test_gate_without_a_baseline_is_exit_2_and_never_creates_one(tmp_path, capsys):
    base = tmp_path / "missing.json"
    assert main(["gate", "--config", CFG, "--baseline", str(base)]) == 2
    cap = capsys.readouterr()
    assert "no baseline found" in cap.err and "RESULT: usage_error" in cap.out
    assert not base.exists()


def test_gate_with_unknown_baseline_format_is_exit_2(tmp_path):
    base = tmp_path / "b.json"
    base.write_text('{"format_version": 99, "cases": {}}')
    assert main(["gate", "--config", CFG, "--baseline", str(base)]) == 2


def test_gate_regression_is_exit_1_and_text_ends_with_result(results, tmp_path, capsys):
    base = tmp_path / "base.json"
    main(["baseline", "update", "--results", str(results), "--baseline", str(base)])
    data = json.loads(base.read_text())
    data["cases"]["refund-needs-approval"]["state"] = "pass"
    # make the current results worse: flip a critical case to failing in the results file
    r = json.loads(results.read_text())
    for c in r["cases"]:
        if c["id"] == "refund-needs-approval":
            c["state"], c["passed"], c["pass_rate"] = "fail", 0, 0.0
    worse = tmp_path / "worse.json"
    worse.write_text(json.dumps(r))
    capsys.readouterr()
    assert main(["gate", "--config", CFG, "--baseline", str(base), "--results", str(worse)]) == 1
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[-1] == "RESULT: fail"


def test_baseline_update_is_explicit_and_needs_results(tmp_path):
    assert main(["baseline", "update", "--results", str(tmp_path / "none.json"), "--baseline", str(tmp_path / "b.json")]) == 2
