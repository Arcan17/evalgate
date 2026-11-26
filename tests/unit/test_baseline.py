import json

import pytest

from evalgate.baseline import load_baseline, write_baseline
from evalgate.errors import BaselineError
from evalgate.model import NOT_MEASURED, SuiteResult
from tests.unit._builders import case, suite


def test_write_and_load_roundtrip(tmp_path):
    p = tmp_path / "b.json"
    write_baseline(p, suite(case("a", critical=True, cost=0.002, p95=120.0), case("b", "fail")))
    data = json.loads(p.read_text())
    assert data["format_version"] == 1 and data["created_with"].startswith("evalgate ")
    assert set(data["cases"]) == {"a", "b"}
    a = data["cases"]["a"]
    assert a["fingerprint"] == "sha256:a" and a["state"] == "pass" and a["critical"] is True
    assert a["cost_median"] == 0.002 and a["latency_p95"] == 120.0 and a["runs"] == 1
    assert load_baseline(p) == data


def test_baseline_never_contains_agent_outputs_or_inputs(tmp_path):
    p = tmp_path / "b.json"
    write_baseline(p, suite(case("a")))
    text = p.read_text()
    assert '"output"' not in text and '"reasons"' not in text and '"out"' not in text


def test_missing_file_is_a_clear_error(tmp_path):
    with pytest.raises(BaselineError, match="no baseline found"):
        load_baseline(tmp_path / "nope.json")


@pytest.mark.parametrize(
    "content,msg",
    [("{not json", "not valid JSON"), ('{"format_version": 99, "cases": {}}', "unsupported baseline format_version"),
     ('{"format_version": 1}', "missing 'cases'")],
)
def test_bad_baselines_are_rejected(tmp_path, content, msg):
    p = tmp_path / "b.json"
    p.write_text(content)
    with pytest.raises(BaselineError, match=msg):
        load_baseline(p)


def test_not_measured_results_cannot_become_a_baseline(tmp_path):
    p = tmp_path / "b.json"
    nm = SuiteResult(status=NOT_MEASURED, reason="the agent never answered", cases=[])
    with pytest.raises(BaselineError, match="not measured"):
        write_baseline(p, nm)
    assert not p.exists()
