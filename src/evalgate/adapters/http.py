"""`http` adapter: POST {"input": ...} -> JSON response. Only http(s) URLs."""
from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from typing import Any

from ..errors import AdapterError, AdapterTimeout
from ..model import AgentOutput
from .base import normalize_output


class HttpAdapter:
    def __init__(self, url: str, timeout_s: float):
        if not url.startswith(("http://", "https://")):
            raise AdapterError("the http adapter only accepts http(s) URLs")
        self._url, self._timeout = url, timeout_s

    def call(self, input: Any) -> AgentOutput:
        req = urllib.request.Request(
            self._url,
            data=json.dumps({"input": input}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310 - scheme checked above
                body = resp.read()
        except urllib.error.HTTPError as exc:
            raise AdapterError(f"agent answered HTTP {exc.code}") from exc
        except TimeoutError as exc:
            raise AdapterTimeout(f"agent did not answer within {self._timeout:g} s") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise AdapterTimeout(f"agent did not answer within {self._timeout:g} s") from exc
            raise AdapterError(f"cannot reach the agent: {exc.reason}") from exc
        try:
            raw = json.loads(body)
        except ValueError as exc:
            raise AdapterError("agent response is not valid JSON") from exc
        return normalize_output(raw)
