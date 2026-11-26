"""Shared view of a run (and its comparison with the baseline) used by both report formats."""
from __future__ import annotations

from typing import Any

from ..gate import RANK, compare
from ..model import NOT_MEASURED, SuiteResult, Thresholds


def build_view(suite: SuiteResult, baseline: dict[str, Any] | None = None, th: Thresholds | None = None) -> dict[str, Any]:
    verdict = compare(suite, baseline, th or Thresholds()) if baseline and suite.status != NOT_MEASURED else None
    rows = []
    for c in suite.cases:
        b = baseline["cases"].get(c.case_id) if baseline else None
        if baseline is None:
            change = ""
        elif b is None:
            change = "new"
        elif b["fingerprint"] != c.fingerprint:
            change = "changed"
        elif RANK[c.state] < RANK[b["state"]]:
            change = "worse"
        elif RANK[c.state] > RANK[b["state"]]:
            change = "better"
        else:
            change = "same"
        rows.append({
            "id": c.case_id, "state": c.state, "critical": c.critical, "tags": c.tags, "passed": c.passed,
            "total": c.total, "change": change, "before": b["state"] if b else None, "reasons": c.reasons,
            "cost_median": c.cost_median, "latency_p95": c.latency_p95,
        })
    order = {"worse": 0, "changed": 1, "new": 2, "better": 3, "same": 4, "": 5}
    rows.sort(key=lambda r: (order[r["change"]], r["state"] == "pass", r["id"]))
    return {
        "not_measured": suite.status == NOT_MEASURED, "reason": suite.reason, "summary": suite.summary,
        "rows": rows, "verdict": verdict, "judge": suite.judge, "version": suite.evalgate_version,
        "has_baseline": baseline is not None,
    }
