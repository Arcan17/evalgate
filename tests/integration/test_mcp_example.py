"""examples/mcp: a tool result, a refusal and no answer at all are three different outcomes, over stdio and HTTP."""
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path

import pytest

from evalgate.cli import main

MCP = Path(__file__).resolve().parents[2] / "examples" / "mcp"
SERVER = [sys.executable, "server.py"]
GOOD = {"day": "2030-01-15", "near": [48.85, 2.35]}


@pytest.fixture(autouse=True)
def _in_the_example_with_this_python(monkeypatch):
    monkeypatch.chdir(MCP)
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
    monkeypatch.delenv("MCP_AUTHORIZATION", raising=False)


def call(target, tool="check_table", args=GOOD, env=None):
    return subprocess.run([sys.executable, "mcp_tool.py", *target], input=json.dumps({"input": {"tool": tool, "args": args}}),
                          capture_output=True, text=True, timeout=30, env={**os.environ, **(env or {})})


def test_the_gate_passes_on_the_committed_baseline(capsys):
    assert main(["gate"]) == 0
    assert "RESULT: pass" in capsys.readouterr().out


def test_the_gate_fails_when_the_next_version_breaks_its_callers(capsys):
    assert main(["gate", "--config", "evalgate-breaking.yaml"]) == 1
    out = capsys.readouterr().out
    assert "critical case finds-a-free-time: pass -> fail" in out


def test_a_server_that_does_not_answer_is_not_measured(tmp_path, capsys):
    config = tmp_path / "evalgate.yaml"
    config.write_text(json.dumps({
        "agent": {"type": "command", "argv": [sys.executable, str(MCP / "mcp_tool.py"), sys.executable, "-c", ""]},
        "cases": [str(MCP / "cases.yaml")]}))
    assert main(["gate", "--config", str(config), "--baseline", "evalgate-baseline.json"]) == 3
    assert "NOT MEASURED" in capsys.readouterr().out


def test_a_refusal_is_a_response_that_says_so():
    response = json.loads(call(SERVER, args={**GOOD, "day": "tomorrow"}).stdout)["response"]
    assert response["is_error"] is True
    assert "day:" in response["text"]


def test_a_json_rpc_error_is_no_response():
    done = call(SERVER, tool="unknown")
    assert (done.returncode, done.stdout) == (1, "")
    assert "tools/call got no result" in done.stderr


@pytest.fixture
def http_server():
    """The example server over HTTP: an event stream with a notification first, a session and, when set, a login."""
    seen = {"token": None, "sessions": [], "versions": []}
    stdio = subprocess.Popen(SERVER, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen["sessions"].append(self.headers.get("Mcp-Session-Id"))
            seen["versions"].append(self.headers.get("MCP-Protocol-Version"))
            if seen["token"] and self.headers.get("Authorization") != seen["token"]:
                return self.send_error(401)
            if "id" not in message:
                self.send_response(202)
                self.send_header("Content-Length", "0")
                return self.end_headers()
            stdio.stdin.write(json.dumps(message) + "\n")
            stdio.stdin.flush()
            notice = json.dumps({"jsonrpc": "2.0", "method": "notifications/message", "params": {}})
            body = f"event: message\ndata: {notice}\n\nevent: message\ndata: {stdio.stdout.readline().strip()}\n\n".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Mcp-Session-Id", "s-1")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    seen["url"] = f"http://127.0.0.1:{server.server_port}/mcp"
    yield seen
    server.shutdown()
    server.server_close()
    stdio.kill()
    stdio.wait()


def test_a_server_over_http_answers_the_same(http_server):
    output = json.loads(call([http_server["url"]]).stdout)
    assert output["response"]["text"] == '["19:30"]'
    assert output["tool_calls"] == [{"name": "check_table", "args": GOOD}]
    assert http_server["sessions"] == [None, "s-1", "s-1"]
    assert http_server["versions"] == [None, "2025-06-18", "2025-06-18"]


def test_a_refused_login_is_no_response_and_the_token_stays_out_of_the_output(http_server):
    http_server["token"] = "Bearer right"
    refused = call([http_server["url"]], env={"MCP_AUTHORIZATION": "Bearer wrong"})
    assert refused.returncode == 1 and "401" in refused.stderr and "wrong" not in refused.stderr
    assert call([http_server["url"]], env={"MCP_AUTHORIZATION": "Bearer right"}).returncode == 0


@pytest.fixture
def tool():
    spec = importlib.util.spec_from_file_location("mcp_tool", MCP / "mcp_tool.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def open_stream():
    """A server that answers, then keeps its event stream open. With `pings` it only sends comments."""
    seen, release = {"pings": False}, threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            try:
                while seen["pings"] and not release.wait(0.05):
                    self.wfile.write(b": ping\n\n")
                self.wfile.write(f'data: {json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": {}})}\n\n'.encode())
                release.wait(10)
            except OSError:
                pass

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    seen["url"] = f"http://127.0.0.1:{server.server_port}/mcp"
    yield seen
    release.set()
    server.shutdown()
    server.server_close()


def test_an_answer_counts_while_its_stream_stays_open(tool, open_stream, monkeypatch):
    monkeypatch.setattr(tool, "TIMEOUT_S", 2)
    assert tool.request(tool.Http(open_stream["url"]), 1, "tools/call", {}) == {}


def test_a_stream_of_pings_alone_ends_at_the_deadline(tool, open_stream, monkeypatch):
    monkeypatch.setattr(tool, "TIMEOUT_S", 0.5)
    open_stream["pings"] = True
    with pytest.raises(TimeoutError):
        tool.request(tool.Http(open_stream["url"]), 1, "tools/call", {})


def test_a_silent_server_over_stdio_is_stopped(tool, monkeypatch):
    monkeypatch.setattr(tool, "TIMEOUT_S", 0.5)
    transport = tool.Stdio([sys.executable, "-c", "import time; time.sleep(20)"])
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="no answer"):
        tool.request(transport, 1, "initialize", {})
    transport.close()
    assert time.monotonic() - started < 10 and transport.process.poll() is not None
