"""Regression gate: compare a run with the baseline and decide (see research.md D7)."""
from __future__ import annotations

from typing import Any

from .model import PASS, GateVerdict, SuiteResult, Thresholds, Violation

RANK = {"pass": 2, "flaky": 1, "fail": 0}


def compare(results: SuiteResult, baseline: dict[str, Any], th: Thresholds) -> GateVerdict:
    base_cases: dict[str, Any] = baseline["cases"]
    verdict = GateVerdict(status="pass")
    comparable = []

    def violate(kind, case_id, before, after, threshold, message):
        verdict.violations.append(Violation(kind, case_id, before, after, threshold, message))

    for c in results.cases:
        b = base_cases.get(c.case_id)
        if b is None:
            verdict.new_cases.append(c.case_id)
            if c.critical and c.state != PASS:
                violate("critical_failing", c.case_id, None, c.state, PASS,
                        f"new critical case {c.case_id} is {c.state}")
            continue
        if b["fingerprint"] != c.fingerprint:
            verdict.changed_cases.append(c.case_id)  # definition changed: do not compare blindly
            if c.critical and c.state != PASS:
                violate("critical_failing", c.case_id, None, c.state, PASS,
                        f"critical case {c.case_id} (definition changed) is {c.state}")
            continue
        comparable.append((c, b))
        if RANK[c.state] < RANK[b["state"]]:
            if (c.critical or b["critical"]) and th.critical_must_not_regress and b["state"] == PASS:
                violate("critical_regression", c.case_id, b["state"], c.state, PASS,
                        f"critical case {c.case_id}: {b['state']} -> {c.state}")
        elif RANK[c.state] > RANK[b["state"]]:
            verdict.improvements.append(f"{c.case_id}: {b['state']} -> {c.state}")

    current = {c.case_id for c in results.cases}
    verdict.removed_cases = [cid for cid in base_cases if cid not in current]

    if comparable:
        base_runs = sum(b["runs"] for _, b in comparable)
        base_rate = sum(b["pass_rate"] * b["runs"] for _, b in comparable) / base_runs if base_runs else 0.0
        cur_total = sum(c.total for c, _ in comparable)
        cur_rate = sum(c.passed for c, _ in comparable) / cur_total if cur_total else 0.0
        if round(base_rate - cur_rate, 9) > th.max_pass_rate_drop:
            violate("pass_rate_drop", None, round(base_rate, 6), round(cur_rate, 6), th.max_pass_rate_drop,
                    f"pass rate fell from {base_rate:.1%} to {cur_rate:.1%} (allowed drop {th.max_pass_rate_drop:.1%})")

        both = [(c.cost_median, b["cost_median"]) for c, b in comparable
                if c.cost_median is not None and b["cost_median"] is not None]
        if both:
            cur_cost, base_cost = sum(x for x, _ in both), sum(y for _, y in both)
            if base_cost > 0:
                pct = (cur_cost - base_cost) / base_cost * 100
                if round(pct, 6) > th.max_cost_increase_pct:
                    violate("cost_increase", None, round(base_cost, 8), round(cur_cost, 8), th.max_cost_increase_pct,
                            f"cost per run rose {pct:.1f}% (allowed {th.max_cost_increase_pct:g}%)")

        lat = [(c.latency_p95, b["latency_p95"]) for c, b in comparable
               if c.latency_p95 is not None and b["latency_p95"] is not None]
        if lat:
            cur_l, base_l = sum(x for x, _ in lat) / len(lat), sum(y for _, y in lat) / len(lat)
            inc = cur_l - base_l
            if base_l > 0 and (inc / base_l * 100) > th.max_latency_increase_pct and inc > th.latency_abs_floor_ms:
                violate("latency_increase", None, round(base_l, 3), round(cur_l, 3), th.max_latency_increase_pct,
                        f"p95 latency rose {inc / base_l * 100:.1f}% ({base_l:.0f} -> {cur_l:.0f} ms; "
                        f"allowed {th.max_latency_increase_pct:g}% and > {th.latency_abs_floor_ms:g} ms)")

    verdict.status = "fail" if verdict.violations else "pass"
    return verdict
