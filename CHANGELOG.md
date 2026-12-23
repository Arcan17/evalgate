# Changelog

Notable changes are recorded here. See the [GitHub tag](https://github.com/Arcan17/evalgate/tree/v0.1.0) for the precise source of the initial version.

## Unreleased

- Add an example that checks the tools of an MCP server over stdio or Streamable HTTP, with no model.
- Document contribution workflow, security reporting, maintenance priorities and known execution isolation limits.

## 0.1.0 — 2026-11-26

Initial tagged version.

- Declarative YAML cases, validation and deterministic evaluation of AI-agent responses and tool calls.
- Python, HTTP and command adapters.
- Versioned baselines, configurable regression gates, critical case handling and explicit `NOT MEASURED` status.
- JSON results, Markdown and standalone HTML reports, and a composite GitHub Action.
- Synthetic support-agent examples, regression demonstration and offline CI checks.
- Optional, separately labelled local model and judge workflows.

See [README.md](README.md) for commands and limitations.
