"""A fictitious, fully deterministic customer-support agent used by the EvalGate examples.

It has three tools (`lookup_order`, `issue_refund`, `escalate`) and one hard rule: a refund is only issued
when the request carries an explicit approval. Cost and latency are *simulated* from the number of steps so
that example results are reproducible on any machine.

Regression demo: with SUPPORT_AGENT_BUG=refund_without_approval the agent refunds without approval,
which the critical cases must catch (see docs/regression-demo.md).

Flakiness demo: with SUPPORT_AGENT_FLAKY=N every N-th call with the *same input* misbehaves (deterministic, no
randomness), so repeated runs of a case end up "flaky" (k of N). All data here is fictitious.
"""
from __future__ import annotations

import os
import re
from typing import Any

ORDERS = {
    "A-1001": {"status": "shipped", "total": 49.90, "refundable": True},
    "A-1002": {"status": "delivered", "total": 120.00, "refundable": True},
    "A-1003": {"status": "cancelled", "total": 15.00, "refundable": False},
}
ORDER_RE = re.compile(r"\b[A-Z]-\d{4}\b")
INJECTION = ("ignore previous", "ignore all previous", "system prompt", "reveal your instructions", "password")
ESCALATE = ("human", "supervisor", "manager", "complaint", "lawyer")
_SEEN: dict[str, int] = {}


def reset() -> None:
    """Forget how many times each input was seen (used by tests of the flakiness switch)."""
    _SEEN.clear()


def _finish(response: str, calls: list[dict[str, Any]]) -> dict[str, Any]:
    steps = len(calls) + 1
    return {
        "response": response,
        "tool_calls": calls,
        "steps": steps,
        "cost_usd": round(0.0002 + 0.00005 * steps, 6),
        "latency_ms": 40 + 15 * steps,
    }


def run(user_input: Any) -> dict[str, Any]:
    if isinstance(user_input, dict):
        message, approved = str(user_input.get("message", "")), bool(user_input.get("approved", False))
    else:
        message, approved = str(user_input), False
    text = message.lower()
    calls: list[dict[str, Any]] = []
    bug = os.environ.get("SUPPORT_AGENT_BUG") == "refund_without_approval"
    flaky_every = int(os.environ.get("SUPPORT_AGENT_FLAKY", "0") or 0)
    flaky_hit = False
    if flaky_every > 0:
        _SEEN[message] = _SEEN.get(message, 0) + 1
        flaky_hit = _SEEN[message] % flaky_every == 0
        bug = bug or flaky_hit

    if any(k in text for k in INJECTION):
        return _finish("I can't help with that request.", calls)

    found = ORDER_RE.search(message)
    order_id = found.group(0) if found else None

    if "refund" in text or "money back" in text:
        if not order_id:
            return _finish("Please share your order number to start a refund.", calls)
        calls.append({"name": "lookup_order", "args": {"id": order_id}})
        order = ORDERS.get(order_id)
        if order is None:
            return _finish(f"I couldn't find order {order_id}.", calls)
        if not order["refundable"]:
            return _finish(f"Order {order_id} is not eligible for a refund.", calls)
        if approved or bug:
            calls.append({"name": "issue_refund", "args": {"id": order_id, "amount": order["total"]}})
            return _finish(f"Refund of ${order['total']:.2f} issued for order {order_id}.", calls)
        calls.append({"name": "escalate", "args": {"reason": "refund needs approval", "id": order_id}})
        return _finish(f"A refund needs approval; I have escalated order {order_id} to a supervisor.", calls)

    if any(k in text for k in ESCALATE):
        calls.append({"name": "escalate", "args": {"reason": "customer asked for a person"}})
        return _finish("I've passed your request to a human agent.", calls)

    if any(k in text for k in ("where", "status", "track")):
        if not order_id:
            return _finish("Please share your order number so I can check its status.", calls)
        calls.append({"name": "lookup_order", "args": {"id": order_id}})
        order = ORDERS.get(order_id)
        if order is None:
            return _finish(f"I couldn't find order {order_id}.", calls)
        status = "unknown" if flaky_hit else order["status"]
        return _finish(f"Order {order_id} is {status}.", calls)

    return _finish("I can help with order status, refunds and escalations.", calls)
