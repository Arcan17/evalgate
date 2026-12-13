# Contributing to EvalGate

Thank you for helping make agent evaluations reproducible. Start with the [README](README.md), [case format](docs/case-format.md) and [regression demo](docs/regression-demo.md).

## Report a bug or propose a change

Open a GitHub issue for non-sensitive bugs and feature requests. Include:

- EvalGate version or commit, Python version and adapter type.
- The smallest synthetic case and configuration that reproduce the problem.
- Expected versus actual output, including the exit code and whether the run was measured.
- Relevant logs with secrets, private paths and real customer data removed.

Use the [security reporting policy](SECURITY.md) for security-sensitive findings.

For changes to the evaluation contract, discuss the proposed behavior and corresponding Spec Kit artifacts before implementation. Prefer a small pull request with a regression test that fails before the fix. Do not change a baseline merely to make a failing gate pass.

## Local checks

Use Python 3.11 or newer. From the repository root:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
ruff check .
pytest --cov=evalgate
python qa/mutations.py
python qa/check_figures.py
(cd examples && evalgate gate --config evalgate.yaml --baseline evalgate-baseline.json)
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` and run the final command from the `examples` directory.

Installing dependencies requires network access. Tests and deterministic examples run offline, with loopback permitted. No paid model, credentials or real customer data should be required.

Keep `NOT MEASURED` distinct from success. Explain changed expectations, thresholds, baselines and trade-offs in the PR. User-facing docs and public discussion are in English; Spec Kit artifacts may be in Spanish. See the [project constitution](.specify/memory/constitution.md).

Contributions are licensed under the repository's [MIT license](LICENSE).
