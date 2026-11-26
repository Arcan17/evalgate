"""`evalgate` command line. Exit codes: 0 pass · 1 fail/regression · 2 usage or validation error · 3 not measured."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .adapters import build_adapter
from .baseline import load_baseline, write_baseline
from .cases import load_cases
from .config import Config, load_config
from .errors import AdapterError, EvalGateError
from .gate import compare
from .judge import apply_judge, parse_judge_spec
from .model import NOT_MEASURED, PASS, Case, SuiteResult
from .report import render_html, render_markdown
from .results import read_results, write_results
from .runner import not_started, run_suite

EXIT_PASS, EXIT_FAIL, EXIT_USAGE, EXIT_NOT_MEASURED = 0, 1, 2, 3


def _result_line(word: str) -> None:
    print(f"RESULT: {word}")


def _run_from_config(cfg: Config, repetitions: int | None, no_output: bool) -> tuple[list[Case], SuiteResult]:
    cases = load_cases(cfg.case_paths)
    try:
        adapter = build_adapter(cfg.agent.as_adapter_dict(), base_dir=cfg.agent.base_dir)
    except AdapterError as exc:
        return cases, not_started(str(exc))
    suite = run_suite(
        cases, adapter, default_repetitions=cfg.repetitions, repetitions_override=repetitions,
        store_output=cfg.store_output and not no_output,
    )
    return cases, suite


def _print_suite(s: SuiteResult) -> None:
    for c in s.cases:
        mark = {"pass": "PASS ", "fail": "FAIL ", "flaky": "FLAKY"}[c.state]
        crit = " [critical]" if c.critical else ""
        print(f"{mark} {c.case_id}{crit}  {c.passed}/{c.total}")
        if c.state != PASS:
            for reason in c.reasons:
                print(f"        - {reason}")
    sm = s.summary
    print(
        f"\n{sm['cases']} cases · pass rate {sm['pass_rate']:.1%} · "
        f"critical failing {sm['critical_failed']} · consistency {sm['consistency']:.0%}"
    )


def _print_judge(s: SuiteResult) -> None:
    if not s.judge:
        return
    print("\nJudge verdicts (model-based, source=judge; NOT part of the deterministic verdict):")
    for j in s.judge:
        word = {True: "PASS", False: "FAIL", None: "n/a "}[j["passed"]]
        print(f"  [{word}] {j['case_id']} (rep {j['repetition']}) by {j['judge']}: {j['rationale']}")


def _not_measured(s: SuiteResult) -> None:
    print(f"NOT MEASURED: {s.reason}")
    print("No numbers were produced and nothing that looks like a measurement was written.")


def cmd_validate(args: argparse.Namespace) -> int:
    cases = load_cases([Path(p) for p in args.paths])
    print(f"OK: {len(cases)} cases are valid")
    return EXIT_PASS


def cmd_run(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    cases, suite = _run_from_config(cfg, args.repetitions, args.no_output)
    out = Path(args.out) if args.out else cfg.results_path
    if suite.status == NOT_MEASURED:
        diag = out.with_name(out.stem + ".not-measured.json")  # never touches a previous real results file
        write_results(diag, suite)
        _not_measured(suite)
        print(f"diagnostic written to {diag}")
        _result_line("not_measured")
        return EXIT_PASS if args.allow_not_measured else EXIT_NOT_MEASURED
    if args.judge:
        apply_judge(cases, suite, parse_judge_spec(args.judge))
    write_results(out, suite)
    _print_suite(suite)
    _print_judge(suite)
    print(f"results written to {out}")
    failed = suite.summary["critical_failed"] or any(c.state != PASS for c in suite.cases)
    _result_line("fail" if failed else "pass")
    return EXIT_FAIL if failed else EXIT_PASS


def cmd_gate(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    baseline = load_baseline(args.baseline)  # fail early, before running the agent
    suite = read_results(Path(args.results)) if args.results else _run_from_config(cfg, None, False)[1]
    if suite.status == NOT_MEASURED:
        print("GATE: NOT MEASURED — nothing was compared")
        _not_measured(suite)
        _result_line("not_measured")
        return EXIT_NOT_MEASURED
    verdict = compare(suite, baseline, cfg.thresholds)
    by_id = {c.case_id: c for c in suite.cases}
    if args.judge_gates:
        for j in suite.judge or []:
            if j["passed"] is False:
                from .model import Violation
                verdict.violations.append(Violation("judge_failed", j["case_id"], None, "fail", None,
                                                    f"judge {j['judge']} failed {j['case_id']}: {j['rationale']}"))
        verdict.status = "fail" if verdict.violations else "pass"
    print(f"GATE: {verdict.status.upper()} — {len(verdict.violations)} violation(s)")
    for v in verdict.violations:
        print(f"  - [{v.kind}] {v.message}")
        case = by_id.get(v.case_id) if v.case_id else None
        for reason in (case.reasons if case and v.kind != "judge_failed" else []):
            print(f"        {reason}")
    for label, items in (("new cases", verdict.new_cases), ("removed cases", verdict.removed_cases),
                         ("definition changed", verdict.changed_cases), ("improvements", verdict.improvements)):
        if items:
            print(f"  {label}: {', '.join(items)}")
    if verdict.status == "pass" and (verdict.improvements or verdict.new_cases or verdict.changed_cases):
        print("  consider updating the baseline: `evalgate baseline update` (explicit; never automatic)")
    _result_line(verdict.status)
    return EXIT_PASS if verdict.status == "pass" else EXIT_FAIL


def cmd_baseline_update(args: argparse.Namespace) -> int:
    suite = read_results(Path(args.results))
    write_baseline(args.baseline, suite)  # raises (exit 2) for results that were not measured
    print(f"baseline written to {args.baseline} ({len(suite.cases)} cases)")
    return EXIT_PASS


def cmd_report(args: argparse.Namespace) -> int:
    suite = read_results(Path(args.results))
    baseline = load_baseline(args.baseline) if args.baseline else None
    if not args.md and not args.html:
        print(render_markdown(suite, baseline), end="")
        return EXIT_PASS
    if args.md:
        Path(args.md).write_text(render_markdown(suite, baseline), encoding="utf-8")
        print(f"markdown report written to {args.md}")
    if args.html:
        Path(args.html).write_text(render_html(suite, baseline), encoding="utf-8")
        print(f"html report written to {args.html}")
    return EXIT_PASS


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="evalgate", description="Evaluate AI agents and fail CI when they get worse.")
    p.add_argument("--version", action="version", version=f"evalgate {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="load and validate case files without running anything")
    v.add_argument("paths", nargs="+")
    v.set_defaults(func=cmd_validate)

    r = sub.add_parser("run", help="run the cases against the agent and write the results")
    r.add_argument("--config", default="evalgate.yaml")
    r.add_argument("--out")
    r.add_argument("--repetitions", type=int)
    r.add_argument("--no-output", action="store_true", help="do not store the agent output in the results")
    r.add_argument("--allow-not-measured", action="store_true",
                   help="exit 0 when not measured (the text still says NOT MEASURED)")
    r.add_argument("--judge", help="optional model judge, e.g. ollama:qwen3:4b (never on by default)")
    r.set_defaults(func=cmd_run)

    g = sub.add_parser("gate", help="compare a run with the baseline; fail on regression")
    g.add_argument("--config", default="evalgate.yaml")
    g.add_argument("--baseline", default="evalgate-baseline.json")
    g.add_argument("--results", help="use existing results instead of running the agent")
    g.add_argument("--judge-gates", action="store_true", help="let judge verdicts fail the gate (off by default)")
    g.set_defaults(func=cmd_gate)

    b = sub.add_parser("baseline", help="manage the baseline")
    bsub = b.add_subparsers(dest="baseline_command", required=True)
    u = bsub.add_parser("update", help="write the baseline from a results file (explicit)")
    u.add_argument("--results", required=True)
    u.add_argument("--baseline", default="evalgate-baseline.json")
    u.set_defaults(func=cmd_baseline_update)

    rp = sub.add_parser("report", help="render a Markdown and/or self-contained HTML report")
    rp.add_argument("--results", required=True)
    rp.add_argument("--baseline")
    rp.add_argument("--md")
    rp.add_argument("--html")
    rp.set_defaults(func=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except EvalGateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        _result_line("usage_error")
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
