"""Helpers to build synthetic suites for baseline/gate tests."""
from evalgate.model import MEASURED, RunResult, SuiteResult, build_case_result


def case(cid, state="pass", *, critical=False, tags=(), cost=0.001, p95=100.0, fp=None, runs=None):
    n = runs or 1
    passed = {"pass": n, "fail": 0, "flaky": max(1, n // 2) if n > 1 else 0}[state]
    if state == "flaky" and n == 1:
        n, passed = 2, 1
    rs = [
        RunResult(cid, i + 1, "pass" if i < passed else "fail", [] if i < passed else [f"{cid} failed"],
                  "out", cost, p95, 2)
        for i in range(n)
    ]
    return build_case_result(cid, fp or f"sha256:{cid}", critical, list(tags), rs)


def suite(*cases):
    return SuiteResult(status=MEASURED, reason=None, cases=list(cases))
