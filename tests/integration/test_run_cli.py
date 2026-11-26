import json
from pathlib import Path

import pytest

from evalgate.cli import main

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture
def example_cfg():
    return str(EXAMPLES / "evalgate.yaml")


def test_run_passes_on_the_example_agent_and_summary_matches_cases(example_cfg, tmp_path, capsys):
    out = tmp_path / "results.json"
    code = main(["run", "--config", example_cfg, "--out", str(out)])
    text = capsys.readouterr().out
    assert code == 0 and "RESULT: pass" in text
    data = json.loads(out.read_text())
    assert data["status"] == "measured" and data["format_version"] == 1
    assert data["summary"]["cases"] == len(data["cases"]) == 29
    assert data["summary"]["pass_rate"] == 1.0
    assert sum(c["passed"] for c in data["cases"]) == sum(c["total"] for c in data["cases"])
    assert {"refunds", "safety", "orders", "escalation"} <= set(data["summary"]["by_tag"])
    assert all(c["fingerprint"].startswith("sha256:") for c in data["cases"])


def test_results_store_truncated_output_and_no_output_omits_it(example_cfg, tmp_path):
    out = tmp_path / "r.json"
    main(["run", "--config", example_cfg, "--out", str(out)])
    run0 = json.loads(out.read_text())["cases"][0]["runs"][0]
    assert isinstance(run0["output"], str) and len(run0["output"]) <= 501
    main(["run", "--config", example_cfg, "--out", str(out), "--no-output"])
    assert all(r["output"] is None for c in json.loads(out.read_text())["cases"] for r in c["runs"])


def test_a_failing_case_gives_exit_1_with_a_reason(tmp_path, capsys):
    cfg = tmp_path / "evalgate.yaml"
    cfg.write_text("agent: {type: python, target: 'support_agent.agent:run'}\ncases: ['cases.yaml']\n")
    (tmp_path / "cases.yaml").write_text(
        "cases:\n  - id: wrong\n    input: Hello\n    expect:\n      contains: ['definitely not there']\n"
    )
    import sys
    sys.path.insert(0, str(EXAMPLES))
    try:
        code = main(["run", "--config", str(cfg), "--out", str(tmp_path / "r.json")])
    finally:
        sys.path.remove(str(EXAMPLES))
    text = capsys.readouterr().out
    assert code == 1
    assert "FAIL  wrong" in text and "does not contain 'definitely not there'" in text and "RESULT: fail" in text


def test_validate_reports_file_and_line_for_a_broken_case(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text("cases:\n  - id: x\n    input: hi\n    expect:\n      sounds_like: hello\n")
    code = main(["validate", str(bad)])
    err = capsys.readouterr().err
    assert code == 2
    assert f"{bad}:5: unknown expectation 'sounds_like'" in err


def test_validate_ok_on_the_examples(capsys):
    assert main(["validate", str(EXAMPLES / "cases")]) == 0
    assert "29 cases are valid" in capsys.readouterr().out
