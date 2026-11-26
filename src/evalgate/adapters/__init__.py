from __future__ import annotations

from pathlib import Path
from typing import Any

from ..errors import AdapterError
from .base import Adapter, normalize_output  # noqa: F401
from .command import CommandAdapter
from .http import HttpAdapter
from .pyfunc import PythonAdapter


def build_adapter(cfg: dict[str, Any], base_dir: Path) -> Adapter:
    kind = cfg.get("type")
    timeout = cfg.get("timeout_s", 30)
    if kind == "python":
        return PythonAdapter(cfg["target"], timeout, Path(base_dir))
    if kind == "http":
        return HttpAdapter(cfg["url"], timeout)
    if kind == "command":
        return CommandAdapter(cfg["argv"], timeout, Path(base_dir))
    raise AdapterError(f"unknown adapter type {kind!r}")
