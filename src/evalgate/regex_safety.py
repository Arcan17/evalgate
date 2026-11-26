"""Bounded regular expressions (FR-003).

`re` has no timeout, so instead of adding a dependency the *space of the problem* is bounded:
pattern length, evaluated-text length, and a static rejection of nested quantifiers such as `(a+)+`.
Known limit: this is a heuristic. It does not prove the absence of every exponential-backtracking
pattern (e.g. overlapping alternations like `(a|a)*`).
"""
from __future__ import annotations

import re

from .errors import CaseError

MAX_PATTERN = 200
MAX_TEXT = 20_000

_NESTED = re.compile(
    r"\((?:[^()\\]|\\.)*(?:[+*]|\{\d*,\d*\})(?:[^()\\]|\\.)*\)(?:[+*]|\{\d+,?\d*\})"
)


def compile_safe(pattern: str, file: str | None = None, line: int | None = None) -> re.Pattern[str]:
    if len(pattern) > MAX_PATTERN:
        raise CaseError(f"regular expression too long ({len(pattern)} > {MAX_PATTERN} characters)", file, line)
    if _NESTED.search(pattern):
        raise CaseError(f"regular expression rejected: nested quantifier in {pattern!r}", file, line)
    try:
        return re.compile(pattern)
    except re.error as exc:
        raise CaseError(f"invalid regular expression {pattern!r}: {exc}", file, line) from exc


def search_safe(compiled: re.Pattern[str], text: str) -> bool:
    return compiled.search(text[:MAX_TEXT]) is not None
