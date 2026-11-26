"""JSON (de)serialisation of a SuiteResult (see contracts/results-baseline.md)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import FORMAT_VERSION
from .errors import UsageError
from .model import CaseResult, RunResult, SuiteResult


def _run(r: RunResult) -> dict[str, Any]:
    return {"repetition": r.repetition, "status": r.status, "reasons": r.reasons, "output": r.output,
            "cost_usd": r.cost_usd, "latency_ms": r.latency_ms, "steps": r.steps, "source": r.source, "notes": r.notes}


def to_dict(s: SuiteResult) -> dict[str, Any]:
    return {
        "format_version": s.format_version,
        "evalgate_version": s.evalgate_version,
        "status": s.status,
        "reason": s.reason,
        "summary": s.summary,
        "cases": [
            {"id": c.case_id, "fingerprint": c.fingerprint, "state": c.state, "passed": c.passed, "total": c.total,
             "pass_rate": c.pass_rate, "consistency": c.consistency, "critical": c.critical, "tags": c.tags,
             "cost_median": c.cost_median, "latency_p50": c.latency_p50, "latency_p95": c.latency_p95,
             "reasons": c.reasons, "runs": [_run(r) for r in c.runs]}
            for c in s.cases
        ],
        "judge": s.judge,
    }


def from_dict(d: dict[str, Any]) -> SuiteResult:
    if d.get("format_version") != FORMAT_VERSION:
        raise UsageError(f"unsupported results format_version {d.get('format_version')!r}")
    cases = []
    for c in d["cases"]:
        runs = [RunResult(c["id"], r["repetition"], r["status"], r["reasons"], r.get("output"), r.get("cost_usd"),
                          r.get("latency_ms"), r.get("steps"), r.get("source", "rules"), r.get("notes", []))
                for r in c.get("runs", [])]
        cases.append(CaseResult(
            case_id=c["id"], fingerprint=c["fingerprint"], critical=c["critical"], tags=c["tags"], runs=runs,
            passed=c["passed"], total=c["total"], pass_rate=c["pass_rate"], state=c["state"],
            consistency=c["consistency"], cost_median=c["cost_median"], latency_p50=c["latency_p50"],
            latency_p95=c["latency_p95"], reasons=c["reasons"],
        ))
    return SuiteResult(status=d["status"], reason=d.get("reason"), cases=cases,
                       evalgate_version=d.get("evalgate_version", "?"), format_version=d["format_version"],
                       judge=d.get("judge"))


def write_results(path: Path, s: SuiteResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(to_dict(s), indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")


def read_results(path: Path) -> SuiteResult:
    try:
        return from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
    except OSError as exc:
        raise UsageError(f"cannot read results file {path}: {exc.strerror}") from exc
    except (ValueError, KeyError) as exc:
        raise UsageError(f"results file {path} is not a valid EvalGate results file") from exc
