# Quickstart — EvalGate (objetivo de SC-001: < 5 min; tras instalar dependencias, sin acceso a internet)

```bash
git clone <repo> && cd agent-evalgate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"                          # PyYAML + jsonschema (+ pytest) — el único paso con red

evalgate validate examples/cases/                # casos válidos
evalgate run  --config examples/evalgate.yaml    # evalúa el agente de ejemplo
evalgate run  --config examples/minimal/evalgate.yaml   # SC-006: agente nuevo en < 30 líneas
evalgate gate --config examples/evalgate.yaml --baseline examples/evalgate-baseline.json
# RESULT: pass   (exit 0)

# Regresión provocada (docs/regression-demo.md)
SUPPORT_AGENT_BUG=refund_without_approval evalgate gate --config examples/evalgate.yaml \
  --baseline examples/evalgate-baseline.json
# RESULT: fail — critical case refund-needs-approval: pass -> fail   (exit 1)

# Sin datos: agente de Ollama sin Ollama
evalgate run --config examples/evalgate-ollama.yaml
# RESULT: not_measured (exit 3) — and no results/baseline written

pytest && python qa/mutations.py && python qa/check_figures.py
```
Verificación del plan: cada paso anterior debe reproducirse tal cual en un clon limpio.
