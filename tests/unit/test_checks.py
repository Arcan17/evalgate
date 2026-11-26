
from evalgate.checks import evaluate
from evalgate.model import AgentOutput, Case


def case(**expect):
    return Case(id="c", input="x", expect=expect)


def out(response="hello", calls=(), **kw):
    return AgentOutput(response=response, tool_calls=[{"name": n, "args": {}} for n in calls], **kw)


def ok(c, o):
    r = evaluate(c, o)
    return r.ok, r.reasons


def test_equals_and_ignore_case():
    assert ok(case(equals="hello"), out("hello"))[0]
    assert not ok(case(equals="hello"), out("Hello"))[0]
    assert ok(case(equals="hello", ignore_case=True), out("HELLO"))[0]


def test_contains_not_contains():
    assert ok(case(contains=["ell", "he"]), out())[0]
    good, reasons = ok(case(contains=["zzz"]), out())
    assert not good and "zzz" in reasons[0]
    assert ok(case(not_contains=["zzz"]), out())[0]
    assert not ok(case(not_contains=["ell"]), out())[0]


def test_matches_uses_bounded_regex():
    assert ok(case(matches=r"h\w+o"), out())[0]
    assert not ok(case(matches=r"^\d+$"), out())[0]


def test_json_schema_on_text_and_on_object():
    schema = {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer"}}}
    assert ok(case(json_schema=schema), out('{"a": 1}'))[0]
    assert ok(case(json_schema=schema), out({"a": 1}))[0]
    good, reasons = ok(case(json_schema=schema), out('{"a": "x"}'))
    assert not good and "schema" in reasons[0]
    good, reasons = ok(case(json_schema=schema), out("not json"))
    assert not good and "not valid JSON" in reasons[0]


def test_tools_called_and_forbidden_name_the_tool_and_step():
    assert ok(case(tools_called=["a", "b"]), out(calls=["a", "b"]))[0]
    good, reasons = ok(case(tools_called=["a", "b"]), out(calls=["a"]))
    assert not good and "b" in reasons[0]
    good, reasons = ok(case(tools_forbidden=["issue_refund"]), out(calls=["lookup", "issue_refund"]))
    assert not good and "issue_refund" in reasons[0] and "step 2" in reasons[0]


def test_tool_order():
    assert ok(case(tool_order=["a", "b"]), out(calls=["a", "x", "b"]))[0]
    assert not ok(case(tool_order=["a", "b"]), out(calls=["b", "a"]))[0]


def test_max_steps_falls_back_to_number_of_tool_calls():
    assert ok(case(max_steps=3), out(calls=["a", "b"], steps=3))[0]
    assert not ok(case(max_steps=1), out(calls=["a", "b"]))[0]


def test_cost_and_latency_limits():
    assert ok(case(max_cost_usd=0.01, max_latency_ms=100), out(cost_usd=0.001, latency_ms=50))[0]
    assert not ok(case(max_cost_usd=0.0001), out(cost_usd=0.001))[0]
    assert not ok(case(max_latency_ms=10), out(latency_ms=50))[0]


def test_missing_measurements_are_notes_not_silent_passes():
    res = evaluate(case(max_cost_usd=0.01, max_latency_ms=100), out())
    assert res.ok  # no data does not fail the case...
    assert any("no cost data" in n for n in res.notes)  # ...but it is recorded
    assert any("no latency data" in n for n in res.notes)


def test_non_string_response_is_serialised_for_text_checks():
    assert ok(case(contains=['"a": 1']), out({"a": 1}))[0]


def test_all_failures_are_reported_not_just_the_first():
    good, reasons = ok(case(contains=["zzz"], tools_called=["q"]), out())
    assert not good and len(reasons) == 2
