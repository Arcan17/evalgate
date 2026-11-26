from __future__ import annotations

from typing import Any

from ..model import SuiteResult, Thresholds
from .common import build_view


def _cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(suite: SuiteResult, baseline: dict[str, Any] | None = None, th: Thresholds | None = None) -> str:
    v = build_view(suite, baseline, th)
    out = ["# EvalGate report", ""]
    if v["not_measured"]:
        out += ["> **NOT MEASURED** — no usable data, so no numbers are shown.", f"> Reason: {_cell(v['reason'])}", ""]
        return "\n".join(out) + "\n"
    sm = v["summary"]
    out += [
        f"**{sm['cases']} cases** · pass rate **{sm['pass_rate']:.1%}** · critical failing **{sm['critical_failed']}** · "
        f"consistency {sm['consistency']:.0%}", "",
    ]
    verdict = v["verdict"]
    if verdict is not None:
        out += [f"## Gate: {verdict.status.upper()}", ""]
        for x in verdict.violations:
            out.append(f"- ❌ **{x.kind}** — {_cell(x.message)}")
        for label, items in (("New cases", verdict.new_cases), ("Removed cases", verdict.removed_cases),
                             ("Definition changed", verdict.changed_cases), ("Improved", verdict.improvements)):
            if items:
                out.append(f"- {label}: {', '.join(items)}")
        out.append("")
    if sm["by_tag"]:
        out += ["## By tag", "", "| tag | cases | pass rate |", "|---|---|---|"]
        out += [f"| {_cell(t)} | {d['cases']} | {d['pass_rate']:.0%} |" for t, d in sorted(sm["by_tag"].items())]
        out.append("")
    out += ["## Cases", "", "| case | state | critical | runs | vs baseline | reasons |", "|---|---|---|---|---|---|"]
    for r in v["rows"]:
        change = r["change"] if r["change"] in ("", "same") else (
            f"{r['before']} → {r['state']}" if r["change"] in ("worse", "better") else r["change"])
        out.append(f"| {_cell(r['id'])} | {r['state']} | {'yes' if r['critical'] else ''} | {r['passed']}/{r['total']} | "
                   f"{_cell(change)} | {_cell('; '.join(r['reasons']))} |")
    if v["judge"]:
        out += ["", "## Judge verdicts (model-based; not part of the deterministic verdict)", "",
                "| case | rep | judge | passed | rationale |", "|---|---|---|---|---|"]
        out += [
            f"| {_cell(j['case_id'])} | {j['repetition']} | {_cell(j['judge'])} | {j['passed']} | {_cell(j['rationale'])} |"
            for j in v["judge"]
        ]
    return "\n".join(out) + "\n"
