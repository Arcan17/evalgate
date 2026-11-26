"""Run cases against an agent and build the suite result."""
from __future__ import annotations

import time

from .cases import case_fingerprint
from .checks import evaluate, response_text
from .errors import AdapterError, AdapterTimeout
from .model import MEASURED, NOT_MEASURED, OUTPUT_LIMIT, Case, RunResult, SuiteResult, build_case_result


def _truncate(text: str) -> str:
    return text if len(text) <= OUTPUT_LIMIT else text[:OUTPUT_LIMIT] + "…"


def run_once(case: Case, adapter, repetition: int, store_output: bool) -> RunResult:
    started = time.perf_counter()
    try:
        out = adapter.call(case.input)
    except AdapterTimeout as exc:
        return RunResult(case.id, repetition, "timeout", [str(exc)], None, None, None, None)
    except AdapterError as exc:
        return RunResult(case.id, repetition, "error", [str(exc)], None, None, None, None)
    wall_ms = (time.perf_counter() - started) * 1000
    if out.latency_ms is None:  # prefer what the agent reports; otherwise wall-clock time
        out.latency_ms = round(wall_ms, 3)
    result = evaluate(case, out)
    steps = out.steps if out.steps is not None else len(out.tool_calls)
    return RunResult(
        case.id, repetition, "pass" if result.ok else "fail", result.reasons,
        _truncate(response_text(out.response)) if store_output else None,
        out.cost_usd, out.latency_ms, steps, notes=result.notes,
    )


def run_suite(
    cases: list[Case], adapter, *, default_repetitions: int = 1,
    repetitions_override: int | None = None, store_output: bool = True,
) -> SuiteResult:
    results = []
    for case in cases:
        reps = repetitions_override or case.repetitions or default_repetitions
        runs = [run_once(case, adapter, i + 1, store_output) for i in range(reps)]
        results.append(build_case_result(case.id, case_fingerprint(case), case.critical, case.tags, runs))
    answered = sum(1 for c in results for r in c.runs if r.status in ("pass", "fail"))
    if answered == 0:
        failures = [r for c in results for r in c.runs]
        timeouts = sum(1 for r in failures if r.status == "timeout")
        first = next((r.reasons[0] for r in failures if r.reasons), "no details")
        return SuiteResult(
            status=NOT_MEASURED,
            reason=(f"the agent never produced a response ({len(failures) - timeouts} error(s), "
                    f"{timeouts} timeout(s)); first problem: {first}"),
            cases=results,
        )
    return SuiteResult(status=MEASURED, reason=None, cases=results)


def not_started(reason: str) -> SuiteResult:
    """The agent could not even be started (e.g. its module cannot be imported)."""
    return SuiteResult(status=NOT_MEASURED, reason=f"the agent could not be started: {reason}", cases=[])
