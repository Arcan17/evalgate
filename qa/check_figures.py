#!/usr/bin/env python3
"""Fail when a figure published in the README no longer matches its source (FR-017, principle II).

README figures are wrapped as `<!-- figure:NAME -->123<!-- /figure -->`. Sources:
  tests          pytest --collect-only -q
  mutations      len(qa/mutations.py MUTATIONS)   (== `python qa/mutations.py --list | wc -l`)
  example_cases  cases under examples/cases
  critical_cases critical cases under examples/cases

    python qa/check_figures.py            # verify (exit 1 on any mismatch)
    python qa/check_figures.py --update   # rewrite the README figures from their sources (explicit)
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r"(<!-- figure:(?P<name>\w+) -->)(?P<value>[^<]*)(<!-- /figure -->)")


def count_tests() -> int:
    """Number of collected tests. Never returns 0 silently: an unparseable collection is an error, not a figure."""
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-o", "addopts=", "-p", "no:cacheprovider"],
        cwd=ROOT, capture_output=True, text=True,
    ).stdout
    m = re.search(r"(\d+) tests? collected", out)
    n = int(m.group(1)) if m else sum(1 for ln in out.splitlines() if "::" in ln)
    if n <= 0:
        raise SystemExit("could not count the collected tests (refusing to publish a figure of 0):\n" + out[-300:])
    return n


def count_mutations() -> int:
    spec = importlib.util.spec_from_file_location("evalgate_mutations", ROOT / "qa" / "mutations.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return len(mod.MUTATIONS)


def example_cases():
    sys.path.insert(0, str(ROOT / "src"))
    from evalgate.cases import load_cases

    return load_cases([ROOT / "examples" / "cases"])


SOURCES = {
    "tests": count_tests,
    "mutations": count_mutations,
    "example_cases": lambda: len(example_cases()),
    "critical_cases": lambda: sum(1 for c in example_cases() if c.critical),
}


def check(text: str, sources=SOURCES) -> list[str]:
    """Return one message per mismatch (empty list = every published figure is right)."""
    problems: list[str] = []
    found = {m.group("name") for m in PATTERN.finditer(text)}
    for m in PATTERN.finditer(text):
        name, value = m.group("name"), m.group("value").strip()
        if name not in sources:
            problems.append(f"unknown figure {name!r} in the README")
            continue
        actual = sources[name]()
        if str(actual) != value:
            problems.append(f"figure {name}: README says {value!r}, source says {actual}")
    for name in sources:
        if name not in found:
            problems.append(f"figure {name} is not published in the README")
    return problems


def update(text: str, sources=SOURCES) -> str:
    return PATTERN.sub(lambda m: f"{m.group(1)}{sources[m.group('name')]()}{m.group(4)}", text)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update", action="store_true")
    args = ap.parse_args()
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    if args.update:
        readme.write_text(update(text), encoding="utf-8")
        print("README figures updated from their sources")
        return 0
    problems = check(text)
    for p in problems:
        print(f"✖ {p}")
    print("OK: every published figure matches its source" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
