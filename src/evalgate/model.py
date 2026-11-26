"""Data model (see specs/001-agent-quality-gate/data-model.md)."""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Any

from . import FORMAT_VERSION, __version__

PASS, FAIL, FLAKY = "pass", "fail", "flaky"
MEASURED, NOT_MEASURED = "measured", "not_measured"
OUTPUT_LIMIT = 500


@dataclass
class Case:
    id: str
    input: Any
    expect: dict[str, Any]
    tags: list[str] = field(default_factory=list)
    critical: bool = False
    repetitions: int | None = None
    judge: str | None = None  # optional model-judged criterion (opt-in, never part of the deterministic verdict)
    file: str | None = None
    line: int | None = None


@dataclass
class AgentOutput:
    response: Any
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    steps: int | None = None
    cost_usd: float | None = None
    latency_ms: float | None = None
    tokens: dict[str, Any] | None = None


@dataclass
class RunResult:
    case_id: str
    repetition: int
    status: str  # pass | fail | error | timeout
    reasons: list[str]
    output: str | None
    cost_usd: float | None
    latency_ms: float | None
    steps: int | None
    source: str = "rules"
    notes: list[str] = field(default_factory=list)


@dataclass
class CaseResult:
    case_id: str
    fingerprint: str
    critical: bool
    tags: list[str]
    runs: list[RunResult]
    passed: int
    total: int
    pass_rate: float
    state: str
    consistency: float
    cost_median: float | None
    latency_p50: float | None
    latency_p95: float | None
    reasons: list[str]


@dataclass
class Thresholds:
    max_pass_rate_drop: float = 0.05
    critical_must_not_regress: bool = True
    max_cost_increase_pct: float = 20
    max_latency_increase_pct: float = 50
    latency_abs_floor_ms: float = 50


@dataclass
class Violation:
    kind: str
    case_id: str | None
    before: Any
    after: Any
    threshold: Any
    message: str


@dataclass
class GateVerdict:
    status: str  # pass | fail
    violations: list[Violation] = field(default_factory=list)
    improvements: list[str] = field(default_factory=list)
    new_cases: list[str] = field(default_factory=list)
    removed_cases: list[str] = field(default_factory=list)
    changed_cases: list[str] = field(default_factory=list)


@dataclass
class SuiteResult:
    status: str  # measured | not_measured
    reason: str | None
    cases: list[CaseResult]
    evalgate_version: str = __version__
    format_version: int = FORMAT_VERSION
    judge: list[dict[str, Any]] | None = None  # model verdicts, kept apart from the rules-based ones

    @property
    def summary(self) -> dict[str, Any]:
        return summarize(self.cases)


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile; None for an empty list."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def build_case_result(
    case_id: str, fingerprint: str, critical: bool, tags: list[str], runs: list[RunResult]
) -> CaseResult:
    total = len(runs)
    passed = sum(1 for r in runs if r.status == "pass")
    state = PASS if passed == total else FAIL if passed == 0 else FLAKY
    costs = [r.cost_usd for r in runs if r.cost_usd is not None]
    lats = [r.latency_ms for r in runs if r.latency_ms is not None]
    reasons: list[str] = []
    for r in runs:
        for reason in r.reasons:
            if reason not in reasons:
                reasons.append(reason)
    return CaseResult(
        case_id=case_id,
        fingerprint=fingerprint,
        critical=critical,
        tags=list(tags),
        runs=runs,
        passed=passed,
        total=total,
        pass_rate=passed / total if total else 0.0,
        state=state,
        consistency=max(passed, total - passed) / total if total else 1.0,
        cost_median=statistics.median(costs) if costs else None,
        latency_p50=percentile(lats, 50),
        latency_p95=percentile(lats, 95),
        reasons=reasons,
    )


def summarize(cases: list[CaseResult]) -> dict[str, Any]:
    runs = sum(c.total for c in cases)
    passed = sum(c.passed for c in cases)
    by_tag: dict[str, dict[str, Any]] = {}
    for c in cases:
        for tag in c.tags:
            t = by_tag.setdefault(tag, {"passed": 0, "total": 0, "cases": 0})
            t["passed"] += c.passed
            t["total"] += c.total
            t["cases"] += 1
    for t in by_tag.values():
        t["pass_rate"] = t["passed"] / t["total"] if t["total"] else 0.0
        del t["passed"], t["total"]
    unanimous = sum(1 for c in cases if c.state != FLAKY)
    return {
        "pass_rate": passed / runs if runs else 0.0,
        "consistency": unanimous / len(cases) if cases else 1.0,
        "cases": len(cases),
        "critical_failed": sum(1 for c in cases if c.critical and c.state != PASS),
        "by_tag": by_tag,
    }
