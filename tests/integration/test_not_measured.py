import json
import sys

import pytest

from evalgate.cli import main


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / "cases.yaml").write_text(
        "cases:\n  - id: a\n    input: ping\n    expect: {contains: ['pong']}\n"
        "  - id: b\n    input: ping2\n    expect: {contains: ['pong']}\n"
    )
    (tmp_path / "deadagent.py").write_text("def run(x):\n    raise RuntimeError('model server is down')\n")
    (tmp_path / "halfagent.py").write_text(
        "def run(x):\n    if x == 'ping':\n        return {'response': 'pong'}\n    raise RuntimeError('down')\n")
    (tmp_path / "slowagent.py").write_text("import time\ndef run(x):\n    time.sleep(3)\n    return {'response': 'pong'}\n")
    yield tmp_path
    for m in ("deadagent", "halfagent", "slowagent"):
        sys.modules.pop(m, None)


def cfg(ws, target, extra=""):
    p = ws / "evalgate.yaml"
    p.write_text(f"agent: {{type: python, target: '{target}', timeout_s: 0.3}}\ncases: ['cases.yaml']\n{extra}")
    return str(p)


def test_an_agent_that_never_answers_is_not_measured_exit_3(workspace, capsys):
    out = workspace / "results.json"
    code = main(["run", "--config", cfg(workspace, "deadagent:run"), "--out", str(out)])
    text = capsys.readouterr().out
    assert code == 3
    assert "NOT MEASURED" in text and "model server is down" in text and text.strip().splitlines()[-1] == "RESULT: not_measured"
    assert not out.exists()  # nothing that looks like a measurement
    diag = json.loads((workspace / "results.not-measured.json").read_text())
    assert diag["status"] == "not_measured" and "never produced a response" in diag["reason"]


def test_a_previous_good_results_file_is_never_overwritten(workspace):
    out = workspace / "results.json"
    out.write_text('{"keep": "me"}')
    main(["run", "--config", cfg(workspace, "deadagent:run"), "--out", str(out)])
    assert out.read_text() == '{"keep": "me"}'


def test_all_timeouts_is_not_measured(workspace):
    assert main(["run", "--config", cfg(workspace, "slowagent:run"), "--out", str(workspace / "r.json")]) == 3


def test_an_agent_that_cannot_even_start_is_not_measured(workspace, capsys):
    code = main(["run", "--config", cfg(workspace, "nosuchmodule:run"), "--out", str(workspace / "r.json")])
    assert code == 3 and "could not be started" in capsys.readouterr().out


def test_some_answers_means_measured_with_the_rest_counted_as_failures(workspace, capsys):
    out = workspace / "r.json"
    code = main(["run", "--config", cfg(workspace, "halfagent:run"), "--out", str(out)])
    assert code == 1  # a failing case, not "not measured"
    data = json.loads(out.read_text())
    assert data["status"] == "measured"
    states = {c["id"]: c["state"] for c in data["cases"]}
    assert states == {"a": "pass", "b": "fail"}


def test_allow_not_measured_exits_0_but_still_says_so(workspace, capsys):
    code = main(["run", "--config", cfg(workspace, "deadagent:run"), "--out", str(workspace / "r.json"), "--allow-not-measured"])
    text = capsys.readouterr().out
    assert code == 0 and "NOT MEASURED" in text and "RESULT: not_measured" in text


def test_a_not_measured_result_can_never_become_a_baseline(workspace, capsys):
    main(["run", "--config", cfg(workspace, "deadagent:run"), "--out", str(workspace / "r.json")])
    base = workspace / "base.json"
    code = main(["baseline", "update", "--results", str(workspace / "r.not-measured.json"), "--baseline", str(base)])
    assert code == 2 and not base.exists()
    assert "not measured" in capsys.readouterr().err


def test_gate_does_not_compare_when_nothing_was_measured(workspace, capsys):
    good = workspace / "good.json"
    assert main(["run", "--config", cfg(workspace, "halfagent:run"), "--out", str(good)]) == 1
    base = workspace / "base.json"
    main(["baseline", "update", "--results", str(good), "--baseline", str(base)])
    capsys.readouterr()
    code = main(["gate", "--config", cfg(workspace, "deadagent:run"), "--baseline", str(base)])
    text = capsys.readouterr().out
    assert code == 3 and "nothing was compared" in text and "violation" not in text
    # and from an existing not-measured diagnostic file
    main(["run", "--config", cfg(workspace, "deadagent:run"), "--out", str(workspace / "x.json")])
    code = main(["gate", "--config", cfg(workspace, "deadagent:run"), "--baseline", str(base),
                 "--results", str(workspace / "x.not-measured.json")])
    assert code == 3


def test_report_of_a_not_measured_diagnostic_shows_no_numbers(workspace, capsys):
    main(["run", "--config", cfg(workspace, "deadagent:run"), "--out", str(workspace / "x.json")])
    capsys.readouterr()
    assert main(["report", "--results", str(workspace / "x.not-measured.json")]) == 0
    text = capsys.readouterr().out
    assert "NOT MEASURED" in text and "pass rate" not in text
