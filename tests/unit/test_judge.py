import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from evalgate.errors import AdapterError, UsageError
from evalgate.judge import JudgeVerdict, OllamaJudge, apply_judge, parse_judge_spec
from evalgate.model import AgentOutput, Case
from evalgate.runner import run_suite


class Agent:
    def call(self, _input):
        return AgentOutput(response="a polite answer")


class FakeJudge:
    name = "fake:judge"

    def __init__(self, passed=True):
        self.passed, self.seen = passed, []

    def judge(self, criterion, user_input, response):
        self.seen.append((criterion, user_input, response))
        return JudgeVerdict(self.passed, "because")


def cases(judged=True):
    return [Case(id="tone", input="hi", expect={"contains": ["polite"]}, judge="is the tone polite?" if judged else None),
            Case(id="plain", input="hi", expect={"contains": ["answer"]})]


def test_without_a_judge_nothing_is_model_based():
    suite = run_suite(cases(), Agent())
    assert suite.judge is None and suite.status == "measured"


def test_judge_only_evaluates_cases_with_a_criterion_and_is_labelled():
    suite = run_suite(cases(), Agent())
    j = FakeJudge()
    apply_judge(cases(), suite, j)
    assert [v["case_id"] for v in suite.judge] == ["tone"]
    v = suite.judge[0]
    assert v["source"] == "judge" and v["judge"] == "fake:judge" and v["passed"] is True
    assert j.seen == [("is the tone polite?", "hi", "a polite answer")]


def test_judge_verdicts_never_change_the_deterministic_state():
    suite = run_suite(cases(), Agent())
    apply_judge(cases(), suite, FakeJudge(passed=False))
    assert all(c.state == "pass" for c in suite.cases) and suite.summary["pass_rate"] == 1.0


def test_no_stored_output_means_no_verdict_not_a_pass():
    suite = run_suite(cases(), Agent(), store_output=False)
    apply_judge(cases(), suite, FakeJudge())
    assert suite.judge[0]["passed"] is None


def test_parse_spec():
    assert parse_judge_spec("ollama:qwen3:4b").name == "ollama:qwen3:4b"
    for bad in ("gpt:4", "ollama:", "nonsense"):
        with pytest.raises(UsageError):
            parse_judge_spec(bad)


class _Ollama(BaseHTTPRequestHandler):
    answer = "PASS: sounds polite"

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        body = json.dumps({"response": type(self).answer}).encode()
        self.send_response(200); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def ollama():
    srv = HTTPServer(("127.0.0.1", 0), _Ollama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_ollama_judge_parses_pass_fail_and_garbage(ollama):
    j = OllamaJudge("m", base_url=ollama, timeout_s=5)
    _Ollama.answer = "PASS: sounds polite"
    assert j.judge("c", "i", "r") == JudgeVerdict(True, "sounds polite")
    _Ollama.answer = "FAIL: rude"
    assert j.judge("c", "i", "r").passed is False
    _Ollama.answer = "I am not sure"
    v = j.judge("c", "i", "r")
    assert v.passed is False and "unparseable" in v.rationale


def test_unavailable_judge_is_an_error_not_a_pass():
    with pytest.raises(AdapterError, match="unavailable"):
        OllamaJudge("m", base_url="http://127.0.0.1:9", timeout_s=1).judge("c", "i", "r")
