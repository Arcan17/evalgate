# Maintenance and direction

EvalGate helps maintainers of AI-agent software catch regressions in CI using deterministic, auditable checks. Its initial version is a small Python package and composite GitHub Action, not a hosted platform.

## Priorities

- Reproduce reported regressions with minimal synthetic cases before changing the evaluator.
- Preserve explicit failure behavior for critical cases and missing measurements.
- Review changes to adapters, schemas, baselines, escaping and secret-handling behavior with regression tests.
- Keep deterministic examples reproducible without credentials or paid APIs, and document known limits.
- Keep release notes and compatibility information tied to actual tested commits when publishing future versions.

Start with the [quickstart and evidence](../README.md), [contribution guide](../CONTRIBUTING.md), [security reporting policy](../SECURITY.md) and [changelog](../CHANGELOG.md). Issues and pull requests with synthetic reproductions are especially useful.

These priorities describe direction, not a guaranteed release schedule or a claim about adoption.
