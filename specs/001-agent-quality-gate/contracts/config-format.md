# Contrato — configuración `evalgate.yaml`

```yaml
agent:
  type: python                       # python | http | command
  target: "support_agent.agent:run"  # python: modulo:funcion
  # url: http://127.0.0.1:8000/run   # http
  # argv: ["python", "agent.py"]     # command (sin shell)
  timeout_s: 30
cases: ["cases/"]                    # archivos o carpetas
repetitions: 1                       # por defecto; un caso puede fijar el suyo
thresholds:
  max_pass_rate_drop: 0.05
  critical_must_not_regress: true
  max_cost_increase_pct: 20
  max_latency_increase_pct: 50
  latency_abs_floor_ms: 50
output:
  results: evalgate-results.json
  store_output: true                 # salida truncada a 500 caracteres
```

## Validación (código 2)
Formato `archivo.yaml:LÍNEA: mensaje`. Claves desconocidas; tipo de agente inválido o con campos que no le corresponden; `timeout_s` ≤ 0; umbrales negativos o fuera de rango; rutas inexistentes. Una configuración mínima de un agente nuevo ocupa menos de 30 líneas (SC-006).
