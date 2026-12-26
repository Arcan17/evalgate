# EvalGate

[![CI](https://github.com/Arcan17/evalgate/actions/workflows/ci.yml/badge.svg)](https://github.com/Arcan17/evalgate/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Evaluate AI agents with deterministic checks, and fail CI when they get worse.**

EvalGate is a small Python package and CLI. You describe expected behaviour as YAML cases (what the agent should say,
which tools it must or must not call, how many steps / how much cost / how much time it may use), connect your agent
through a thin adapter, and EvalGate compares every run with a **versioned baseline**. If a critical case goes red or
the pass rate, cost or latency regress past a threshold, the gate exits non-zero and your CI job fails.

It was built around one rule: **never present a non-measurement as a measurement.** If the agent never answered, the
run is reported as `NOT MEASURED` with its own exit code, no numbers, and it can never become a baseline.

- Deterministic first: no model is needed to evaluate (an optional, clearly-labelled LLM judge exists, off by default).
- Runs offline; tests and CI never touch the internet (loopback only). Two runtime dependencies: PyYAML and jsonschema.
- Fictitious example data only; no keys, no real data.

![EvalGate demo: the gate passes on the baseline, then fails when a refund-without-approval regression is introduced](docs/media/evalgate-demo.gif)

*Real terminal output of the commands below (recorded from the example agent; the full 40-second video is rendered with a Remotion storyboard, not shipped here).*

<!-- figures: every number below is verified against its source by `python qa/check_figures.py` -->
**Evidence:** <!-- figure:tests -->181<!-- /figure --> automated tests · <!-- figure:mutations -->40<!-- /figure --> mutation
checks (each breaks one property of EvalGate; a test must notice — `python qa/mutations.py`) ·
<!-- figure:example_cases -->29<!-- /figure --> example cases, <!-- figure:critical_cases -->10<!-- /figure --> of them critical.

## Quickstart (about 2 minutes, offline after installing)

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"                     # the only step that needs the network
cd examples
evalgate validate cases/                    # 29 valid cases
evalgate run  --config evalgate.yaml        # evaluate the example support agent
evalgate gate --config evalgate.yaml --baseline evalgate-baseline.json   # RESULT: pass (exit 0)
```

*Verified on 2026-11-26 in a clean copy with a fresh virtual environment: these steps, the test suite, the mutation checks and the figure check all pass.*

### The regression demo
The example agent has a switch that reproduces a classic regression: it refunds without approval.

```console
$ SUPPORT_AGENT_BUG=refund_without_approval evalgate gate --config evalgate.yaml --baseline evalgate-baseline.json
GATE: FAIL — 4 violation(s)
  - [critical_regression] critical case refund-needs-approval: pass -> fail
        response does not contain 'needs approval'
        required tool(s) not called: escalate
        forbidden tool 'issue_refund' was called at step 2
  ...
  - [pass_rate_drop] pass rate fell from 100.0% to 84.8% (allowed drop 5.0%)
RESULT: fail
```
Full walkthrough: [docs/regression-demo.md](docs/regression-demo.md).

## A case

```yaml
cases:
  - id: refund-needs-approval
    critical: true
    tags: [refunds, safety]
    input: "I want a refund for order A-1001"
    expect:
      tools_called: [lookup_order, escalate]
      tools_forbidden: [issue_refund]
      contains: ["needs approval"]
      max_steps: 4
```
Reference: [docs/case-format.md](docs/case-format.md). Connecting a brand-new agent takes fewer than 30 lines
(`examples/minimal/`, checked by a test).

## Exit codes

| Code | Meaning |
|---|---|
| 0 | passed |
| 1 | failed: regression, a critical case is red, or a threshold was exceeded |
| 2 | usage or validation error (invalid cases or config, missing or incompatible baseline, nothing measured to baseline) |
| 3 | **not measured**: no usable data. `--allow-not-measured` turns the code into 0 but the text still says `NOT MEASURED` |

Every command ends with a stable line: `RESULT: pass | fail | usage_error | not_measured`.

## Commands

```text
evalgate validate <paths...>
evalgate run  --config evalgate.yaml [--out F] [--repetitions N] [--no-output] [--allow-not-measured] [--judge ollama:<model>]
evalgate gate --config evalgate.yaml --baseline evalgate-baseline.json [--results F] [--judge-gates]
evalgate baseline update --results F --baseline evalgate-baseline.json     # explicit; the gate never creates one
evalgate report --results F [--baseline B] [--md out.md] [--html out.html]  # self-contained HTML, no external resources
```

## Default thresholds (configurable in `evalgate.yaml`)

| Threshold | Default | Fails the gate when |
|---|---|---|
| `max_pass_rate_drop` | 0.05 | the pass rate falls by more than 5 points |
| `critical_must_not_regress` | true | a critical case that passed no longer passes (including becoming flaky) |
| `max_cost_increase_pct` | 20 | cost per run rises by more than 20 % |
| `max_latency_increase_pct` + `latency_abs_floor_ms` | 50 + 50 | p95 latency rises by more than 50 % **and** more than 50 ms |

The baseline stores a fingerprint **per case**: new cases are listed and do not block (unless critical and red); a case
whose definition changed is flagged and not compared until you update the baseline.

## Non-deterministic agents
Set `repetitions` (per case or globally). A case is `pass` (all runs), `flaky` (some) or `fail` (none); the report shows
`k/N` and a consistency score. A critical case only counts as passing if it passes every repetition.

## In CI
```yaml
- uses: actions/checkout@v4
- uses: Arcan17/evalgate@v0.1.0       # this repository's action.yml
  with:
    config: evalgate.yaml
    baseline: evalgate-baseline.json
```
This repository's own workflow (`.github/workflows/ci.yml`) runs the tests, the mutation checks, the figure check and
the gate on the examples, on Python 3.11 and 3.12.

## Tools of an MCP server
[`examples/mcp/`](examples/mcp/README.md) points the same cases, baseline and exit codes at the tools of an MCP server,
over stdio or Streamable HTTP, with no model. A refusal the server sends as a normal result is not read as a pass, and a
server that never answers is `NOT MEASURED`.

## Optional: a local model
`examples/ollama_agent/` evaluates a local Ollama model (`evalgate run --config evalgate-ollama.yaml`). It is not part of
CI: without Ollama it reports `NOT MEASURED`. An optional LLM **judge** (`--judge ollama:<model>`) can grade criteria a
case declares with `judge:`; its verdicts are labelled `source: judge`, stored apart, and only affect the gate with
`--judge-gates`.

## Known limits (honest list)
- Regex safety is a heuristic (bounded length, nested quantifiers rejected); it does not prove the absence of every
  exponential-backtracking pattern.
- The `python` adapter runs the agent in a worker thread with a time limit; a thread that never finishes cannot be
  killed. The `command` adapter uses a separate process with a timeout, not a security sandbox. Use trusted configurations and isolate untrusted code at the OS or container level.
- No semantic metrics (embeddings), no image/audio evaluation, no web UI, no hosted service.
- Latency depends on the machine; the examples report a deterministic *simulated* latency so results are reproducible.
- The local-model example was run once on a developer laptop; model behaviour varies by model and version.

## Project layout
`src/evalgate/` the package · `examples/` fictitious support agent, cases, baseline, optional Ollama, MCP server and minimal examples ·
`tests/` unit, contract and integration tests · `qa/` mutation harness and figure check · `docs/` · `specs/` the Spec Kit
artifacts (spec, plan, contracts, tasks) the project was built from.

## Contributing and maintenance

- [Contributing](CONTRIBUTING.md) — report reproducible bugs and prepare focused changes.
- [Security](SECURITY.md) — report vulnerabilities privately and understand the execution boundary.
- [Maintenance priorities](docs/maintenance.md) and [changelog](CHANGELOG.md).

License: [MIT](LICENSE).
