from evalgate.model import OUTPUT_LIMIT, AgentOutput, Case
from evalgate.runner import run_suite


class Fixed:
    def __init__(self, **kw):
        self.kw = kw

    def call(self, _input):
        return AgentOutput(response=self.kw.pop("response", "ok"), **self.kw)


def case():
    return Case(id="c", input="x", expect={"contains": ["o"]})


def run(adapter, **kw):
    return run_suite([case()], adapter, **kw).cases[0].runs[0]


def test_agent_reported_latency_is_preferred():
    assert run(Fixed(latency_ms=123.0)).latency_ms == 123.0


def test_wall_clock_latency_is_used_when_the_agent_reports_none():
    r = run(Fixed())
    assert r.latency_ms is not None and r.latency_ms >= 0


def test_long_outputs_are_truncated_in_results_and_can_be_dropped():
    long = "o" * (OUTPUT_LIMIT + 300)
    r = run(Fixed(response=long))
    assert len(r.output) == OUTPUT_LIMIT + 1 and r.output.endswith("…")
    assert run(Fixed(response=long), store_output=False).output is None
    assert run(Fixed(response="short")).output == "short"


def test_missing_cost_stays_none():
    assert run(Fixed()).cost_usd is None
