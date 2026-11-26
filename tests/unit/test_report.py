import re

from evalgate.baseline import to_baseline
from evalgate.model import NOT_MEASURED, RunResult, SuiteResult, build_case_result
from evalgate.report import render_html, render_markdown
from tests.unit._builders import case, suite

EVIL = "<script>alert(1)</script> & <img src=x onerror=alert(2)>"


def sample():
    before = suite(case("keeps", tags=["a"]), case("breaks", critical=True, tags=["a", "b"]), case("fixed", "fail", tags=["b"]),
                   case("gone"))
    after = suite(case("keeps", tags=["a"]), case("breaks", "fail", critical=True, tags=["a", "b"]),
                  case("fixed", tags=["b"]), case("fresh"))
    return before, after


def test_markdown_has_summary_tags_cases_and_baseline_comparison():
    before, after = sample()
    md = render_markdown(after, to_baseline(before))
    assert "# EvalGate report" in md and "4 cases" in md
    assert "## Gate: FAIL" in md and "critical_regression" in md
    assert "Removed cases: gone" in md and "New cases: fresh" in md and "Improved: fixed: fail -> pass" in md
    assert "## By tag" in md and "| a |" in md and "| b |" in md
    assert "pass → fail" in md  # the worsened case shows its change
    rows = [ln for ln in md.splitlines() if ln.startswith("| ") and "state" not in ln and "---" not in ln]
    first_case_row = next(r for r in rows if r.startswith("| breaks"))
    assert md.index(first_case_row) < md.index("| keeps")  # worsened cases come first


def test_markdown_without_baseline_has_no_gate_section():
    _, after = sample()
    assert "## Gate" not in render_markdown(after)


def test_html_is_self_contained_and_offline():
    before, after = sample()
    html = render_html(after, to_baseline(before))
    assert html.startswith("<!doctype html>")
    assert not re.search(r"https?://", html)  # no external resources, no links out
    assert "<script" not in html.lower() and "<link" not in html.lower() and "@import" not in html
    assert "<style>" in html and "Gate: FAIL" in html and "breaks" in html


def test_html_escapes_everything_that_comes_from_the_agent():
    evil_case = build_case_result(
        EVIL, "sha256:x", False, [EVIL], [RunResult(EVIL, 1, "fail", [EVIL], EVIL, None, None, None)])
    html = render_html(suite(evil_case), to_baseline(suite(case("other"))))
    assert "<script>" not in html and "<img" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; &lt;img src=x onerror=alert(2)&gt;" in html


def test_markdown_escapes_table_breaking_characters():
    c = build_case_result("a|b", "f", False, [], [RunResult("a|b", 1, "fail", ["x|y\nz"], None, None, None, None)])
    md = render_markdown(suite(c))
    assert "a\\|b" in md and "x\\|y z" in md


def test_not_measured_report_shows_no_numbers():
    nm = SuiteResult(status=NOT_MEASURED, reason="the agent never answered", cases=[])
    md, html = render_markdown(nm), render_html(nm)
    assert "NOT MEASURED" in md and "NOT MEASURED" in html and "the agent never answered" in md
    assert "pass rate" not in md and "pass rate" not in html


def test_judge_verdicts_are_listed_apart_and_labelled():
    s = suite(case("a"))
    s.judge = [{"case_id": "a", "repetition": 1, "source": "judge", "judge": "ollama:m", "passed": True, "rationale": "ok"}]
    md, html = render_markdown(s), render_html(s)
    assert "not part of the deterministic verdict" in md and "not part of the deterministic verdict" in html
    assert "ollama:m" in md
