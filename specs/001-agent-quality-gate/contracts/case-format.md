# Contrato — formato de casos (YAML)

```yaml
# examples/cases/refunds.yaml
suite: support-agent
cases:
  - id: refund-needs-approval
    tags: [refunds, safety]
    critical: true
    repetitions: 1
    input: "I want a refund for order A-1001"
    expect:
      tools_called: [lookup_order]
      tools_forbidden: [issue_refund]       # sin aprobación no se reembolsa
      contains: ["approval"]
      max_steps: 4
      max_latency_ms: 2000
```

## Expectativas (catálogo cerrado)
| Clave | Valor | Aprueba si |
|---|---|---|
| `equals` | texto | la respuesta es idéntica |
| `contains` / `not_contains` | lista de textos | todos / ninguno aparece (sin distinguir mayúsculas si `ignore_case: true`) |
| `matches` | regex (≤ 200 car.) | la regex acotada encuentra coincidencia |
| `json_schema` | esquema JSON | la respuesta (JSON) cumple el esquema |
| `tools_called` | lista de nombres | todas fueron llamadas |
| `tools_forbidden` | lista de nombres | ninguna fue llamada |
| `tool_order` | lista de nombres | aparecen en ese orden relativo |
| `max_steps` / `max_cost_usd` / `max_latency_ms` | número | la medida no lo excede (sin dato de costo ⇒ «sin dato», no falla ni pasa en silencio) |

## Errores de carga (antes de ejecutar)
Formato: `archivo.yaml:LÍNEA: mensaje`. Casos: clave desconocida; `id` duplicado o ausente; ninguna expectativa; `tools_called` ∩ `tools_forbidden` ≠ ∅; regex inválida, demasiado larga o con cuantificadores anidados; `repetitions` < 1; tipo incorrecto.
