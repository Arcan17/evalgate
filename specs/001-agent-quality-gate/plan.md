# Implementation Plan: EvalGate — compuerta de calidad para agentes de IA

**Branch**: `001-agent-quality-gate` | **Date**: 2026-11-26 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-agent-quality-gate/spec.md`

## Summary

Paquete Python con CLI `evalgate` que carga casos declarativos (YAML), los ejecuta contra un agente mediante un adaptador fino (función Python, HTTP o comando), aplica verificaciones **deterministas**, compara con una **línea base versionada** y hace fallar el CI si hay regresión. Tres resultados de corrida con códigos de salida distintos (aprobada / reprobada / **no medida**). Reporte Markdown + HTML autocontenido. Incluye agentes de ejemplo ficticios, una regresión provocada documentada, una acción de GitHub y un arnés de mutaciones propio. Decisiones y alternativas en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.11+ (probado en 3.11 y 3.12)

**Primary Dependencies**: `PyYAML` (lectura de casos, con marcas de línea) y `jsonschema` (verificación de forma). Todo lo demás es biblioteca estándar (`argparse`, `urllib`, `subprocess`, `statistics`, `hashlib`, `html`). Sin SDKs de modelos.

**Storage**: archivos — casos `*.yaml`, línea base `evalgate-baseline.json`, resultados `evalgate-results.json`, reportes `.md` / `.html`. Sin base de datos.

**Testing**: `pytest` (unitarias, contrato, integración con agentes de ejemplo) + arnés propio de mutaciones (`qa/mutations.py`) + verificación de cifras del README (`qa/check_figures.py`).

**Target Platform**: Linux/macOS, terminal y GitHub Actions; sin red.

**Project Type**: biblioteca + CLI (proyecto único).

**Performance Goals**: 20 casos × 1 repetición con el agente determinista en < 2 s; 500 casos × 3 repeticiones en < 30 s (sin contar el agente).

**Constraints**: determinista, sin acceso a internet en pruebas y CI (loopback permitido; solo instalar dependencias usa red); sin claves ni datos reales; HTML sin recursos externos y con todo texto del agente escapado; patrones regex acotados (largo máximo de patrón y de texto, rechazo de cuantificadores anidados); un caso con tiempo agotado no cuelga la corrida (tiempo por caso configurable, 30 s por defecto); el adaptador `python` corre en un hilo con tiempo límite (el hilo huérfano no se puede matar: límite conocido y documentado; para aislamiento total, usar `command`).

**Scale/Scope**: ≈ 2 000 líneas de código + ≈ 25 casos de ejemplo; v1 de ≈ 1 semana.

## Constitution Check

*GATE: debe pasar antes de la investigación y re-evaluarse tras el diseño.*

| Principio | Cumplimiento en el diseño |
|---|---|
| I. Primero lo determinista | Agente de ejemplo determinista con costo/latencia simulados y reproducibles; CI sin internet ni modelos; Ollama opcional y rotulado |
| II. Nunca una medición falsa | Estado `not_measured` + código de salida 3; no escribe resultados ni línea base; `check_figures.py` verifica cada cifra |
| III. El juez es el último recurso | Verificaciones deterministas por defecto; juez opt-in, veredictos con `source: judge`, fuera de la compuerta por defecto |
| IV. Regresión como contrato | Línea base versionada con huella por caso; `gate` compara; `baseline update` explícito |
| V. Pequeño y reutilizable | 2 dependencias; 3 adaptadores finos; casos en YAML |
| VI. Seguro por defecto | Sin secretos; HTML escapado; el adaptador de comando no usa shell; datos ficticios |
| VII. Evidencia | Pruebas + mutaciones + regresión documentada + cifras verificadas |

**Resultado: PASA**, sin violaciones (Complexity Tracking vacío). Re-evaluado tras el diseño de Fase 1: sigue pasando.

## Project Structure

### Documentation (this feature)

```text
specs/001-agent-quality-gate/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── case-format.md        # formato YAML de casos y expectativas
│   ├── agent-protocol.md     # lo que un agente devuelve + 3 adaptadores
│   ├── cli.md                # órdenes, opciones y códigos de salida
│   └── results-baseline.md   # JSON de resultados y de línea base
└── tasks.md                  # (lo crea /speckit-tasks)
```

### Source Code (repository root)

```text
src/evalgate/
├── __init__.py
├── errors.py            # excepciones tipadas (CaseError, AdapterError, ...)
├── config.py            # evalgate.yaml (agente, umbrales): validación con archivo y línea
├── _yaml.py             # carga YAML con números de línea y claves duplicadas rechazadas
├── results.py           # (de)serialización JSON de los resultados
├── model.py             # dataclasses: Case, Expectation, RunResult, CaseResult, SuiteResult
├── cases.py             # carga YAML + validación con archivo/línea
├── regex_safety.py      # patrones acotados
├── checks.py            # expectativas deterministas -> veredicto + motivo
├── adapters/
│   ├── base.py          # protocolo Adapter y normalización de la salida del agente
│   ├── pyfunc.py        # "paquete.modulo:funcion"
│   ├── http.py          # POST JSON (urllib)
│   └── command.py       # stdin/stdout JSON, sin shell
├── runner.py            # repeticiones, tiempo límite, estado not_measured
├── baseline.py          # lectura/escritura/huella por caso/versión de formato
├── gate.py              # comparación y umbrales
├── judge.py             # interfaz Judge + OllamaJudge (opcional)
├── report/
│   ├── markdown.py
│   └── html.py          # plantilla interna, sin CDN, texto escapado
└── cli.py               # evalgate run | gate | baseline | report | validate

examples/
├── support_agent/       # agente determinista (+ interruptor de regresión)
├── ollama_agent/        # agente opcional con Ollama local
├── minimal/             # agente mínimo + config (< 30 líneas propias, SC-006)
├── cases/               # ≈ 25 casos YAML (con críticos y etiquetas)
├── evalgate.yaml        # configuración (agente, umbrales)
└── evalgate-baseline.json

tests/
├── conftest.py          # bloquea sockets salientes salvo loopback (FR-014)
├── unit/                # config, cases, checks, regex_safety, baseline, gate, report, adapters
├── contract/            # formatos y códigos de salida documentados
└── integration/         # CLI de punta a punta, regresión provocada, no medido

qa/
├── mutations.py         # arnés de mutaciones
└── check_figures.py     # cifras del README vs fuente

docs/ (regression-demo.md, case-format.md)   .github/workflows/ci.yml   action.yml   pyproject.toml   README.md
```

**Structure Decision**: proyecto único de biblioteca + CLI (`src/` layout). Un módulo por responsabilidad, para que cada requisito (FR-001…FR-017) tenga un dueño claro y las mutaciones apunten a un archivo concreto.

## Mapa requisito → módulo

| Requisitos | Módulo |
|---|---|
| FR-001, 002, 003 | `cases.py`, `config.py`, `regex_safety.py`, `model.py` |
| FR-004 | `adapters/*` |
| FR-005, 006 | `runner.py`, `checks.py` |
| FR-007, 008, 009 | `baseline.py`, `gate.py` |
| FR-010 | `report/*` |
| FR-011 | `runner.py` (estado), `cli.py` (códigos) |
| FR-012 | `judge.py` |
| FR-013 | `examples/*`, `docs/regression-demo.md` |
| FR-014, 016 | diseño transversal + pruebas |
| FR-015 | `action.yml`, `.github/workflows/ci.yml` |
| FR-017 | `qa/check_figures.py` |

## Complexity Tracking

Sin violaciones de la constitución; no se requiere justificación.
