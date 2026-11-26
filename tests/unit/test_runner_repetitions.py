import pytest

from evalgate.model import AgentOutput, Case
from evalgate.runner import run_suite


class Every:
    """Deterministic fake agent: every n-th call (counting from 1) gives a wrong answer."""

    def __init__(self, n):
        self.n, self.calls = n, 0

    def call(self, _input):
        self.calls += 1
        bad = self.n and self.calls % self.n == 0
        return AgentOutput(response="wrong" if bad else "right", cost_usd=0.001, latency_ms=10)


def case(cid="c", reps=None, critical=False):
    return Case(id=cid, input="x", expect={"equals": "right"}, repetitions=reps, critical=critical)


def only(suite):
    return suite.cases[0]


def test_default_is_one_repetition():
    assert only(run_suite([case()], Every(0))).total == 1


@pytest.mark.parametrize("n,expect_state,expect_passed", [(0, "pass", 4), (4, "flaky", 3), (1, "fail", 0)])
def test_states_and_rate_over_repetitions(n, expect_state, expect_passed):
    cr = only(run_suite([case(reps=4)], Every(n)))
    assert (cr.state, cr.passed, cr.total) == (expect_state, expect_passed, 4)
    assert cr.pass_rate == pytest.approx(expect_passed / 4)


def test_precedence_case_value_beats_default_and_cli_override_beats_both():
    assert only(run_suite([case(reps=2)], Every(0), default_repetitions=5)).total == 2
    assert only(run_suite([case()], Every(0), default_repetitions=5)).total == 5
    assert only(run_suite([case(reps=2)], Every(0), default_repetitions=5, repetitions_override=3)).total == 3


def test_consistency_is_per_case_and_per_suite():
    stable = Case(id="stable", input="stable", expect={"equals": "right"}, repetitions=4)
    shaky = Case(id="shaky", input="shaky", expect={"equals": "right"}, repetitions=4)
    suite = run_suite([stable, shaky], _Split())
    s, k = suite.cases
    assert s.consistency == 1.0 and k.consistency == pytest.approx(0.75)  # 3 of 4 agree
    assert suite.summary["consistency"] == pytest.approx(0.5)  # 1 of 2 cases has a unanimous verdict


class _Split:
    """`shaky` fails on its 4th call; `stable` never fails."""

    def __init__(self):
        self.seen = {}

    def call(self, user_input):
        self.seen[user_input] = self.seen.get(user_input, 0) + 1
        bad = user_input == "shaky" and self.seen[user_input] == 4
        return AgentOutput(response="wrong" if bad else "right")


def test_a_critical_case_must_pass_every_repetition():
    suite = run_suite([case("crit", reps=4, critical=True)], Every(4))
    cr = only(suite)
    assert cr.state == "flaky" and suite.summary["critical_failed"] == 1


def test_flaky_critical_is_a_gate_regression_against_a_passing_baseline():
    from evalgate.baseline import to_baseline
    from evalgate.gate import compare
    from evalgate.model import Thresholds

    good = run_suite([case("crit", reps=4, critical=True)], Every(0))
    shaky = run_suite([case("crit", reps=4, critical=True)], Every(4))
    v = compare(shaky, to_baseline(good), Thresholds())
    assert [x.kind for x in v.violations][0] == "critical_regression"
    assert (v.violations[0].before, v.violations[0].after) == ("pass", "flaky")
