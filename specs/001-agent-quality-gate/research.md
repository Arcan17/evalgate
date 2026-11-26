# Research — EvalGate

Decisiones que resolvían los puntos abiertos de la especificación. Las alternativas externas se citan de conocimiento general (sin afirmaciones comparativas de rendimiento); no se evaluaron en esta fase.

## D1 — Forma de entrega: CLI + biblioteca (no plugin de pytest)
- **Decisión**: paquete con CLI `evalgate` y API Python mínima.
- **Razón**: la compuerta necesita códigos de salida propios (aprobada/reprobada/no medida) y reportes; un CLI se integra igual en CI de cualquier lenguaje.
- **Alternativas**: plugin de pytest (acopla a pytest y a Python, dificulta el tercer código de salida); servicio web (fuera de alcance).

## D2 — Casos en YAML con marcas de línea
- **Decisión**: PyYAML, cargando con `yaml.compose` para conservar línea/columna de cada nodo y reportar errores por archivo y línea (FR-001, SC-004).
- **Alternativas**: JSON (sin comentarios, peor lectura); TOML (listas anidadas incómodas); Pydantic (dependencia extra y no da líneas de YAML).

## D3 — Verificaciones deterministas (catálogo cerrado)
`equals`, `contains`, `not_contains`, `matches` (regex acotada), `json_schema` (jsonschema), `tools_called`, `tools_forbidden`, `tool_order` (opcional), `max_steps`, `max_cost_usd`, `max_latency_ms`. Cada una devuelve `(ok, motivo)`. Catálogo **cerrado**: un campo desconocido es error de carga (evita casos que «pasan» por no verificar nada).

## D4 — Regex acotada
- **Decisión**: longitud máxima de patrón (200) y de texto evaluado (20 000); rechazo estático de cuantificadores anidados (`(a+)+`, `(.*)*`); patrón inválido = error de carga.
- **Razón**: `re` no tiene tiempo límite; en lugar de añadir la dependencia `regex`, se acota el espacio del problema. Límite conocido documentado: la heurística no prueba ausencia de backtracking exponencial en todos los casos.

## D5 — Protocolo del agente y 3 adaptadores
- Salida normalizada: `response`, `tool_calls[]`, y opcionales `steps`, `cost_usd`, `latency_ms`, `tokens`. Si falta `latency_ms`, se mide tiempo de pared; si falta `cost_usd`, la dimensión es «sin dato» (nunca 0).
- `pyfunc`: `modulo:funcion`; `http`: POST JSON con `urllib` (sin `requests`); `command`: JSON por stdin/stdout, **sin shell**, con tiempo límite. El adaptador `python` corre en un hilo con tiempo límite: si vence, la ejecución se registra como `timeout` y la corrida continúa; el hilo huérfano no se puede matar (límite conocido; para aislamiento total, usar `command`).

## D6 — Repeticiones y consistencia
- Caso con `repetitions: N`. Estados: `pass` (N/N), `flaky` (0<k<N), `fail` (0/N). Tasa de la suite = aprobaciones totales / ejecuciones totales. Consistencia por caso = max(k, N−k)/N; consistencia de la suite = fracción de casos con veredicto unánime.
- Un caso **crítico** solo cuenta como aprobado si pasa N/N (FR-005 + historia 3).

## D7 — Línea base y compuerta
- `evalgate-baseline.json` con `format_version` y, por caso: huella SHA-256 de su definición canonizada, estado, tasa, mediana de costo, latencia p50/p95.
- Compara: caída de tasa global, casos críticos que pasan a no-pass, aumento de costo y de latencia p95. La huella es **por caso**: un caso nuevo se lista y no bloquea (salvo que sea crítico y esté en rojo); un caso con la misma `id` pero definición distinta se marca «definición cambiada» y no se compara su estado hasta actualizar la línea base; una `format_version` desconocida es código 2.
- **Umbrales por defecto**: caída de tasa > 5 puntos; cualquier crítico a no-pass; costo +20 %; latencia p95 +50 % **y** > 50 ms de aumento absoluto (evita ruido en agentes rápidos). Configurables en `evalgate.yaml`.
- Actualizar: `evalgate baseline update` explícito; se rechaza si la corrida es `not_measured`.

## D8 — Códigos de salida
`0` aprobada · `1` reprobada/regresión · `2` error de uso o de validación (casos, línea base incompatible, configuración) · `3` **no medida**. (El 3 mantiene el criterio ya usado en una herramienta previa del autor.) Ninguna corrida `not_measured` escribe resultados con apariencia de medición: solo un informe de diagnóstico con `status: not_measured`. `gate` sobre resultados `not_measured` (o si el agente no responde al ejecutarse) termina con código 3 sin comparar.

## D9 — «No medida»
Condiciones: el agente no arrancó, ningún caso obtuvo respuesta (todas las ejecuciones con error de adaptador o tiempo agotado), o el adaptador no pudo conectarse. Mezcla (algunos con respuesta) = medida, con los errores contados como fallos del caso. Umbral: respuestas obtenidas = 0 ⇒ `not_measured`.

## D10 — Juez LLM opcional
Interfaz `Judge.score(case, output) -> verdict`; implementación `OllamaJudge` (HTTP local). Activación solo con `--judge ollama:<modelo>`; veredictos con `source: "judge"`, reportados aparte y **fuera de la compuerta** salvo `--judge-gates`. En CI/pruebas solo se usa un juez simulado.

## D11 — Reporte sin dependencias
Markdown por plantilla de texto; HTML con plantilla interna, CSS en línea, sin scripts ni CDN, **todo texto del agente escapado** (`html.escape`). Desglose por etiqueta y comparación con línea base (nuevos / empeorados / mejorados).

## D12 — Agentes de ejemplo y regresión provocada
- `support_agent`: agente de soporte ficticio por reglas con herramientas `lookup_order`, `issue_refund` (exige aprobación explícita) y `escalate`; costo/latencia simulados de forma determinista.
- Regresión: interruptor `SUPPORT_AGENT_BUG=refund_without_approval` (variable de entorno) que hace que el agente reembolse sin aprobación; la compuerta debe fallar en el caso crítico correspondiente. Documentada paso a paso en `docs/regression-demo.md`.
- `ollama_agent`: opcional; si no hay Ollama, `not_measured`.

## D13 — Mutaciones propias
Arnés `qa/mutations.py` (mismo enfoque que el autor ya usó en otro proyecto): se rompe una propiedad en una copia y alguna prueba debe fallar. Meta: ≥ 25 mutaciones, todas detectadas; el número se publica con su comando.

## D14 — Integración en CI
`action.yml` (acción compuesta: instala el paquete y ejecuta `evalgate gate`) + flujo de ejemplo. El fallo del trabajo se rige por los códigos de salida (1 y 3 fallan por defecto; 3 puede declararse «permitido» con `--allow-not-measured` para ejemplos con modelo local opcional).

## D15 — Configuración (`evalgate.yaml`)
Módulo `config.py`: agente (`python` | `http` | `command`), tiempo límite, repeticiones por defecto, umbrales y rutas. Validación con el mismo mecanismo de errores `archivo:línea`; claves desconocidas, tipos incorrectos y umbrales fuera de rango (p. ej. porcentajes negativos) ⇒ código 2. Contrato en `contracts/config-format.md`.

## D16 — Salidas del agente en los resultados
Los resultados guardan la salida del agente **truncada a 500 caracteres** para depurar; `--no-output` la omite. La línea base nunca contiene salidas. Los reportes escapan todo texto externo.

## D17 — «Sin red» (precisión)
Pruebas y CI no usan internet; el loopback local sí (servidor HTTP de prueba). `tests/conftest.py` bloquea los sockets salientes salvo loopback. Solo instalar dependencias requiere red.

## Riesgos y límites conocidos
- Heurística de regex acotada (D4).
- El hilo de un agente `python` que se cuelga no se puede matar (D5).
- Latencia real depende de la máquina; la compuerta usa umbral relativo + piso absoluto y los ejemplos usan latencia simulada.
- No hay verificaciones semánticas ni evaluación de imágenes/audio (fuera de alcance).
