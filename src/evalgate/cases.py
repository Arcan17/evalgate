"""Load and validate declarative cases (see contracts/case-format.md).

Everything is validated *before* anything runs, and every error says `file:line`.
The catalogue of expectations is closed: an unknown key is an error, never a case that silently checks nothing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from ._yaml import LDict, LList, load_marked
from .errors import CaseError
from .model import Case
from .regex_safety import compile_safe

CASE_KEYS = {"id", "input", "tags", "critical", "repetitions", "expect", "judge"}
TEXT_LISTS = ("contains", "not_contains")
TOOL_LISTS = ("tools_called", "tools_forbidden", "tool_order")
NUMBERS = ("max_steps", "max_cost_usd", "max_latency_ms")
EXPECT_KEYS = {"equals", "matches", "json_schema", "ignore_case", *TEXT_LISTS, *TOOL_LISTS, *NUMBERS}


def _str_list(value: Any, what: str, file: str, line: int) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and value and all(isinstance(x, str) for x in value):
        return list(value)
    raise CaseError(f"{what} must be a non-empty list of strings", file, line)


def _validate_expect(expect: Any, file: str, case_line: int) -> dict[str, Any]:
    if not isinstance(expect, LDict) or not expect:
        raise CaseError("a case needs at least one expectation", file, getattr(expect, "line", case_line) or case_line)
    out: dict[str, Any] = {}
    for key, value in expect.items():
        line = expect.key_lines[key]
        if key not in EXPECT_KEYS:
            raise CaseError(f"unknown expectation {key!r}", file, line)
        if key == "equals":
            if not isinstance(value, str):
                raise CaseError("equals must be a string", file, line)
            out[key] = value
        elif key in TEXT_LISTS or key in TOOL_LISTS:
            out[key] = _str_list(value, key, file, line)
        elif key == "matches":
            patterns = _str_list(value, key, file, line)
            for p in patterns:
                compile_safe(p, file, line)
            out[key] = patterns
        elif key == "json_schema":
            if not isinstance(value, dict):
                raise CaseError("json_schema must be a mapping", file, line)
            try:
                Draft202012Validator.check_schema(json.loads(json.dumps(value)))
            except SchemaError as exc:
                raise CaseError(f"invalid JSON schema: {exc.message}", file, line) from exc
            out[key] = json.loads(json.dumps(value))
        elif key == "ignore_case":
            if not isinstance(value, bool):
                raise CaseError("ignore_case must be true or false", file, line)
            out[key] = value
        else:  # numeric limits
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise CaseError(f"{key} must be a number >= 0", file, line)
            out[key] = value
    if set(out) <= {"ignore_case"}:
        raise CaseError("a case needs at least one expectation", file, expect.line)
    both = set(out.get("tools_called", [])) & set(out.get("tools_forbidden", []))
    if both:
        raise CaseError(
            f"tool(s) {sorted(both)} are both required and forbidden", file, expect.key_lines["tools_forbidden"]
        )
    return out


def _case(node: Any, file: str) -> Case:
    if not isinstance(node, LDict):
        raise CaseError("each case must be a mapping", file, getattr(node, "line", 1))
    for key in node:
        if key not in CASE_KEYS:
            raise CaseError(f"unknown key {key!r}", file, node.key_lines[key])
    cid = node.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise CaseError("case id is required", file, node.line)
    if "input" not in node:
        raise CaseError(f"case {cid!r} needs an input", file, node.line)
    tags = node.get("tags", [])
    if not (isinstance(tags, list) and all(isinstance(t, str) for t in tags)):
        raise CaseError("tags must be a list of strings", file, node.key_lines.get("tags", node.line))
    critical = node.get("critical", False)
    if not isinstance(critical, bool):
        raise CaseError("critical must be true or false", file, node.key_lines["critical"])
    reps = node.get("repetitions")
    if reps is not None and (not isinstance(reps, int) or isinstance(reps, bool) or reps < 1):
        raise CaseError("repetitions must be >= 1", file, node.key_lines["repetitions"])
    judge = node.get("judge")
    if judge is not None and not (isinstance(judge, str) and judge.strip()):
        raise CaseError("judge must be a non-empty string (the criterion)", file, node.key_lines["judge"])
    expect = _validate_expect(node.get("expect"), file, node.key_lines.get("expect", node.line))
    return Case(
        id=cid, input=json.loads(json.dumps(node["input"])), expect=expect, tags=list(tags),
        critical=critical, repetitions=reps, judge=judge, file=file, line=node.line,
    )


def _files(paths: list[Path]) -> list[Path]:
    found: list[Path] = []
    for p in map(Path, paths):
        if not p.exists():
            raise CaseError("path does not exist", str(p))
        if p.is_dir():
            found += sorted([*p.glob("*.yaml"), *p.glob("*.yml")], key=lambda f: f.name)
        else:
            found.append(p)
    return found


def load_cases(paths: list[Path | str]) -> list[Case]:
    cases: list[Case] = []
    seen: dict[str, str] = {}
    for f in _files([Path(p) for p in paths]):
        file = str(f)
        data = load_marked(f)
        if not isinstance(data, LDict) or "cases" not in data:
            raise CaseError("a case file needs a top-level 'cases' list", file, 1)
        for key in data:
            if key not in {"suite", "cases"}:
                raise CaseError(f"unknown key {key!r}", file, data.key_lines[key])
        if not isinstance(data["cases"], LList):
            raise CaseError("cases must be a list", file, data.key_lines["cases"])
        for node in data["cases"]:
            case = _case(node, file)
            if case.id in seen:
                raise CaseError(f"duplicate case id {case.id!r} (also in {seen[case.id]})", file, case.line)
            seen[case.id] = f"{file}:{case.line}"
            cases.append(case)
    if not cases:
        raise CaseError("no cases found", str(paths[0]) if paths else None)
    return cases


def case_fingerprint(case: Case) -> str:
    """Hash of the case *definition* (not its file/line): changes when what is checked changes."""
    canonical = json.dumps(
        {"id": case.id, "input": case.input, "expect": case.expect, "critical": case.critical,
         "tags": sorted(case.tags), "repetitions": case.repetitions},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()
