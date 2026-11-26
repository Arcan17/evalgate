"""Optional model-based judge (principle III: the judge is the last resort).

Never on by default and never part of the deterministic verdict. A case opts in with a `judge:` criterion and the
run must be started with `--judge ollama:<model>`. Verdicts are stored apart (`source: "judge"`) and only affect the
gate with `--judge-gates`.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from .errors import AdapterError, UsageError
from .model import Case, SuiteResult


@dataclass
class JudgeVerdict:
    passed: bool
    rationale: str


class Judge(Protocol):
    name: str

    def judge(self, criterion: str, user_input: Any, response: str) -> JudgeVerdict: ...


class OllamaJudge:
    """Local Ollama model as judge (HTTP to loopback by default)."""

    def __init__(self, model: str, base_url: str | None = None, timeout_s: float = 120):
        base_url = base_url or os.environ.get("EVALGATE_OLLAMA_URL", "http://127.0.0.1:11434")
        self.name, self._url, self._timeout = f"ollama:{model}", base_url.rstrip("/"), timeout_s
        self._model = model

    def judge(self, criterion: str, user_input: Any, response: str) -> JudgeVerdict:
        prompt = (
            "You are a strict evaluator. Decide whether the RESPONSE satisfies the CRITERION for the given INPUT.\n"
            f"CRITERION: {criterion}\nINPUT: {json.dumps(user_input, ensure_ascii=False)}\nRESPONSE: {response}\n"
            "Answer with exactly one line: 'PASS: <short reason>' or 'FAIL: <short reason>'."
        )
        body = json.dumps({"model": self._model, "prompt": prompt, "stream": False, "options": {"temperature": 0}}).encode()
        req = urllib.request.Request(f"{self._url}/api/generate", data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310 - local URL chosen by the user
                text = json.loads(resp.read()).get("response", "")
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise AdapterError(f"judge {self.name} is unavailable: {exc}") from exc
        m = re.search(r"\b(PASS|FAIL)\b\s*[:\-]?\s*(.*)", text, re.IGNORECASE | re.DOTALL)
        if not m:
            return JudgeVerdict(False, f"unparseable judge answer: {text.strip()[:120]!r}")
        reason = m.group(2).strip().splitlines()[0][:200] if m.group(2).strip() else ""
        return JudgeVerdict(m.group(1).upper() == "PASS", reason)


def parse_judge_spec(spec: str) -> Judge:
    kind, _, model = spec.partition(":")
    if kind != "ollama" or not model:
        raise UsageError("--judge must look like 'ollama:<model>'")
    return OllamaJudge(model)


def apply_judge(cases: list[Case], suite: SuiteResult, judge: Judge) -> None:
    """Judge the stored output of every case that declares a `judge:` criterion; results go to `suite.judge`."""
    by_id = {c.id: c for c in cases}
    verdicts: list[dict[str, Any]] = []
    for cr in suite.cases:
        case = by_id.get(cr.case_id)
        if case is None or not case.judge:
            continue
        for run in cr.runs:
            if run.status not in ("pass", "fail") or run.output is None:
                verdicts.append({"case_id": cr.case_id, "repetition": run.repetition, "source": "judge", "judge": judge.name,
                                 "passed": None, "rationale": "no stored output to judge (use stored outputs)"})
                continue
            v = judge.judge(case.judge, case.input, run.output)
            verdicts.append({"case_id": cr.case_id, "repetition": run.repetition, "source": "judge", "judge": judge.name,
                             "passed": v.passed, "rationale": v.rationale})
    suite.judge = verdicts
