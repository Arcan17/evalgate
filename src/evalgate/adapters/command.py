"""`command` adapter: JSON on stdin -> JSON on stdout. Never uses a shell."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from ..errors import AdapterError, AdapterTimeout
from ..model import AgentOutput
from .base import normalize_output


def _last_line(stderr: str) -> str:
    """The last non-empty stderr line (for a Python traceback: the exception itself), short and single-line."""
    lines = [ln.strip() for ln in stderr.splitlines() if ln.strip()]
    return lines[-1][:200] if lines else "no error output"


class CommandAdapter:
    def __init__(self, argv: list[str], timeout_s: float, base_dir: Path):
        self._argv, self._timeout, self._cwd = list(argv), timeout_s, base_dir

    def call(self, input: Any) -> AgentOutput:
        try:
            proc = subprocess.run(  # noqa: S603 - argv list, shell=False by design
                self._argv, input=json.dumps({"input": input}), capture_output=True, text=True,
                timeout=self._timeout, shell=False, cwd=self._cwd,
            )
        except subprocess.TimeoutExpired as exc:
            raise AdapterTimeout(f"command did not answer within {self._timeout:g} s") from exc
        except OSError as exc:
            raise AdapterError(f"cannot start command {self._argv[0]!r}: {exc.strerror or exc}") from exc
        if proc.returncode != 0:
            raise AdapterError(f"command failed with exit code {proc.returncode}: {_last_line(proc.stderr)}")
        try:
            raw = json.loads(proc.stdout)
        except ValueError as exc:
            raise AdapterError("command output is not valid JSON") from exc
        return normalize_output(raw)
