"""`python` adapter: `package.module:function(input) -> dict`, run in a worker thread with a time limit.

Known limit: a thread that never finishes cannot be killed; it is abandoned (daemon thread) and the case is
recorded as `timeout`. For full isolation use the `command` adapter.
"""
from __future__ import annotations

import importlib
import sys
import threading
from pathlib import Path
from typing import Any

from ..errors import AdapterError, AdapterTimeout
from ..model import AgentOutput
from .base import normalize_output


class PythonAdapter:
    def __init__(self, target: str, timeout_s: float, base_dir: Path):
        if ":" not in target:
            raise AdapterError(f"python target must look like 'package.module:function', got {target!r}")
        module, _, name = target.partition(":")
        base = str(base_dir)
        if base not in sys.path:
            sys.path.insert(0, base)
        try:
            self._fn = getattr(importlib.import_module(module), name)
        except (ImportError, AttributeError) as exc:
            raise AdapterError(f"cannot import {target!r}: {exc}") from exc
        self._timeout = timeout_s

    def call(self, input: Any) -> AgentOutput:
        box: dict[str, Any] = {}

        def work() -> None:
            try:
                box["value"] = self._fn(input)
            except BaseException as exc:  # noqa: BLE001 - report any agent failure as a case error
                box["error"] = exc

        t = threading.Thread(target=work, daemon=True)
        t.start()
        t.join(self._timeout)
        if t.is_alive():
            raise AdapterTimeout(f"agent did not answer within {self._timeout:g} s")
        if "error" in box:
            e = box["error"]
            raise AdapterError(f"agent raised {type(e).__name__}: {e}")
        return normalize_output(box["value"])
