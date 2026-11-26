import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("check_figures", Path(__file__).resolve().parents[2] / "qa" / "check_figures.py")
cf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cf)

FAKE = {"tests": lambda: 10, "mutations": lambda: 3, "example_cases": lambda: 5, "critical_cases": lambda: 2}


def readme(tests="10", mutations="3", cases="5", crit="2"):
    return (f"<!-- figure:tests -->{tests}<!-- /figure --> tests, <!-- figure:mutations -->{mutations}<!-- /figure -->"
            f" mutations, <!-- figure:example_cases -->{cases}<!-- /figure --> cases, "
            f"<!-- figure:critical_cases -->{crit}<!-- /figure --> critical")


def test_matching_figures_pass():
    assert cf.check(readme(), FAKE) == []


def test_a_stale_figure_is_reported_with_both_values():
    problems = cf.check(readme(tests="9"), FAKE)
    assert problems == ["figure tests: README says '9', source says 10"]


def test_unpublished_and_unknown_figures_are_reported():
    assert any("not published" in p for p in cf.check("<!-- figure:tests -->10<!-- /figure -->", FAKE))
    assert any("unknown figure" in p for p in cf.check(readme() + "<!-- figure:bogus -->1<!-- /figure -->", FAKE))


def test_update_rewrites_only_the_figures():
    fixed = cf.update(readme(tests="1", mutations="1"), FAKE)
    assert fixed == readme() and cf.check(fixed, FAKE) == []


def test_real_sources_agree_with_each_other():
    assert cf.SOURCES["mutations"]() >= 25
    assert cf.SOURCES["critical_cases"]() <= cf.SOURCES["example_cases"]()


def test_the_test_count_is_a_real_positive_number():
    n = cf.SOURCES["tests"]()
    assert n > 100  # a parse failure must never turn into a figure of 0
