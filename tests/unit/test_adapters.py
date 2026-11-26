import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from evalgate.adapters import build_adapter
from evalgate.adapters.base import normalize_output
from evalgate.errors import AdapterError, AdapterTimeout


def test_normalize_requires_response_and_keeps_missing_as_none():
    o = normalize_output({"response": "hi"})
    assert o.response == "hi" and o.cost_usd is None and o.latency_ms is None and o.steps is None
    with pytest.raises(AdapterError, match="response"):
        normalize_output({"tool_calls": []})
    with pytest.raises(AdapterError):
        normalize_output("just text")
    o = normalize_output({"response": "x", "tool_calls": [{"name": "a"}], "cost_usd": 0.5, "latency_ms": 3, "steps": 2})
    assert o.tool_calls == [{"name": "a", "args": {}}] and o.cost_usd == 0.5 and o.steps == 2
    with pytest.raises(AdapterError, match="tool_calls"):
        normalize_output({"response": "x", "tool_calls": [{"nope": 1}]})


def test_python_adapter_calls_function(tmp_path, monkeypatch):
    (tmp_path / "myagent.py").write_text("def run(x):\n    return {'response': x.upper(), 'tool_calls': []}\n")
    ad = build_adapter({"type": "python", "target": "myagent:run", "timeout_s": 5}, base_dir=tmp_path)
    assert ad.call("hi").response == "HI"
    sys.modules.pop("myagent", None)


def test_python_adapter_timeout_does_not_hang(tmp_path):
    (tmp_path / "slowagent.py").write_text("import time\ndef run(x):\n    time.sleep(5)\n    return {'response': 'late'}\n")
    ad = build_adapter({"type": "python", "target": "slowagent:run", "timeout_s": 0.2}, base_dir=tmp_path)
    start = time.perf_counter()
    with pytest.raises(AdapterTimeout):
        ad.call("x")
    assert time.perf_counter() - start < 2
    sys.modules.pop("slowagent", None)


def test_python_adapter_exception_becomes_adapter_error(tmp_path):
    (tmp_path / "boomagent.py").write_text("def run(x):\n    raise ValueError('boom')\n")
    ad = build_adapter({"type": "python", "target": "boomagent:run", "timeout_s": 5}, base_dir=tmp_path)
    with pytest.raises(AdapterError, match="boom"):
        ad.call("x")
    sys.modules.pop("boomagent", None)


def test_python_adapter_missing_target(tmp_path):
    with pytest.raises(AdapterError, match="cannot import"):
        build_adapter({"type": "python", "target": "nosuchmod:run", "timeout_s": 5}, base_dir=tmp_path).call("x")


def test_command_adapter_json_over_stdin_stdout_without_shell(tmp_path):
    script = tmp_path / "agent.py"
    script.write_text("import sys, json\nd = json.load(sys.stdin)\nprint(json.dumps({'response': d['input'][::-1]}))\n")
    ad = build_adapter({"type": "command", "argv": [sys.executable, str(script)], "timeout_s": 10}, base_dir=tmp_path)
    assert ad.call("abc").response == "cba"
    # no shell: metacharacters are plain arguments, never interpreted
    ad2 = build_adapter({"type": "command", "argv": [sys.executable, str(script), "; echo pwned"], "timeout_s": 10}, base_dir=tmp_path)
    assert ad2.call("abc").response == "cba"


def test_command_adapter_failure_modes(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("import sys\nsys.stderr.write('kaboom')\nsys.exit(3)\n")
    with pytest.raises(AdapterError, match="exit code 3.*kaboom"):
        build_adapter({"type": "command", "argv": [sys.executable, str(bad)], "timeout_s": 10}, base_dir=tmp_path).call("x")
    notjson = tmp_path / "nj.py"
    notjson.write_text("print('not json')\n")
    with pytest.raises(AdapterError, match="not valid JSON"):
        build_adapter({"type": "command", "argv": [sys.executable, str(notjson)], "timeout_s": 10}, base_dir=tmp_path).call("x")
    hang = tmp_path / "hang.py"
    hang.write_text("import time\ntime.sleep(10)\n")
    with pytest.raises(AdapterTimeout):
        build_adapter({"type": "command", "argv": [sys.executable, str(hang)], "timeout_s": 0.3}, base_dir=tmp_path).call("x")
    with pytest.raises(AdapterError, match="cannot start"):
        build_adapter({"type": "command", "argv": ["/definitely/not/a/binary"], "timeout_s": 5}, base_dir=tmp_path).call("x")


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/boom":
            self.send_response(500); self.end_headers(); return
        if self.path == "/slow":
            time.sleep(2)
        payload = json.dumps({"response": f"echo:{body['input']}", "cost_usd": 0.002}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_http_adapter(server, tmp_path):
    out = build_adapter({"type": "http", "url": server + "/run", "timeout_s": 5}, base_dir=tmp_path).call("hi")
    assert out.response == "echo:hi" and out.cost_usd == 0.002
    with pytest.raises(AdapterError, match="HTTP 500"):
        build_adapter({"type": "http", "url": server + "/boom", "timeout_s": 5}, base_dir=tmp_path).call("hi")
    with pytest.raises(AdapterTimeout):
        build_adapter({"type": "http", "url": server + "/slow", "timeout_s": 0.3}, base_dir=tmp_path).call("hi")
    with pytest.raises(AdapterError, match="http"):
        build_adapter({"type": "http", "url": "file:///etc/passwd", "timeout_s": 5}, base_dir=tmp_path)


def test_unknown_adapter_type(tmp_path):
    with pytest.raises(AdapterError, match="unknown adapter type"):
        build_adapter({"type": "ftp"}, base_dir=tmp_path)


def test_command_failure_reports_the_exception_line_not_the_whole_traceback(tmp_path):
    script = tmp_path / "crash.py"
    script.write_text("raise ConnectionRefusedError('model server is down')\n")
    with pytest.raises(AdapterError) as err:
        build_adapter({"type": "command", "argv": [sys.executable, str(script)], "timeout_s": 10}, base_dir=tmp_path).call("x")
    msg = str(err.value)
    assert "ConnectionRefusedError: model server is down" in msg
    assert "Traceback" not in msg and "\n" not in msg and str(tmp_path) not in msg
