"""Versioned baseline: the accepted state of every case. It never stores agent inputs or outputs."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import FORMAT_VERSION, __version__
from .errors import BaselineError
from .model import MEASURED, SuiteResult


def to_baseline(suite: SuiteResult) -> dict[str, Any]:
    if suite.status != MEASURED:
        raise BaselineError("these results are not measured (no usable data): refusing to use them as a baseline")
    return {
        "format_version": FORMAT_VERSION,
        "created_with": f"evalgate {__version__}",
        "cases": {
            c.case_id: {
                "fingerprint": c.fingerprint, "state": c.state, "pass_rate": c.pass_rate, "runs": c.total,
                "critical": c.critical, "cost_median": c.cost_median,
                "latency_p50": c.latency_p50, "latency_p95": c.latency_p95,
            }
            for c in suite.cases
        },
    }


def write_baseline(path: Path | str, suite: SuiteResult) -> None:
    data = to_baseline(suite)  # raises before touching the file
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_baseline(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        raise BaselineError(
            f"no baseline found at {p}; create one explicitly with `evalgate baseline update` (the gate never creates it)"
        )
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise BaselineError(f"baseline {p} is not valid JSON") from exc
    if not isinstance(data, dict) or data.get("format_version") != FORMAT_VERSION:
        raise BaselineError(
            f"unsupported baseline format_version {data.get('format_version') if isinstance(data, dict) else None!r} "
            f"(this EvalGate reads {FORMAT_VERSION})"
        )
    if not isinstance(data.get("cases"), dict):
        raise BaselineError(f"baseline {p} is missing 'cases'")
    return data
