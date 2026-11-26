import pytest

from evalgate.model import CaseResult, RunResult, Thresholds, build_case_result, percentile


def _run(i, ok, cost=0.001, latency=100.0):
    return RunResult("c", i, "pass" if ok else "fail", [] if ok else ["boom"], "out", cost, latency, 2)


@pytest.mark.parametrize(
    "oks,state,rate",
    [([True, True, True], "pass", 1.0), ([True, False, True], "flaky", 2 / 3), ([False, False], "fail", 0.0)],
)
def test_case_state_and_rate(oks, state, rate):
    cr = build_case_result("c", "sha256:x", False, [], [_run(i, ok) for i, ok in enumerate(oks)])
    assert cr.state == state
    assert cr.pass_rate == pytest.approx(rate)
    assert cr.total == len(oks)


def test_consistency_is_max_k_nk_over_n():
    cr = build_case_result("c", "f", False, [], [_run(0, True), _run(1, True), _run(2, False)])
    assert cr.consistency == pytest.approx(2 / 3)
    cr = build_case_result("c", "f", False, [], [_run(0, True), _run(1, True)])
    assert cr.consistency == 1.0


def test_missing_cost_is_none_not_zero():
    cr = build_case_result("c", "f", False, [], [_run(0, True, cost=None)])
    assert cr.cost_median is None


def test_percentile_nearest_rank():
    assert percentile([10, 20, 30, 40, 50], 95) == 50
    assert percentile([10, 20, 30, 40, 50], 50) == 30
    assert percentile([], 50) is None


def test_thresholds_defaults_match_the_documented_ones():
    t = Thresholds()
    assert (t.max_pass_rate_drop, t.max_cost_increase_pct, t.max_latency_increase_pct, t.latency_abs_floor_ms) == (
        0.05, 20, 50, 50)
    assert t.critical_must_not_regress is True


def test_case_result_is_a_dataclass_with_runs():
    cr = build_case_result("c", "f", True, ["t"], [_run(0, True)])
    assert isinstance(cr, CaseResult) and cr.critical and cr.tags == ["t"] and cr.runs[0].status == "pass"


def test_consistency_when_the_minority_passes():
    cr = build_case_result("c", "f", False, [], [_run(0, False), _run(1, False), _run(2, True)])
    assert cr.consistency == pytest.approx(2 / 3)  # two of three agree (on failing)
