# Tasks: EvalGate — compuerta de calidad para agentes de IA

**Input**: `specs/001-agent-quality-gate/` (spec.md, plan.md, research.md, data-model.md, contracts/, quickstart.md)

**Tests**: SÍ — la constitución (principio VII) exige pruebas, mutaciones y cifras verificadas; las pruebas de cada historia se escriben **antes** de su implementación y deben fallar primero.

**Convención**: `- [ ] T### [P?] [US?] Descripción con ruta`. `[P]` = paralelizable (archivos distintos, sin dependencias pendientes). Rutas relativas a la raíz del repositorio `agent-evalgate/`.

---

## Phase 1: Setup

- [X] T001 Crear `pyproject.toml` (paquete `evalgate`, `src/` layout, Python ≥ 3.11, dependencias `PyYAML` y `jsonschema`, extra `dev` con `pytest`, `pytest-cov`, `ruff`; script de consola `evalgate = evalgate.cli:main`)
- [X] T002 [P] Crear `src/evalgate/__init__.py` (con `__version__ = "0.1.0"`) y la estructura de carpetas `src/evalgate/{adapters,report}/`, `tests/{unit,contract,integration}/`, `examples/{support_agent,ollama_agent,cases}/`, `qa/`, `docs/`
- [X] T003 [P] Crear `.gitignore` (venv, `__pycache__`, `.pytest_cache`, `dist/`, `*.egg-info`, `out/`) y la configuración de `ruff` y `pytest` en `pyproject.toml`
- [X] T004 [P] `tests/conftest.py`: bloquea sockets salientes salvo loopback (las pruebas fallan si algo intenta salir a internet) y una prueba que lo verifica (FR-014, principio I)
- [X] T005 [P] Crear `LICENSE` (MIT) y un `README.md` mínimo (título, una línea de propósito) para completar en T053

## Phase 2: Foundational (bloquea todas las historias)

- [X] T006 Crear `src/evalgate/errors.py`: excepciones tipadas (`CaseError` con archivo/línea, `AdapterError`, `BaselineError`, `UsageError`)
- [X] T007 Crear `src/evalgate/model.py`: dataclasses `Case`, `AgentOutput`, `RunResult`, `CaseResult`, `SuiteResult`, `Thresholds`, `GateVerdict` según `data-model.md`
- [X] T008 [P] Crear `src/evalgate/regex_safety.py` (largo máximo de patrón 200 y de texto 20 000; rechazo de cuantificadores anidados; patrón inválido ⇒ `CaseError`) — FR-003
- [X] T009 [P] Crear `tests/unit/test_regex_safety.py` y `tests/unit/test_model.py` (patrones válidos/ inválidos/ anidados; invariantes de las dataclasses)
- [X] T010 [P] `tests/unit/test_config.py`: `evalgate.yaml` válido; claves desconocidas, tipo de agente inválido, `timeout_s` ≤ 0 y umbrales fuera de rango ⇒ error `archivo:línea` (código 2)
- [X] T011 `src/evalgate/config.py`: carga y valida `evalgate.yaml` (agente `python|http|command`, umbrales, rutas) según `contracts/config-format.md`
- [X] T012 Crear `src/evalgate/adapters/base.py`: protocolo `Adapter` y normalización de la salida (`response` obligatorio; resto opcional ⇒ «sin dato», nunca 0) — FR-004

**Checkpoint**: base lista; las historias pueden empezar.

---

## Phase 3: User Story 1 — Evaluar un agente con casos declarativos (P1) 🎯 MVP

**Objetivo**: cargar casos, ejecutarlos contra un agente y obtener veredicto por caso con motivo.
**Prueba independiente**: con el agente de soporte de ejemplo, `evalgate run` muestra veredicto y motivo por caso y el resumen coincide con la suma.

### Pruebas (escribir primero, deben fallar)
- [X] T013 [P] [US1] `tests/unit/test_cases.py`: carga válida; errores `archivo:línea` por clave desconocida, `id` duplicado, sin expectativas, `tools_called`∩`tools_forbidden`, regex inválida, `repetitions` < 1 (FR-001, FR-003, SC-004)
- [X] T014 [P] [US1] `tests/unit/test_checks.py`: cada expectativa (`equals`, `contains`, `not_contains`, `matches`, `json_schema`, `tools_called`, `tools_forbidden`, `tool_order`, `max_steps`, `max_cost_usd`, `max_latency_ms`) aprueba y reprueba con motivo; costo ausente ⇒ «sin dato» (FR-002, FR-006)
- [X] T015 [P] [US1] `tests/unit/test_adapters.py`: `python` (un agente que se cuelga ⇒ `timeout` sin colgar la corrida), `command` (sin shell, código ≠ 0 ⇒ `error`, tiempo agotado ⇒ `timeout`) y `http` contra un servidor local de prueba (FR-004)

### Implementación
- [X] T016 [US1] `src/evalgate/cases.py`: carga YAML con `yaml.compose` (marcas de línea), validación del catálogo cerrado y huella SHA-256 **por caso** (definición canonizada) (FR-001, FR-003)
- [X] T017 [US1] `src/evalgate/checks.py`: catálogo de verificaciones deterministas ⇒ `(ok, motivo)` (FR-002, FR-006)
- [X] T018 [P] [US1] `src/evalgate/adapters/pyfunc.py` (`modulo:funcion`) en un hilo con tiempo límite; documentar el límite del hilo huérfano
- [X] T019 [P] [US1] `src/evalgate/adapters/command.py` (JSON stdin/stdout, sin shell, tiempo límite)
- [X] T020 [P] [US1] `src/evalgate/adapters/http.py` (POST JSON con `urllib`, tiempo límite)
- [X] T021 [US1] `src/evalgate/runner.py`: ejecuta un caso (1 repetición por ahora), aplica las verificaciones, usa la latencia reportada por el agente (o, si falta, la de pared), trunca la salida guardada a 500 caracteres y resume la suite (tasa global, por etiqueta, críticos)
- [X] T022 [US1] `src/evalgate/cli.py`: órdenes `validate` y `run` (lectura de `evalgate.yaml`, escritura de `evalgate-results.json`, línea final `RESULT: …`, opción `--no-output`)
- [X] T023 [US1] `examples/support_agent/agent.py`: agente de soporte ficticio determinista (`lookup_order`, `issue_refund` con aprobación explícita, `escalate`), costo y latencia simulados reproducibles
- [X] T024 [US1] `examples/cases/*.yaml`: ≈ 25 casos reales con etiquetas (`refunds`, `safety`, `orders`, `escalation`) y varios críticos; `examples/evalgate.yaml` (adaptador `python`, umbrales)
- [X] T025 [US1] `tests/integration/test_run_cli.py`: `evalgate run` sobre los ejemplos ⇒ código 0, resumen = suma de casos, `validate` falla con archivo y línea sobre un caso roto; los resultados guardan la salida truncada (≤ 500 caracteres) y `--no-output` la omite (FR-016)

**Checkpoint**: US1 funciona sola y es demostrable.

---

## Phase 4: User Story 2 — Compuerta de regresión contra línea base (P1) 🎯 MVP

**Objetivo**: comparar con una línea base versionada y fallar el CI si el agente empeora.
**Prueba independiente**: provocar la regresión documentada ⇒ la compuerta falla con motivo; revertir ⇒ pasa.

### Pruebas
- [X] T026 [P] [US2] `tests/unit/test_baseline.py`: escritura/lectura, `format_version` desconocida ⇒ error, huella por caso: caso nuevo ⇒ listado, definición cambiada ⇒ «definición cambiada» sin comparar su estado, la línea base no contiene salidas del agente (FR-007)
- [X] T027 [P] [US2] `tests/unit/test_gate.py`: caída de tasa > umbral, crítico pasa→no-pass, costo +20 %, latencia p95 +50 % con piso de 50 ms, mejora ⇒ pasa y sugiere actualizar, casos nuevos (no bloquean salvo crítico en rojo)/eliminados/con definición cambiada, línea base ausente ⇒ no se crea sola (FR-008, FR-009)
- [X] T028 [P] [US2] `tests/contract/test_cli_contract.py`: códigos de salida 0/1/2 y formato de `evalgate-results.json` / `evalgate-baseline.json` según `contracts/`

### Implementación
- [X] T029 [US2] `src/evalgate/baseline.py`: guardar/cargar con versión de formato y huella por caso; `update` explícito (FR-007, FR-009)
- [X] T030 [US2] `src/evalgate/gate.py`: comparación y umbrales por defecto de `research.md` D7, produce `GateVerdict` con violaciones y mejoras (FR-008)
- [X] T031 [US2] `src/evalgate/cli.py`: órdenes `gate` y `baseline update` con los códigos de `contracts/cli.md`; sobre resultados `not_measured` termina con código 3 sin comparar
- [X] T032 [US2] `examples/support_agent/agent.py`: interruptor `SUPPORT_AGENT_BUG=refund_without_approval` (la regresión provocada) y generar `examples/evalgate-baseline.json`
- [X] T033 [US2] `tests/integration/test_regression_demo.py`: con el interruptor la compuerta falla (código 1) nombrando el caso crítico y el cambio `pass → fail`; sin él pasa (código 0) (SC-002)
- [X] T034 [P] [US2] `docs/regression-demo.md`: la regresión paso a paso, con la salida real de los comandos

**Checkpoint**: US1 + US2 = MVP vendible.

---

## Phase 5: User Story 3 — Repeticiones y consistencia (P2)

**Objetivo**: evaluar agentes no deterministas con N repeticiones.
**Prueba independiente**: un agente que falla de forma controlada 1 de cada N veces ⇒ el caso muestra k/N y la compuerta usa esa tasa.

- [X] T035 [P] [US3] `tests/unit/test_runner_repetitions.py`: estados `pass`/`flaky`/`fail`, tasa k/N, consistencia (por caso max(k, N−k)/N; de la suite, fracción de casos unánimes), crítico solo aprueba con N/N (FR-005)
- [X] T036 [US3] `src/evalgate/runner.py`: repeticiones configurables (`repetitions` por caso o `--repetitions`), `state` por caso, consistencia de la suite
- [X] T037 [US3] `examples/support_agent/agent.py`: `SUPPORT_AGENT_FLAKY=N` (falla determinísticamente 1 de cada N ejecuciones, sin azar) y 2 casos de ejemplo con `repetitions`
- [X] T038 [US3] `src/evalgate/gate.py`: tratar `flaky` como empeoramiento respecto de `pass` y un crítico no unánime como reprobado; `tests/unit/test_gate.py` ampliado

---

## Phase 6: User Story 4 — Reporte legible y comparable (P2)

**Objetivo**: reporte Markdown y HTML autocontenido con comparación y desglose por etiqueta.
**Prueba independiente**: tras la regresión provocada, el reporte muestra el caso empeorado y su motivo, y se abre sin internet.

- [X] T039 [P] [US4] `tests/unit/test_report.py`: secciones (por caso, nuevos/empeorados/mejorados, por etiqueta); el HTML no contiene `http://`/`https://` externos ni `<script>`; **texto del agente con `<script>` y `&` queda escapado** (FR-010, FR-016, SC-005)
- [X] T040 [P] [US4] `src/evalgate/report/markdown.py`
- [X] T041 [P] [US4] `src/evalgate/report/html.py` (plantilla interna, CSS en línea, `html.escape` en todo texto externo)
- [X] T042 [US4] `src/evalgate/cli.py`: orden `report --md --html` (con o sin línea base)

---

## Phase 7: User Story 5 — Honestidad: «no medido» y juez opcional (P2)

**Objetivo**: nunca presentar como medición una corrida sin datos; juez solo opcional y etiquetado.
**Prueba independiente**: agente que nunca responde ⇒ código 3, sin resultados utilizables ni línea base modificada.

- [X] T043 [P] [US5] `tests/integration/test_not_measured.py`: agente que no arranca / nunca responde / todo `timeout` ⇒ código 3 con motivo; `baseline update` sobre ese resultado ⇒ código 2; mezcla con respuestas ⇒ medida; `gate` sobre resultados no medidos ⇒ código 3 sin comparar; `--allow-not-measured` ⇒ código 0 pero el texto dice `NOT MEASURED` (FR-009, FR-011, SC-003)
- [X] T044 [P] [US5] `tests/unit/test_judge.py`: sin `--judge` ningún veredicto es de modelo; con juez simulado los veredictos llevan `source: "judge"`, van aparte y no entran a la compuerta salvo `--judge-gates` (FR-012)
- [X] T045 [US5] `src/evalgate/runner.py` y `cli.py`: estado `not_measured` (respuestas obtenidas = 0), informe de diagnóstico sin apariencia de medición, código de salida 3 y `--allow-not-measured`
- [X] T046 [US5] `src/evalgate/baseline.py`: rechazar actualizar con resultados `not_measured` o con errores sin resolver
- [X] T047 [P] [US5] `src/evalgate/judge.py`: interfaz `Judge` y `OllamaJudge` (HTTP local, opt-in); `cli.py`: `--judge ollama:<modelo>` y `--judge-gates`

---

## Phase 8: User Story 6 — Ejemplos reales, integración en CI y README (P3)

**Objetivo**: un visitante clona, ejecuta sin red y reproduce todo.
**Prueba independiente**: en un clon limpio sin red, los pasos del quickstart dan exactamente lo documentado.

- [X] T048 [P] [US6] `examples/ollama_agent/agent.py` (adaptador `command`/`http` a Ollama local) y `examples/evalgate-ollama.yaml`; sin Ollama ⇒ `not_measured`
- [X] T049 [P] [US6] `examples/minimal/`: agente mínimo y `evalgate.yaml` de menos de 30 líneas propias + `tests/integration/test_minimal_example.py` que cuenta las líneas y evalúa el agente (SC-006)
- [X] T050 [P] [US6] `action.yml` (acción compuesta: instala el paquete y ejecuta `evalgate gate`) y `.github/workflows/ci.yml` (matriz Python 3.11 y 3.12: pruebas, mutaciones, compuerta sobre los ejemplos, verificación de cifras; ejemplo de Ollama con `--allow-not-measured`) — FR-015
- [X] T051 [US6] `tests/integration/test_quickstart.py`: ejecuta en un directorio temporal los pasos de `specs/001-agent-quality-gate/quickstart.md` y compara los códigos de salida (SC-001, SC-006)
- [X] T052 [P] [US6] `docs/case-format.md` (referencia pública del formato de casos, en inglés)
- [X] T053 [US6] `README.md` en inglés: qué es, quickstart, ejemplo de regresión, tabla de códigos de salida, límites conocidos (regex acotada, hilo de agente `python` que no se puede matar, sin evaluación semántica) y los umbrales por defecto y cifras con su comando (FR-017)

---

## Phase 9: Polish y evidencia

- [X] T054 `qa/mutations.py`: arnés de mutaciones (se rompe una propiedad en una copia; alguna prueba debe fallar) con ≥ 25 mutaciones sobre `cases`, `checks`, `regex_safety`, `runner`, `baseline`, `gate`, `report`, `cli` (SC-008)
- [X] T055 `qa/check_figures.py`: compara las cifras del README (pruebas, mutaciones, casos de ejemplo) con su fuente y falla si difieren (FR-017, SC-007); test en `tests/unit/test_check_figures.py`
- [X] T056 [P] Revisión de seguridad propia: sin secretos ni rutas privadas en reportes/ejemplos, el adaptador de comando no usa shell, HTML escapado, límites de regex; anotar los límites conocidos en el README (FR-016)
- [X] T057 [P] `ruff` y cobertura (`pytest --cov`) limpios; revisar que `pytest` no necesite red
- [X] T058 Verificar el quickstart en un clon limpio (entorno virtual nuevo, sin red) y registrar los resultados reales en el README
- [ ] T059 [P] Video y GIF de la demostración con un estudio de video (storyboard propio; grabación de la terminal y del reporte HTML) — opcional
- [ ] T060 **Requiere tu aprobación explícita**: crear el repositorio público en GitHub, subir el código y agregarlo a los pines/README del perfil

---

## Dependencias y orden

- **Setup (F1)** → **Foundational (F2)** → historias.
- **US1** es el cimiento; **US2** depende de US1 (resultados para comparar). **US3, US4, US5** dependen de US1 (y de US2 para sus partes de compuerta); entre sí son independientes. **US6** depende de US1–US5. **Polish** al final.
- Dentro de cada historia: pruebas (deben fallar) → módulos → CLI → ejemplos/integración.
- `runner.py`, `cli.py`, `gate.py` y `baseline.py` se tocan en varias historias: esas tareas **no son paralelas entre sí**.

## Ejemplos de paralelismo

```text
F2:  T008 + T009 en paralelo con T012
US1: T013, T014, T015 (pruebas) en paralelo → T018, T019, T020 (adaptadores) en paralelo
US2: T026, T027, T028 (pruebas) en paralelo
US4: T040 + T041 en paralelo
US6: T048, T050, T052 en paralelo
```

## Estrategia

1. **MVP = F1 + F2 + US1 + US2** (≈ 2–3 días): casos, ejecución, línea base y compuerta con la regresión demostrada.
2. Luego US5 (honestidad, la diferenciadora), US3 (repeticiones) y US4 (reporte).
3. Cierre: US6, mutaciones y cifras, verificación en clon limpio, y solo con tu OK, publicar.

**Total**: 60 tareas — Setup 5 · Foundational 7 · US1 13 · US2 9 · US3 4 · US4 4 · US5 5 · US6 6 · Polish 7.
