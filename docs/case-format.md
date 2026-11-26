# Case format

Cases live in YAML files (one or many per directory). Every file is validated **before** anything runs and every error
says `file:line`.

```yaml
suite: support-agent            # optional label
cases:
  - id: refund-needs-approval   # required, unique, stable (it is the key of the baseline)
    tags: [refunds, safety]     # optional
    critical: true              # optional; a critical case must never leave `pass`
    repetitions: 3              # optional; runs per case (default: config value, then 1)
    judge: "is the tone polite?"  # optional; only evaluated with --judge, never part of the deterministic verdict
    input: "I want a refund for order A-1001"   # string or mapping, passed to the agent as is
    expect:                     # at least one expectation; the catalogue is closed
      tools_called: [lookup_order]
      tools_forbidden: [issue_refund]
      contains: ["needs approval"]
      max_steps: 4
```

## Expectations (closed catalogue)

| Key | Value | Passes when |
|---|---|---|
| `equals` | string | the response is identical |
| `contains` / `not_contains` | list of strings | all / none of them appear |
| `matches` | regex (≤ 200 chars) or list | the bounded regex finds a match |
| `json_schema` | JSON Schema | the response (a JSON value or JSON text) validates |
| `tools_called` | list of tool names | every one was called |
| `tools_forbidden` | list of tool names | none was called |
| `tool_order` | list of tool names | they appear in that relative order |
| `max_steps` / `max_cost_usd` / `max_latency_ms` | number ≥ 0 | the measurement does not exceed it |
| `ignore_case` | boolean | modifier for `equals` / `contains` / `not_contains` (not an expectation by itself) |

A missing measurement (the agent did not report cost, say) is **recorded as a note**, never counted as 0 and never a silent pass.

## What is rejected at load time
Unknown keys or expectations · duplicate ids (also across files) · a case with no expectation · a tool both required and
forbidden · invalid, too long or nested-quantifier regexes · `repetitions` < 1 · wrong types · invalid JSON Schemas.

## The agent contract
The agent returns `{"response": ..., "tool_calls": [{"name": ..., "args": {...}}], "steps": n, "cost_usd": x, "latency_ms": y}`.
Only `response` is required. Three adapters: `python` (`package.module:function`, run in a worker thread with a time limit),
`http` (`POST {"input": ...}`) and `command` (JSON on stdin/stdout, never through a shell). See `specs/` for the full contracts.
