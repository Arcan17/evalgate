import pytest

from evalgate.errors import CaseError
from evalgate.regex_safety import MAX_PATTERN, MAX_TEXT, compile_safe, search_safe


def test_valid_pattern_compiles_and_matches():
    rx = compile_safe(r"Refund of \$\d+\.\d{2} issued")
    assert search_safe(rx, "Refund of $49.90 issued for order A-1001")
    assert not search_safe(rx, "nothing here")


@pytest.mark.parametrize("bad", ["(a+)+", "(.*)*", "(a*){2,}", r"(\d+)*x", "([a-z]+)+$"])
def test_nested_quantifiers_are_rejected(bad):
    with pytest.raises(CaseError, match="nested quantifier"):
        compile_safe(bad)


@pytest.mark.parametrize("ok", [r"(\d+)-(\d+)", "(ab)+", "(a|b)+", r"\w+@\w+"])
def test_safe_groups_are_accepted(ok):
    compile_safe(ok)


def test_invalid_regex_is_a_case_error_with_location():
    with pytest.raises(CaseError, match=r"cases.yaml:7: invalid regular expression"):
        compile_safe("(", file="cases.yaml", line=7)


def test_too_long_pattern_is_rejected():
    with pytest.raises(CaseError, match="too long"):
        compile_safe("a" * (MAX_PATTERN + 1))


def test_text_is_truncated_before_matching():
    rx = compile_safe("needle")
    assert not search_safe(rx, "x" * MAX_TEXT + "needle")
    assert search_safe(rx, "needle" + "x" * MAX_TEXT)
