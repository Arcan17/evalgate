#!/usr/bin/env python3
"""Mutation harness: break ONE property of EvalGate in a throw-away copy and require the test suite to notice.

    python qa/mutations.py            # run all mutations (a control run without mutation must pass first)
    python qa/mutations.py --list     # one line per mutation (the README figure is `--list | wc -l`)
    python qa/mutations.py --only M07

A mutation is *detected* when the suite fails with it applied. A surviving mutation is a hole in the tests:
the script exits 1 and prints it. The repository itself is never modified.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = "src/evalgate/"

# (id, what is broken, file, exact old text (must occur once), new text)
MUTATIONS: list[tuple[str, str, str, str, str]] = [
    ("M01", "unknown case keys are accepted", S + "cases.py", "if key not in CASE_KEYS:", "if False:"),
    ("M02", "unknown expectations are accepted", S + "cases.py", "if key not in EXPECT_KEYS:", "if False:"),
    ("M03", "a tool both required and forbidden is accepted", S + "cases.py", "    if both:\n", "    if False:\n"),
    ("M04", "duplicate case ids are accepted", S + "cases.py", "if case.id in seen:", "if False:"),
    ("M05", "repetitions: 0 is accepted", S + "cases.py", "or reps < 1):", "or reps < 0):"),
    ("M06", "the fingerprint ignores the expectations", S + "cases.py", '"expect": case.expect,', '"expect": {},'),
    ("M07", "the fingerprint ignores the critical flag", S + "cases.py", '"critical": case.critical,', '"critical": False,'),
    ("M08", "a case whose only expectation is a modifier (ignore_case) is accepted", S + "cases.py",
     'if set(out) <= {"ignore_case"}:', "if False:"),
    ("M09", "nested regex quantifiers are accepted", S + "regex_safety.py", "if _NESTED.search(pattern):", "if False:"),
    ("M10", "regex pattern length is unbounded", S + "regex_safety.py", "if len(pattern) > MAX_PATTERN:", "if False:"),
    ("M11", "the evaluated text is not truncated", S + "regex_safety.py", "compiled.search(text[:MAX_TEXT])", "compiled.search(text)"),
    ("M12", "forbidden tools are not detected", S + "checks.py", "        if t in names:\n            reasons.append(f\"forbidden",
     "        if False:\n            reasons.append(f\"forbidden"),
    ("M13", "missing required tools are not reported", S + "checks.py", "    if missing:\n", "    if False:\n"),
    ("M14", "`contains` passes when the text is absent", S + "checks.py", "if norm(s) not in hay:", "if norm(s) in hay:"),
    ("M15", "`ignore_case` is ignored", S + "checks.py", 'fold = bool(e.get("ignore_case"))', "fold = False"),
    ("M16", "missing cost data is silently skipped (no note)", S + "checks.py",
     'notes.append("no cost data reported: max_cost_usd was not checked")', "pass"),
    ("M17", "the latency limit is inverted", S + "checks.py", 'elif out.latency_ms > e["max_latency_ms"]:',
     'elif out.latency_ms < e["max_latency_ms"]:'),
    ("M18", "tool order is not enforced", S + "checks.py", "pos = names.index(t, pos + 1)", "pos = names.index(t)"),
    ("M19", "wall-clock latency fallback is removed", S + "runner.py", "if out.latency_ms is None:", "if False:"),
    ("M20", "a flaky case is classified as pass", S + "model.py", "state = PASS if passed == total else FAIL if passed == 0 else FLAKY",
     "state = PASS if passed > 0 else FAIL"),
    ("M21", "percentile uses the wrong rank", S + "model.py", "rank = max(1, math.ceil(p / 100 * len(ordered)))",
     "rank = max(1, int(p / 100 * len(ordered)))"),
    ("M22", "consistency ignores the failing minority", S + "model.py", "max(passed, total - passed) / total", "passed / total"),
    ("M23", "a run with no answers is reported as measured", S + "runner.py", "if answered == 0:", "if False:"),
    ("M24", "agent output is not truncated in results", S + "runner.py",
     'return text if len(text) <= OUTPUT_LIMIT else text[:OUTPUT_LIMIT] + "…"', "return text"),
    ("M25", "a not-measured run can become a baseline", S + "baseline.py", "if suite.status != MEASURED:", "if False:"),
    ("M26", "critical regressions do not fail the gate", S + "gate.py",
     'if (c.critical or b["critical"]) and th.critical_must_not_regress and b["state"] == PASS:', "if False:"),
    ("M27", "changed case definitions are compared blindly", S + "gate.py", 'if b["fingerprint"] != c.fingerprint:', "if False:"),
    ("M28", "the pass-rate threshold is off by one (>=)", S + "gate.py", "> th.max_pass_rate_drop:", ">= th.max_pass_rate_drop:"),
    ("M29", "the latency absolute floor is ignored", S + "gate.py", "and inc > th.latency_abs_floor_ms:", "and True:"),
    ("M30", "cost increases never fail the gate", S + "gate.py", "if round(pct, 6) > th.max_cost_increase_pct:", "if False:"),
    ("M31", "HTML output is not escaped", S + "report/html.py", "return escape(str(value), quote=True)", "return str(value)"),
    ("M32", "Markdown table pipes are not escaped", S + "report/markdown.py", '.replace("|", "\\\\|")', ""),
    ("M33", "the command adapter uses a shell", S + "adapters/command.py", "shell=False,", "shell=True,"),
    ("M34", "the python adapter ignores its time limit", S + "adapters/pyfunc.py", "t.join(self._timeout)", "t.join()"),
    ("M35", "a missing cost is reported as 0 instead of 'no data'", S + "adapters/base.py",
     "    if v is None:\n        return None\n", "    if v is None:\n        return 0\n"),
    ("M36", "the http adapter accepts non-http schemes", S + "adapters/http.py",
     'if not url.startswith(("http://", "https://")):', "if False:"),
    ("M37", "not-measured exits with 0 even without --allow-not-measured", S + "cli.py",
     "return EXIT_PASS if args.allow_not_measured else EXIT_NOT_MEASURED", "return EXIT_PASS"),
    ("M38", "unknown config keys are accepted", S + "config.py", "if key not in TOP_KEYS:", "if False:"),
    ("M39", "the judge evaluates cases that did not ask for it", S + "judge.py",
     "if case is None or not case.judge:", "if case is None:"),
    ("M40", "judge verdicts gate by default", S + "cli.py", "if args.judge_gates:", "if True:"),
]


def run_pytest(workdir: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "--no-header"],
        cwd=workdir, capture_output=True, text=True, timeout=600,
    )
    return proc.returncode == 0, (proc.stdout + proc.stderr)[-400:]


def make_copy(tmp: Path) -> Path:
    dest = tmp / "repo"
    shutil.copytree(
        ROOT, dest,
        ignore=shutil.ignore_patterns(".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache", "*.egg-info", "out",
                                      ".specify", "specs", ".coverage", "htmlcov"),
    )
    return dest


def mutate(m: tuple[str, str, str, str, str], tmp: Path) -> tuple[str, str, bool, str]:
    mid, what, rel, old, new = m
    work = make_copy(tmp / mid)
    target = work / rel
    text = target.read_text()
    if text.count(old) != 1:
        return mid, what, False, f"INVALID: expected exactly one occurrence of the original text, found {text.count(old)}"
    target.write_text(text.replace(old, new))
    passed, tail = run_pytest(work)
    return mid, what, not passed, tail  # detected = the suite failed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    chosen = [m for m in MUTATIONS if not args.only or m[0] == args.only]
    if args.list:
        for mid, what, *_ in chosen:
            print(f"{mid}  {what}")
        return 0
    with tempfile.TemporaryDirectory(prefix="evalgate-mut-") as t:
        tmp = Path(t)
        print("control run (no mutation)…", flush=True)
        ok, tail = run_pytest(make_copy(tmp / "control"))
        if not ok:
            print("the suite does not pass without mutations:\n" + tail)
            return 2
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            results = list(pool.map(lambda m: mutate(m, tmp), chosen))
    survivors = []
    for mid, what, detected, tail in results:
        print(f"{mid}  {'DETECTED' if detected else 'SURVIVED'}  {what}")
        if not detected:
            survivors.append((mid, what, tail))
    print(f"\n{sum(1 for r in results if r[2])} / {len(results)} detected; survivors: "
          f"{', '.join(s[0] for s in survivors) or 'none'}")
    for mid, what, tail in survivors:
        print(f"\n--- {mid}: {what}\n{tail}")
    return 1 if survivors else 0


if __name__ == "__main__":
    raise SystemExit(main())
