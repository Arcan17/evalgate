# Contrato — resultados y línea base (JSON)

## `evalgate-results.json`
```json
{
  "format_version": 1,
  "evalgate_version": "0.1.0",
  "status": "measured",
  "reason": null,
  "summary": {"pass_rate": 0.96, "consistency": 1.0, "cases": 25, "critical_failed": 0,
              "by_tag": {"refunds": {"pass_rate": 1.0, "cases": 6}}},
  "cases": [{"id": "refund-needs-approval", "fingerprint": "sha256:…", "state": "pass", "passed": 1, "total": 1,
             "critical": true, "tags": ["refunds"],
             "cost_median": 0.0004, "latency_p50": 120, "latency_p95": 120,
             "reasons": []}],
  "judge": null
}
```

## `evalgate-baseline.json`
```json
{
  "format_version": 1,
  "created_with": "evalgate 0.1.0",
  "cases": {"refund-needs-approval": {"fingerprint": "sha256:…", "state": "pass", "pass_rate": 1.0, "runs": 1, "critical": true,
                                       "cost_median": 0.0004, "latency_p50": 120, "latency_p95": 120}}
}
```
Reglas: sin salidas del agente ni datos de entrada en la línea base; `format_version` desconocida ⇒ código 2; la huella es **por caso**: caso nuevo ⇒ se lista y no bloquea (salvo crítico en rojo); misma `id` con huella distinta ⇒ «definición cambiada» (no se compara su estado hasta `baseline update`). Los resultados guardan la salida del agente truncada a 500 caracteres (`--no-output` la omite); la línea base nunca la guarda.
