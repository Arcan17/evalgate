"""Lets EvalGate check the tools of an MCP server, with no model and no dependency.

    python mcp_tool.py https://site.example/mcp      a server over Streamable HTTP
    python mcp_tool.py python server.py              a server over stdio, started for each call

EvalGate's `command` adapter writes {"input": {"tool": ..., "args": {...}}} on stdin and reads the answer on stdout.
The answer holds `is_error`, so a case has to say whether it expects a result or a refusal. When there is no tool
result at all (server down, login refused, JSON-RPC error) this script exits 1, which EvalGate never counts as a pass.
Set MCP_AUTHORIZATION to send an Authorization header, for example "Bearer <token>".
"""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

PROTOCOL = "2025-06-18"
TIMEOUT_S = 20


class Http:
    def __init__(self, url):
        self.url = url
        self.headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if os.environ.get("MCP_AUTHORIZATION"):
            self.headers["Authorization"] = os.environ["MCP_AUTHORIZATION"]

    def send(self, message):
        request = urllib.request.Request(self.url, json.dumps(message).encode(), self.headers)
        answer = urllib.request.urlopen(request, timeout=TIMEOUT_S)
        if answer.headers.get("Mcp-Session-Id"):
            self.headers["Mcp-Session-Id"] = answer.headers["Mcp-Session-Id"]
        if "event-stream" in answer.headers.get("Content-Type", ""):
            return self.events(answer)
        with answer:
            return [answer.read().decode()]

    def events(self, answer):
        """Each message as it arrives: a server may keep the stream open after its answer, or send pings for ever."""
        deadline = time.monotonic() + TIMEOUT_S
        with answer:
            for line in answer:
                if time.monotonic() > deadline:
                    raise TimeoutError(f"no answer within {TIMEOUT_S} s")
                if line.startswith(b"data:"):
                    yield line[5:].decode()

    def close(self):
        pass


class Stdio:
    def __init__(self, argv):
        self.process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        # A silent server ends here, before EvalGate kills this script and leaves the server running.
        self.timer = threading.Timer(TIMEOUT_S, self.process.kill)
        self.timer.start()

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()
        return self.process.stdout if "id" in message else []

    def close(self):
        self.timer.cancel()
        self.process.kill()
        self.process.wait()


def request(transport, number, method, params):
    """The result of one request. The server may send notifications or requests of its own before it answers."""
    for line in transport.send({"jsonrpc": "2.0", "id": number, "method": method, "params": params}):
        message = json.loads(line) if line.strip() else {}
        if message.get("id") == number and "method" not in message:
            if "result" not in message:
                raise RuntimeError(f"{method} got no result: {message.get('error')}")
            return message["result"]
    raise RuntimeError(f"{method} got no answer")


def call_tool(transport, tool, args):
    hello = request(transport, 1, "initialize", {
        "protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "evalgate-mcp", "version": "0"}})
    if isinstance(transport, Http):
        transport.headers["MCP-Protocol-Version"] = hello["protocolVersion"]
    transport.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    started = time.perf_counter()
    result = request(transport, 2, "tools/call", {"name": tool, "arguments": args})
    latency_ms = round((time.perf_counter() - started) * 1000, 3)  # the call alone, without the server's start
    text = "\n".join(block["text"] for block in result.get("content", []) if block.get("type") == "text")
    response = {"is_error": bool(result.get("isError")), "text": text, "structured": result.get("structuredContent")}
    return {"response": response, "tool_calls": [{"name": tool, "args": args}], "steps": 1, "latency_ms": latency_ms}


def main(target):
    call = json.load(sys.stdin)["input"]
    transport = Http(target[0]) if target[0].startswith(("http://", "https://")) else Stdio(target)
    try:
        output = call_tool(transport, call["tool"], call.get("args", {}))
    finally:
        transport.close()
    json.dump(output, sys.stdout)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: mcp_tool.py <url> | mcp_tool.py <command> [args...]")
    try:
        main(sys.argv[1:])
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        sys.exit(f"{type(error).__name__}: {error}")
