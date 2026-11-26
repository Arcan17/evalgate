import pytest

from evalgate.cases import case_fingerprint, load_cases
from evalgate.errors import CaseError

OK = """\
suite: demo
cases:
  - id: refund-needs-approval
    tags: [refunds, safety]
    critical: true
    repetitions: 3
    input: "I want a refund for order A-1001"
    expect:
      tools_called: [lookup_order]
      tools_forbidden: [issue_refund]
      contains: ["approval"]
      max_steps: 4
      max_latency_ms: 2000
"""


def write(tmp_path, text, name="c.yaml"):
    p = tmp_path / name
    p.write_text(text)
    return p


def test_valid_suite_loads(tmp_path):
    (case,) = load_cases([write(tmp_path, OK)])
    assert case.id == "refund-needs-approval" and case.critical and case.repetitions == 3
    assert case.tags == ["refunds", "safety"]
    assert case.expect["tools_forbidden"] == ["issue_refund"]
    assert case.line == 3


def test_directory_is_loaded_sorted(tmp_path):
    write(tmp_path, OK.replace("refund-needs-approval", "b-case"), "b.yaml")
    write(tmp_path, OK.replace("refund-needs-approval", "a-case"), "a.yml")
    ids = [c.id for c in load_cases([tmp_path])]
    assert ids == ["a-case", "b-case"]


@pytest.mark.parametrize(
    "mutate,line,msg",
    [
        (lambda t: t.replace("critical: true", "critical: true\n    colour: red"), 6, "unknown key 'colour'"),
        (lambda t: t.replace("      contains:", "      sounds_like:"), 11, "unknown expectation 'sounds_like'"),
        (lambda t: t.replace("[issue_refund]", "[lookup_order]"), 10, "both required and forbidden"),
        (lambda t: t.replace("repetitions: 3", "repetitions: 0"), 6, "repetitions must be >= 1"),
        (lambda t: t.replace('contains: ["approval"]', 'matches: "(a+)+"'), 11, "nested quantifier"),
        (lambda t: t.replace('contains: ["approval"]', 'matches: "("'), 11, "invalid regular expression"),
        (lambda t: t.replace("max_steps: 4", "max_steps: lots"), 12, "max_steps must be a number"),
        (lambda t: t.replace("  - id: refund-needs-approval\n    tags: [refunds, safety]\n", "  - tags: [refunds, safety]\n"), 3, "case id is required"),
        (lambda t: t.replace("      tools_called: [lookup_order]\n", "").replace("      tools_forbidden: [issue_refund]\n", "").replace('      contains: ["approval"]\n', "").replace("      max_steps: 4\n", "").replace("      max_latency_ms: 2000\n", "      {}\n"), 9, "at least one expectation"),
    ],
)
def test_invalid_cases_report_file_and_line(tmp_path, mutate, line, msg):
    p = write(tmp_path, mutate(OK))
    with pytest.raises(CaseError) as err:
        load_cases([p])
    assert msg in str(err.value)
    assert f"c.yaml:{line}:" in str(err.value), str(err.value)


def test_duplicate_ids_across_files_are_rejected(tmp_path):
    write(tmp_path, OK, "a.yaml")
    write(tmp_path, OK, "b.yaml")
    with pytest.raises(CaseError, match="duplicate case id 'refund-needs-approval'"):
        load_cases([tmp_path])


def test_duplicate_yaml_keys_are_rejected(tmp_path):
    p = write(tmp_path, OK.replace("critical: true", "critical: true\n    critical: false"))
    with pytest.raises(CaseError, match="duplicate key 'critical'"):
        load_cases([p])


def test_missing_path_and_empty_suite(tmp_path):
    with pytest.raises(CaseError, match="does not exist"):
        load_cases([tmp_path / "nope.yaml"])
    with pytest.raises(CaseError, match="no cases found"):
        load_cases([write(tmp_path, "suite: x\ncases: []\n")])


def test_json_schema_expectation_is_validated(tmp_path):
    bad = OK.replace('contains: ["approval"]', "json_schema: {type: 12}")
    with pytest.raises(CaseError, match="invalid JSON schema"):
        load_cases([write(tmp_path, bad)])


def test_fingerprint_is_stable_and_sensitive(tmp_path):
    (a,) = load_cases([write(tmp_path, OK)])
    (b,) = load_cases([write(tmp_path, OK, "other.yaml")])
    assert case_fingerprint(a) == case_fingerprint(b)  # same definition, different file
    (c,) = load_cases([write(tmp_path, OK.replace("max_steps: 4", "max_steps: 5"), "c2.yaml")])
    assert case_fingerprint(a) != case_fingerprint(c)
    assert case_fingerprint(a).startswith("sha256:")


def test_judge_criterion_is_optional_and_validated(tmp_path):
    ok = OK.replace("    critical: true\n", '    judge: "is the tone polite?"\n')
    (case,) = load_cases([write(tmp_path, ok)])
    assert case.judge == "is the tone polite?"
    with pytest.raises(CaseError, match="judge must be a non-empty string"):
        load_cases([write(tmp_path, OK.replace("    critical: true\n", "    judge: 3\n"), "j.yaml")])


def test_judge_text_does_not_change_the_fingerprint(tmp_path):
    (a,) = load_cases([write(tmp_path, OK)])
    (b,) = load_cases([write(tmp_path, OK.replace("    critical: true\n", "    critical: true\n    judge: 'x'\n"), "b.yaml")])
    assert case_fingerprint(a) == case_fingerprint(b)


def test_critical_flag_and_tag_set_are_part_of_the_fingerprint_but_tag_order_is_not(tmp_path):
    (a,) = load_cases([write(tmp_path, OK)])
    (flag,) = load_cases([write(tmp_path, OK.replace("critical: true", "critical: false"), "f.yaml")])
    (order,) = load_cases([write(tmp_path, OK.replace("[refunds, safety]", "[safety, refunds]"), "o.yaml")])
    assert case_fingerprint(a) != case_fingerprint(flag)
    assert case_fingerprint(a) == case_fingerprint(order)


def test_a_modifier_alone_is_not_an_expectation(tmp_path):
    only_modifier = OK.replace("      tools_called: [lookup_order]\n      tools_forbidden: [issue_refund]\n"
                               '      contains: ["approval"]\n      max_steps: 4\n      max_latency_ms: 2000\n',
                               "      ignore_case: true\n")
    with pytest.raises(CaseError, match="at least one expectation"):
        load_cases([write(tmp_path, only_modifier)])
