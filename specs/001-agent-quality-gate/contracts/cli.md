# Contrato — CLI `evalgate`

```text
evalgate validate <casos...>                  # solo carga y valida (código 2 si hay errores)
evalgate run  --config evalgate.yaml [--out evalgate-results.json] [--repetitions N]
              [--judge ollama:<modelo>] [--allow-not-measured] [--no-output]
evalgate gate --config evalgate.yaml --baseline evalgate-baseline.json
              [--results evalgate-results.json] [--judge-gates]
evalgate baseline update --results evalgate-results.json --baseline evalgate-baseline.json
evalgate report --results evalgate-results.json [--baseline ...] --md out.md --html out.html
```

## Códigos de salida
| Código | Significado |
|---|---|
| 0 | corrida/compuerta aprobada |
| 1 | reprobada: regresión, caso crítico en rojo o umbral excedido |
| 2 | error de uso o de validación (casos inválidos, configuración, línea base incompatible o ausente) |
| 3 | **no medida** (sin datos suficientes). Con `--allow-not-measured` el código es 0 pero el texto sigue diciendo «NOT MEASURED» |

## Garantías
- `run` en estado `not_measured` escribe un informe de diagnóstico (`status: not_measured`) y **no** un resultado utilizable por `baseline update`.
- `baseline update` rechaza resultados `not_measured` o con errores sin resolver (código 2).
- La compuerta nunca crea una línea base por sí sola.
- `gate` sobre resultados `not_measured` (o si el agente no responde al ejecutarse) termina con código 3 y no compara.
- Salida de texto: una línea de resumen estable al final (`RESULT: pass|fail|usage_error|not_measured`).
