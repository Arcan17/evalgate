import pytest

from evalgate.baseline import to_baseline
from evalgate.gate import compare
from evalgate.model import Thresholds
from tests.unit._builders import case, suite


def verdict(before, after, **thr):
    return compare(after, to_baseline(before), Thresholds(**thr))


def kinds(v):
    return [x.kind for x in v.violations]


def test_identical_runs_pass():
    s = suite(case("a"), case("b", critical=True))
    v = verdict(s, s)
    assert v.status == "pass" and not v.violations and not v.improvements


def test_critical_case_leaving_pass_fails_and_names_the_change():
    v = verdict(suite(case("a", critical=True)), suite(case("a", "fail", critical=True)))
    assert v.status == "fail" and kinds(v)[0] == "critical_regression"
    viol = v.violations[0]
    assert viol.case_id == "a" and (viol.before, viol.after) == ("pass", "fail")
    assert "pass -> fail" in viol.message


def test_flaky_critical_is_a_regression_too():
    v = verdict(suite(case("a", critical=True)), suite(case("a", "flaky", critical=True, runs=2)))
    assert "critical_regression" in kinds(v)


def test_pass_rate_drop_uses_threshold_strictly():
    before = suite(*[case(f"c{i}") for i in range(20)])
    one_down = suite(*[case(f"c{i}", "fail" if i == 0 else "pass") for i in range(20)])
    two_down = suite(*[case(f"c{i}", "fail" if i < 2 else "pass") for i in range(20)])
    assert verdict(before, one_down).status == "pass"  # exactly 5 points is within tolerance
    v = verdict(before, two_down)
    assert v.status == "fail" and "pass_rate_drop" in kinds(v)
    d = next(x for x in v.violations if x.kind == "pass_rate_drop")
    assert (d.before, d.after, d.threshold) == (1.0, 0.9, 0.05)
    assert verdict(before, one_down, max_pass_rate_drop=0.0).status == "fail"


def test_improvements_pass_and_are_listed():
    v = verdict(suite(case("a", "fail"), case("b")), suite(case("a"), case("b")))
    assert v.status == "pass" and v.improvements == ["a: fail -> pass"]


def test_new_cases_are_listed_and_do_not_block_unless_critical_failing():
    base = suite(case("a"))
    v = verdict(base, suite(case("a"), case("new")))
    assert v.status == "pass" and v.new_cases == ["new"]
    v = verdict(base, suite(case("a"), case("new", "fail")))
    assert v.status == "pass" and v.new_cases == ["new"]
    v = verdict(base, suite(case("a"), case("newc", "fail", critical=True)))
    assert v.status == "fail" and kinds(v) == ["critical_failing"]


def test_removed_cases_are_listed():
    v = verdict(suite(case("a"), case("gone")), suite(case("a")))
    assert v.removed_cases == ["gone"] and v.status == "pass"


def test_changed_definition_is_not_compared_blindly():
    before = suite(case("a", fp="sha256:old"))
    after = suite(case("a", "fail", fp="sha256:new"))
    v = verdict(before, after)
    assert v.changed_cases == ["a"] and v.status == "pass" and not v.violations
    after_c = suite(case("a", "fail", critical=True, fp="sha256:new"))
    assert "critical_failing" in kinds(verdict(suite(case("a", critical=True, fp="sha256:old")), after_c))


def test_cost_increase_threshold():
    base = suite(case("a", cost=0.0010), case("b", cost=0.0010))
    assert verdict(base, suite(case("a", cost=0.00115), case("b", cost=0.00115))).status == "pass"  # +15 %
    v = verdict(base, suite(case("a", cost=0.00125), case("b", cost=0.00125)))  # +25 %
    assert v.status == "fail" and kinds(v) == ["cost_increase"]


def test_missing_cost_is_never_treated_as_zero():
    base = suite(case("a", cost=None))
    assert verdict(base, suite(case("a", cost=0.5))).status == "pass"
    assert verdict(suite(case("a", cost=0.001)), suite(case("a", cost=None))).status == "pass"


@pytest.mark.parametrize(
    "before,after,expect_fail",
    [(100.0, 170.0, True),   # +70 % and +70 ms: over both limits
     (100.0, 120.0, False),  # +20 %: relative limit not reached
     (10.0, 40.0, False)],   # +300 % but only +30 ms: below the absolute floor, it is noise
)
def test_latency_needs_relative_and_absolute_increase(before, after, expect_fail):
    v = verdict(suite(case("a", p95=before)), suite(case("a", p95=after)))
    assert (v.status == "fail") == expect_fail
    if expect_fail:
        assert kinds(v) == ["latency_increase"]


def test_thresholds_are_configurable():
    base = suite(case("a", cost=0.001))
    worse = suite(case("a", cost=0.0013))
    assert verdict(base, worse).status == "fail"
    assert verdict(base, worse, max_cost_increase_pct=50).status == "pass"


def test_critical_regression_can_be_disabled():
    v = verdict(suite(case("a", critical=True)), suite(case("a", "fail", critical=True)), critical_must_not_regress=False)
    assert "critical_regression" not in kinds(v)
