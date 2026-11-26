<!--
SYNC IMPACT REPORT
Version change: (none) → 1.0.0 — ratificación inicial de la constitución de EvalGate.
Plantillas revisadas: spec/plan/tasks (el "Constitution Check" del plan usa estos principios).
-->
# Constitución de EvalGate

EvalGate es un arnés pequeño y reutilizable para **medir la calidad de agentes de IA y bloquear el CI cuando empeoran**. Es un proyecto de portafolio corto (≈1 semana) pensado para mostrar práctica real de *evals*, no una plataforma.

## Principios

### I. Primero lo determinista (NO NEGOCIABLE)
Toda prueba del propio EvalGate y todo caso de ejemplo en CI corre **sin llamadas a modelos de pago ni acceso a internet** (el loopback local está permitido; solo instalar dependencias usa red). Los modelos reales (p. ej. Ollama local) son opcionales y siempre se rotulan como tales; un resultado con modelo real nunca se mezcla con uno determinista sin decirlo.

### II. Nunca una medición falsa
Un resultado sin datos suficientes se informa como **«no medido»** (código de salida propio), jamás como éxito ni como número inventado. Cada cifra publicada (README, reportes, post) debe poder reproducirse con un comando y se verifica en CI contra su fuente.

### III. El juez es el último recurso
Se prefieren verificaciones **deterministas** (esquema, herramientas llamadas, valores exactos, propiedades de seguridad, expresiones regulares acotadas) sobre «LLM como juez». Si se usa un juez LLM, es opt-in, se etiqueta y se reporta su costo y su desacuerdo con las reglas.

### IV. Regresión como contrato
La unidad de valor es la **comparación contra una línea base versionada**: el CI falla si baja la tasa de aprobación, si aparece un caso crítico nuevo en rojo o si empeoran costo/latencia más allá de un umbral configurable. Mejorar la línea base es una decisión explícita y revisable en el diff.

### V. Pequeño, legible y reutilizable
Un paquete Python sin dependencias pesadas, casos declarativos (YAML), adaptadores finos para conectar *cualquier* agente (función Python, HTTP, comando). Si una característica no se explica en 2 líneas del README, no entra en la v1.

### VI. Seguro por defecto
Sin claves ni datos reales en el repositorio; los casos de ejemplo usan datos ficticios; ningún adaptador ejecuta nada fuera de lo declarado; los reportes no incluyen secretos ni rutas privadas.

### VII. Evidencia sobre afirmaciones
Se mide el propio arnés: pruebas, **mutaciones** (romper una propiedad de EvalGate y verificar que sus pruebas lo detectan) y un caso real documentado (una regresión provocada que el CI detecta). Lo que no está probado se declara como límite conocido.

## Restricciones técnicas
- Python ≥ 3.11, empaquetado con `pyproject.toml`; CLI `evalgate`.
- Formatos: casos en YAML, resultados en JSON, reporte en Markdown y HTML autocontenido (sin CDN).
- Código, README y mensajes públicos en **inglés** (audiencia internacional); los artefactos de Spec Kit pueden estar en español.
- CI en GitHub Actions: pruebas, mutaciones y la compuerta de EvalGate aplicada a sus propios ejemplos.

## Flujo de trabajo y compuertas de calidad
Spec Kit completo antes de implementar (specify → clarify → plan → tasks → analyze → implement). Cada PR trae pruebas; no se hace merge con CI rojo; no se hace commit ni push sin pedirlo el autor.

## Gobernanza
Esta constitución prevalece sobre otras prácticas del proyecto. Cambios: se documentan con versión y motivo.

**Versión**: 1.0.0 | **Ratificada**: 2026-11-26
