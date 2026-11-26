"""The README / quickstart steps, executed for real as subprocesses in a temp copy (SC-001, SC-006)."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def ex(tmp_path_factory):
    dest = tmp_path_factory.mktemp("quickstart") / "examples"
    shutil.copytree(ROOT / "examples", dest, ignore=shutil.ignore_patterns("__pycache__", "*.json.bak"))
    return dest


def eg(cwd, *args, **env):
    e = {**os.environ, "PYTHONPATH": str(ROOT / "src"), **env}
    return subprocess.run([sys.executable, "-m", "evalgate.cli", *args], cwd=cwd, capture_output=True, text=True, env=e, timeout=120)


def last_line(p):
    return p.stdout.strip().splitlines()[-1]


def test_step_validate(ex):
    p = eg(ex, "validate", "cases/")
    assert p.returncode == 0 and "29 cases are valid" in p.stdout


def test_step_run(ex):
    p = eg(ex, "run", "--config", "evalgate.yaml", "--out", "out/results.json")
    assert p.returncode == 0 and last_line(p) == "RESULT: pass"


def test_step_gate_passes_with_the_committed_baseline(ex):
    p = eg(ex, "gate", "--config", "evalgate.yaml", "--baseline", "evalgate-baseline.json")
    assert p.returncode == 0 and last_line(p) == "RESULT: pass"


def test_step_regression_demo_fails_exactly_as_documented(ex):
    p = eg(ex, "gate", "--config", "evalgate.yaml", "--baseline", "evalgate-baseline.json",
           SUPPORT_AGENT_BUG="refund_without_approval")
    assert p.returncode == 1 and last_line(p) == "RESULT: fail"
    assert "critical case refund-needs-approval: pass -> fail" in p.stdout
    assert "forbidden tool 'issue_refund' was called at step 2" in p.stdout
    assert "pass rate fell from 100.0% to 84.8%" in p.stdout  # the figure printed in the README / docs


def test_step_ollama_example_without_ollama_is_not_measured(ex):
    p = eg(ex, "run", "--config", "evalgate-ollama.yaml", "--out", "out/ollama.json", EVALGATE_OLLAMA_URL="http://127.0.0.1:9")
    assert p.returncode == 3 and last_line(p) == "RESULT: not_measured" and not (ex / "out" / "ollama.json").exists()


def test_step_report_html_is_offline(ex):
    eg(ex, "run", "--config", "evalgate.yaml", "--out", "out/results.json")
    p = eg(ex, "report", "--results", "out/results.json", "--baseline", "evalgate-baseline.json", "--html", "out/r.html", "--md", "out/r.md")
    assert p.returncode == 0
    html = (ex / "out" / "r.html").read_text()
    assert "http://" not in html and "https://" not in html and "<script" not in html
