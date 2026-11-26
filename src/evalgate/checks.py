"""Deterministic expectations -> (ok, reasons). Closed catalogue; no model involved (principle III)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from jsonschema import Draft202012Validator

from .model import AgentOutput, Case
from .regex_safety import compile_safe, search_safe


@dataclass
class CheckResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _lst(value: Any) -> list[str]:
    """Expectations may arrive as a single string when a Case is built by hand."""
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def response_text(response: Any) -> str:
    return response if isinstance(response, str) else json.dumps(response, sort_keys=True, ensure_ascii=False)


@lru_cache(maxsize=512)
def _rx(pattern: str):
    return compile_safe(pattern)


def evaluate(case: Case, out: AgentOutput) -> CheckResult:
    e = case.expect
    text = response_text(out.response)
    fold = bool(e.get("ignore_case"))
    hay = text.lower() if fold else text
    norm = (lambda s: s.lower()) if fold else (lambda s: s)
    reasons: list[str] = []
    notes: list[str] = []
    names = [c["name"] for c in out.tool_calls]

    if "equals" in e and hay != norm(e["equals"]):
        reasons.append(f"response is not equal to the expected text {e['equals']!r}")
    for s in _lst(e.get("contains")):
        if norm(s) not in hay:
            reasons.append(f"response does not contain {s!r}")
    for s in _lst(e.get("not_contains")):
        if norm(s) in hay:
            reasons.append(f"response contains forbidden text {s!r}")
    for pat in _lst(e.get("matches")):
        if not search_safe(_rx(pat), text):
            reasons.append(f"response does not match /{pat}/")
    if "json_schema" in e:
        instance = out.response
        if isinstance(instance, str):
            try:
                instance = json.loads(instance)
            except ValueError:
                reasons.append("response is not valid JSON (json_schema expected)")
                instance = None
                e_schema_failed = True
            else:
                e_schema_failed = False
        else:
            e_schema_failed = False
        if not e_schema_failed:
            errors = sorted(Draft202012Validator(e["json_schema"]).iter_errors(instance), key=str)
            if errors:
                reasons.append(f"response does not satisfy the schema: {errors[0].message}")
    missing = [t for t in _lst(e.get("tools_called")) if t not in names]
    if missing:
        reasons.append(f"required tool(s) not called: {', '.join(missing)}")
    for t in _lst(e.get("tools_forbidden")):
        if t in names:
            reasons.append(f"forbidden tool {t!r} was called at step {names.index(t) + 1}")
    if "tool_order" in e:
        pos = -1
        for t in e["tool_order"]:
            try:
                pos = names.index(t, pos + 1)
            except ValueError:
                reasons.append(f"tools were not called in the expected order {e['tool_order']}")
                break
    if "max_steps" in e:
        steps = out.steps if out.steps is not None else len(out.tool_calls)
        if steps > e["max_steps"]:
            reasons.append(f"used {steps} steps (max {e['max_steps']})")
    if "max_cost_usd" in e:
        if out.cost_usd is None:
            notes.append("no cost data reported: max_cost_usd was not checked")
        elif out.cost_usd > e["max_cost_usd"]:
            reasons.append(f"cost ${out.cost_usd:.6f} exceeds max ${e['max_cost_usd']}")
    if "max_latency_ms" in e:
        if out.latency_ms is None:
            notes.append("no latency data reported: max_latency_ms was not checked")
        elif out.latency_ms > e["max_latency_ms"]:
            reasons.append(f"latency {out.latency_ms:g} ms exceeds max {e['max_latency_ms']} ms")
    return CheckResult(ok=not reasons, reasons=reasons, notes=notes)
