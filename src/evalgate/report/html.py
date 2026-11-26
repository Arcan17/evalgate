"""Self-contained HTML report: inline CSS, no scripts, no external resources, every external string escaped."""
from __future__ import annotations

from html import escape
from typing import Any

from ..model import SuiteResult, Thresholds
from .common import build_view

CSS = (
    "body{font:15px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:980px;padding:0 1rem;color:#1a1a1a}"
    "table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}th,td{border:1px solid #ddd;padding:.35rem .6rem;"
    "text-align:left;vertical-align:top}th{background:#f4f4f4}.pass{color:#0a7d33}.fail{color:#b00020;font-weight:600}"
    ".flaky{color:#a15c00;font-weight:600}.banner{padding:.8rem 1rem;border-radius:6px;margin:1rem 0}"
    ".bad{background:#fde8ea}.warn{background:#fff3cd}.ok{background:#e6f4ea}code{background:#f4f4f4;padding:0 .25rem}"
)


def e(value: Any) -> str:
    return escape(str(value), quote=True)


def render_html(suite: SuiteResult, baseline: dict[str, Any] | None = None, th: Thresholds | None = None) -> str:
    v = build_view(suite, baseline, th)
    body = ["<h1>EvalGate report</h1>"]
    if v["not_measured"]:
        body.append(f'<div class="banner warn"><b>NOT MEASURED</b> — no usable data, so no numbers are shown.<br>'
                    f"Reason: {e(v['reason'])}</div>")
    else:
        sm = v["summary"]
        body.append(f"<p><b>{sm['cases']} cases</b> · pass rate <b>{sm['pass_rate']:.1%}</b> · critical failing "
                    f"<b>{sm['critical_failed']}</b> · consistency {sm['consistency']:.0%}</p>")
        verdict = v["verdict"]
        if verdict is not None:
            cls = "ok" if verdict.status == "pass" else "bad"
            body.append(f'<div class="banner {cls}"><b>Gate: {e(verdict.status.upper())}</b><ul>')
            body += [f"<li><code>{e(x.kind)}</code> — {e(x.message)}</li>" for x in verdict.violations]
            for label, items in (("New cases", verdict.new_cases), ("Removed cases", verdict.removed_cases),
                                 ("Definition changed", verdict.changed_cases), ("Improved", verdict.improvements)):
                if items:
                    body.append(f"<li>{e(label)}: {e(', '.join(items))}</li>")
            body.append("</ul></div>")
        if sm["by_tag"]:
            body.append("<h2>By tag</h2><table><tr><th>tag</th><th>cases</th><th>pass rate</th></tr>")
            body += [f"<tr><td>{e(t)}</td><td>{d['cases']}</td><td>{d['pass_rate']:.0%}</td></tr>"
                     for t, d in sorted(sm["by_tag"].items())]
            body.append("</table>")
        body.append("<h2>Cases</h2><table><tr><th>case</th><th>state</th><th>critical</th><th>runs</th>"
                    "<th>vs baseline</th><th>reasons</th></tr>")
        for r in v["rows"]:
            change = r["change"] if r["change"] in ("", "same") else (
                f"{r['before']} → {r['state']}" if r["change"] in ("worse", "better") else r["change"])
            body.append(f"<tr><td>{e(r['id'])}</td><td class=\"{e(r['state'])}\">{e(r['state'])}</td>"
                        f"<td>{'yes' if r['critical'] else ''}</td><td>{r['passed']}/{r['total']}</td>"
                        f"<td>{e(change)}</td><td>{e('; '.join(r['reasons']))}</td></tr>")
        body.append("</table>")
        if v["judge"]:
            body.append("<h2>Judge verdicts <small>(model-based; not part of the deterministic verdict)</small></h2>"
                        "<table><tr><th>case</th><th>rep</th><th>judge</th><th>passed</th><th>rationale</th></tr>")
            body += [f"<tr><td>{e(j['case_id'])}</td><td>{j['repetition']}</td><td>{e(j['judge'])}</td>"
                     f"<td>{e(j['passed'])}</td><td>{e(j['rationale'])}</td></tr>" for j in v["judge"]]
            body.append("</table>")
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>EvalGate report</title>"
            f"<style>{CSS}</style></head><body>{''.join(body)}</body></html>\n")
