# Modelo de datos — EvalGate

## Caso (`Case`)
| Campo | Tipo | Notas |
|---|---|---|
| `id` | texto único | obligatorio; estable (clave de la línea base) |
| `input` | texto o mapa | lo que recibe el agente |
| `tags` | lista de texto | opcional |
| `critical` | booleano | por defecto falso |
| `repetitions` | entero ≥ 1 | por defecto 1 |
| `expect` | mapa de expectativas | catálogo cerrado (ver `contracts/case-format.md`) |
| `source` | archivo + línea | para mensajes de error |

Reglas: `id` único en el conjunto; al menos una expectativa; sin contradicciones (`tools_called` ∩ `tools_forbidden` = ∅); patrones válidos y acotados.

## Salida del agente (`AgentOutput`)
`response` (texto o JSON), `tool_calls` (lista de `{name, args}`), `steps` (opcional), `cost_usd` (opcional), `latency_ms` (opcional; si falta, tiempo de pared), `tokens` (opcional).

## Ejecución (`RunResult`)
`case_id`, `repetition`, `status` (`pass` | `fail` | `error` | `timeout`), `reasons[]`, `output` (truncada a ≤ 500 caracteres; omitida con `--no-output`), medidas (`cost_usd|None`, `latency_ms`, `steps`), `source` (`rules` | `judge`).

## Resultado por caso (`CaseResult`)
`case_id`, `runs[]`, `passed`, `total`, `pass_rate`, `state` (`pass` | `flaky` | `fail`), `critical`, `tags`, `consistency` (max(k, N−k)/N), `fingerprint` (huella de la definición del caso), agregados de costo y latencia (mediana, p95).

## Corrida (`SuiteResult`)
`status` (`measured` | `not_measured`), `reason` (si no medida), `cases[]` (cada uno con su `fingerprint`), resumen (tasa global, consistencia, por etiqueta, críticos), `format_version`, `evalgate_version`, `judge` (opcional, separado).

## Línea base (`Baseline`)
`format_version`, `created_with`, y por caso: `fingerprint` (hash de la definición), `state`, `pass_rate`, `critical`, `cost_median|null`, `latency_p50`, `latency_p95`. No contiene salidas del agente (evita filtrar datos).

## Umbrales (`Thresholds`)
`max_pass_rate_drop` (0.05), `critical_must_not_regress` (true), `max_cost_increase_pct` (20), `max_latency_increase_pct` (50), `latency_abs_floor_ms` (50).

## Veredicto de compuerta (`GateVerdict`)
`status` (`pass` | `fail` | `usage_error` | `not_measured`), `violations[]` (`kind`, `case_id|None`, `before`, `after`, `threshold`), `improvements[]`, `new_cases[]`, `removed_cases[]`, `changed_cases[]` (definición cambiada).

## Transiciones de estado de un caso
`pass → fail|flaky` (empeora) · `flaky → fail` (empeora) · `fail|flaky → pass` (mejora) · ausente → `*` (nuevo) · misma `id` con huella distinta ⇒ «definición cambiada» (no se compara el estado). Para casos críticos, cualquier salida de `pass` viola la compuerta.

## Configuración (`Config`)
`agent` (`type`: `python` | `http` | `command` + `target`/`url`/`argv`, `timeout_s`), `cases` (rutas), `repetitions` (por defecto 1), `thresholds` (ver Umbrales), `output` (rutas de resultados, `store_output`: verdadero por defecto, truncado a 500). Validada al cargar; claves desconocidas o valores fuera de rango ⇒ error con archivo y línea.
