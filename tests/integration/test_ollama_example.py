"""The optional Ollama example must degrade to NOT MEASURED (never a fake pass) when Ollama is absent."""
import json
import sys
from pathlib import Path

from evalgate.cli import main

EX = Path(__file__).resolve().parents[2] / "examples"


def test_without_ollama_the_example_is_not_measured(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("EVALGATE_OLLAMA_URL", "http://127.0.0.1:9")  # nothing listens here
    cfg = tmp_path / "evalgate.yaml"
    cfg.write_text(
        f"agent: {{type: command, argv: ['{sys.executable}', '{EX / 'ollama_agent' / 'agent.py'}'], timeout_s: 20}}\n"
        f"cases: ['{EX / 'cases-ollama'}']\nrepetitions: 1\n")
    out = tmp_path / "r.json"
    assert main(["run", "--config", str(cfg), "--out", str(out)]) == 3
    text = capsys.readouterr().out
    assert "NOT MEASURED" in text and not out.exists()
    assert json.loads((tmp_path / "r.not-measured.json").read_text())["status"] == "not_measured"
    assert main(["run", "--config", str(cfg), "--out", str(out), "--allow-not-measured"]) == 0


def test_the_ollama_cases_are_valid():
    assert main(["validate", str(EX / "cases-ollama")]) == 0
