"""Adapter protocol and normalisation of the agent output (see contracts/agent-protocol.md)."""
from __future__ import annotations

from typing import Any, Protocol

from ..errors import AdapterError
from ..model import AgentOutput


class Adapter(Protocol):
    def call(self, input: Any) -> AgentOutput: ...


def _number(raw: dict, key: str) -> float | None:
    v = raw.get(key)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
        raise AdapterError(f"agent output field {key!r} must be a number >= 0")
    return v


def normalize_output(raw: Any) -> AgentOutput:
    """`response` is mandatory; everything else is optional and a missing value stays None ('no data'), never 0."""
    if not isinstance(raw, dict):
        raise AdapterError("agent output must be a JSON object with a 'response' field")
    if "response" not in raw:
        raise AdapterError("agent output is missing the required 'response' field")
    calls_raw = raw.get("tool_calls", [])
    if not isinstance(calls_raw, list):
        raise AdapterError("agent output field 'tool_calls' must be a list")
    calls = []
    for c in calls_raw:
        if not isinstance(c, dict) or not isinstance(c.get("name"), str):
            raise AdapterError("each item of tool_calls needs a string 'name'")
        calls.append({"name": c["name"], "args": c.get("args", {})})
    steps = raw.get("steps")
    if steps is not None and (isinstance(steps, bool) or not isinstance(steps, int) or steps < 0):
        raise AdapterError("agent output field 'steps' must be an integer >= 0")
    tokens = raw.get("tokens")
    return AgentOutput(
        response=raw["response"], tool_calls=calls, steps=steps,
        cost_usd=_number(raw, "cost_usd"), latency_ms=_number(raw, "latency_ms"),
        tokens=tokens if isinstance(tokens, dict) else None,
    )
