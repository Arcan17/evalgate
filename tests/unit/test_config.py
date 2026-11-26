import pytest

from evalgate.config import load_config
from evalgate.errors import ConfigError

GOOD = """\
agent:
  type: python
  target: "support_agent.agent:run"
  timeout_s: 5
cases: ["cases/"]
repetitions: 2
thresholds:
  max_pass_rate_drop: 0.1
  max_cost_increase_pct: 30
output:
  results: out/results.json
  store_output: false
"""


def write(tmp_path, text):
    p = tmp_path / "evalgate.yaml"
    p.write_text(text)
    return p


def test_valid_config_loads_with_defaults(tmp_path):
    cfg = load_config(write(tmp_path, GOOD))
    assert cfg.agent.type == "python" and cfg.agent.target == "support_agent.agent:run"
    assert cfg.agent.timeout_s == 5 and cfg.repetitions == 2
    assert cfg.thresholds.max_pass_rate_drop == 0.1 and cfg.thresholds.max_latency_increase_pct == 50
    assert cfg.store_output is False
    assert cfg.results_path == (tmp_path / "out/results.json")
    assert cfg.case_paths == [tmp_path / "cases"]


def test_unknown_key_reports_file_and_line(tmp_path):
    p = write(tmp_path, GOOD + "surprise: 1\n")
    with pytest.raises(ConfigError, match=r"evalgate.yaml:13: unknown key 'surprise'"):
        load_config(p)


@pytest.mark.parametrize(
    "text,msg",
    [
        ("agent: {type: ftp, target: x}\ncases: [c]\n", "agent.type must be one of"),
        ("agent: {type: python}\ncases: [c]\n", "agent.target is required"),
        ("agent: {type: http}\ncases: [c]\n", "agent.url is required"),
        ("agent: {type: command, argv: []}\ncases: [c]\n", "agent.argv must be a non-empty list"),
        ("agent: {type: python, target: a:b, url: http://x}\ncases: [c]\n", "does not apply to agent type"),
        ("agent: {type: python, target: a:b, timeout_s: 0}\ncases: [c]\n", "timeout_s must be > 0"),
        ("agent: {type: python, target: a:b}\ncases: [c]\nrepetitions: 0\n", "repetitions must be >= 1"),
        ("agent: {type: python, target: a:b}\ncases: [c]\nthresholds: {max_cost_increase_pct: -1}\n", "must be >= 0"),
        ("agent: {type: python, target: a:b}\ncases: [c]\nthresholds: {max_pass_rate_drop: 2}\n", "between 0 and 1"),
        ("agent: {type: python, target: a:b}\n", "cases is required"),
        ("cases: [c]\n", "agent is required"),
    ],
)
def test_invalid_config(tmp_path, text, msg):
    with pytest.raises(ConfigError, match=msg):
        load_config(write(tmp_path, text))
