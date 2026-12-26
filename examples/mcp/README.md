# Check the tools of an MCP server

EvalGate evaluates agents. This example points the same cases, baseline and exit codes at an MCP server's tools, so one
gate covers the agent and the tools it relies on. It calls the tools directly: no model, no key, and nothing to install
beyond EvalGate.

```bash
cd examples/mcp
evalgate gate                                    # exit 0: the server answers as in the baseline
evalgate gate --config evalgate-breaking.yaml    # exit 1: the next version refuses its callers
```

A server that never answers gives `NOT MEASURED` and exit 3, in place of a pass or a fail.

## Use it on your server

1. Copy `mcp_tool.py`. Set `argv` in `evalgate.yaml` to your server: a URL, or the command that starts it over stdio.
2. Write one case per call, with arguments a real caller sends:

   ```yaml
   - id: finds-a-free-time
     critical: true
     input: {tool: check_table, args: {day: "2030-01-15", near: [48.85, 2.35]}}
     expect:
       contains: ["19:30"]
       json_schema: {required: [is_error], properties: {is_error: {const: false}}}
   ```

3. Record the baseline: `evalgate run`, then `evalgate baseline update --results evalgate-results.json`.

For a login, set `MCP_AUTHORIZATION`, for example to `Bearer <token>`.

**Always state `is_error`.** Many servers send a refusal of the arguments as a normal result with `isError: true`. A case
that checks only the text can pass on a refusal, and the tool never ran. For a case that expects a refusal, check the
reason too, as `refuses-a-day-that-is-no-date` does.

## Limits

- It runs the tools, so point it at a test server when a tool writes.
- It starts a new connection for each call, and a new process over stdio. State does not carry from one case to the next.
- It gives a server over stdio 20 seconds in all (`TIMEOUT_S`). Keep `timeout_s` in `evalgate.yaml` above that, or a silent
  server stays running after the check.
- It reads tools only, not resources or prompts, and has no OAuth flow.
- If some cases answer and others get no answer, the gate reports the silent ones as failures, not as `NOT MEASURED`.
- It does not compare tool schemas. For schema diffs, or a test tool made only for MCP, see
  [mcp-rig](https://github.com/gorkemgul/mcp-rig), [mcp-contract-ci](https://github.com/Sh0oya/mcp-contract-ci) or
  [promptfoo](https://www.promptfoo.dev/docs/providers/mcp/).
