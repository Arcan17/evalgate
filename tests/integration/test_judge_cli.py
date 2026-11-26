import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from evalgate.cli import main


class _Ollama(BaseHTTPRequestHandler):
    answer = "PASS: fine"

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({"response": type(self).answer}).encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def setup(tmp_path, monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Ollama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("EVALGATE_OLLAMA_URL", f"http://127.0.0.1:{srv.server_port}")
    (tmp_path / "polite.py").write_text("def run(x):\n    return {'response': 'Happy to help!'}\n")
    (tmp_path / "cases.yaml").write_text(
        "cases:\n  - id: tone\n    input: hello\n    judge: 'is the tone friendly?'\n    expect: {contains: ['help']}\n")
    (tmp_path / "evalgate.yaml").write_text("agent: {type: python, target: 'polite:run'}\ncases: ['cases.yaml']\n")
    yield tmp_path
    srv.shutdown()
    sys.modules.pop("polite", None)


def test_judge_is_off_by_default_and_never_runs_unrequested(setup):
    res = setup / "r.json"
    assert main(["run", "--config", str(setup / "evalgate.yaml"), "--out", str(res)]) == 0
    assert json.loads(res.read_text())["judge"] is None


def test_judge_verdicts_are_labelled_stored_apart_and_do_not_gate_by_default(setup, capsys):
    res, base = setup / "r.json", setup / "b.json"
    _Ollama.answer = "FAIL: rude"
    code = main(["run", "--config", str(setup / "evalgate.yaml"), "--out", str(res), "--judge", "ollama:m"])
    out = capsys.readouterr().out
    assert code == 0  # the deterministic verdict is untouched by the judge
    assert "source=judge" in out and "NOT part of the deterministic verdict" in out
    data = json.loads(res.read_text())
    assert data["judge"][0]["source"] == "judge" and data["judge"][0]["passed"] is False
    assert data["cases"][0]["state"] == "pass"
    main(["baseline", "update", "--results", str(res), "--baseline", str(base)])
    assert main(["gate", "--config", str(setup / "evalgate.yaml"), "--baseline", str(base), "--results", str(res)]) == 0
    assert main(["gate", "--config", str(setup / "evalgate.yaml"), "--baseline", str(base), "--results", str(res),
                 "--judge-gates"]) == 1
    assert "judge_failed" in capsys.readouterr().out


def test_a_missing_ollama_is_a_usage_error_not_a_silent_pass(setup, monkeypatch, capsys):
    monkeypatch.setenv("EVALGATE_OLLAMA_URL", "http://127.0.0.1:9")
    code = main(["run", "--config", str(setup / "evalgate.yaml"), "--out", str(setup / "r.json"), "--judge", "ollama:m"])
    assert code == 2 and "unavailable" in capsys.readouterr().err
