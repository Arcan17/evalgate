# Feature Specification: EvalGate — compuerta de calidad para agentes de IA

**Feature Branch**: `001-agent-quality-gate`

**Created**: 2026-11-26

**Status**: Draft

**Input**: User description: "EvalGate: un arnés pequeño y reutilizable para medir la calidad de agentes de IA y bloquear el CI cuando empeoran (casos declarativos, adaptadores, repeticiones, línea base y compuerta de regresión, reporte, honestidad «no medido», juez LLM opcional, agentes de ejemplo y regresión provocada documentada)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Evaluar un agente con casos declarativos (Priority: P1)

Una desarrolladora tiene un agente (que responde y usa herramientas). Escribe casos de prueba en archivos legibles: una entrada y lo que espera (respuesta exacta o patrón acotado, forma de la respuesta, herramientas que **deben** o **no deben** llamarse, límites de pasos, costo y tiempo, etiquetas y si el caso es crítico). Ejecuta una sola orden y obtiene, por caso, aprobado o reprobado **con el motivo concreto**, más un resumen global.

**Why this priority**: Es el núcleo: sin casos y veredictos claros no hay nada que comparar. Por sí sola ya entrega valor (medir un agente) y es la demostración mínima del proyecto.

**Independent Test**: Con el agente de soporte de ejemplo y su conjunto de casos, ejecutar la evaluación y verificar que cada caso muestra su veredicto y motivo, y que el resumen coincide con la suma de casos.

**Acceptance Scenarios**:

1. **Given** un conjunto de casos válido y un agente conectado, **When** se ejecuta la evaluación, **Then** cada caso reporta aprobado/reprobado con el motivo de cada expectativa fallida y el resumen indica la tasa de aprobación.
2. **Given** un caso que exige no llamar a una herramienta prohibida, **When** el agente la llama, **Then** el caso reprueba y el motivo nombra la herramienta y el paso.
3. **Given** un caso mal escrito (campo desconocido, expectativa contradictoria), **When** se carga el conjunto, **Then** se informa el error con archivo y línea **antes** de ejecutar nada.

---

### User Story 2 - Compuerta de regresión contra una línea base (Priority: P1)

Un equipo quiere que su integración continua falle si el agente empeora. Guarda una **línea base** versionada con los resultados aceptados. En cada cambio, la evaluación se compara con ella y la compuerta **falla** si baja la tasa de aprobación, si un caso crítico pasa a rojo o si costo o latencia empeoran más de un umbral configurable. Actualizar la línea base es una acción **explícita** y visible en la revisión del cambio.

**Why this priority**: Es la razón de ser del proyecto («bloquear el CI cuando empeoran»). Junto con la historia 1 forma el MVP vendible.

**Independent Test**: Provocar una regresión conocida en el agente de ejemplo y comprobar que la compuerta falla con un motivo claro; revertirla y comprobar que pasa.

**Acceptance Scenarios**:

1. **Given** una línea base aceptada, **When** un cambio hace reprobar un caso crítico, **Then** la compuerta falla y nombra el caso y el cambio de estado.
2. **Given** una línea base aceptada, **When** la tasa de aprobación baja más del umbral, **Then** la compuerta falla indicando valor anterior, valor nuevo y umbral.
3. **Given** que los resultados mejoran, **When** se ejecuta la compuerta, **Then** pasa y sugiere (sin hacerlo) actualizar la línea base.
4. **Given** una línea base ausente, **When** se ejecuta la compuerta, **Then** informa que no hay con qué comparar y no la crea sola.

---

### User Story 3 - Agentes no deterministas: repeticiones y consistencia (Priority: P2)

Un agente con modelo real no responde igual dos veces. La desarrolladora configura **N repeticiones** por caso y obtiene la **tasa de aprobación** y la **consistencia** (qué tan seguido coincide el veredicto: max(k, N−k)/N), no un único intento afortunado.

**Why this priority**: Es lo que distingue una evaluación seria de un ejemplo de juguete, pero el MVP funciona sin ella.

**Independent Test**: Con un agente de ejemplo que falla de forma controlada una de cada N veces, verificar que el caso se reporta con su tasa y que la compuerta usa esa tasa.

**Acceptance Scenarios**:

1. **Given** un caso con N repeticiones, **When** el agente aprueba k de N, **Then** el reporte muestra k/N y marca el caso como inestable si no es 0 ni N.
2. **Given** un caso crítico, **When** no aprueba en todas las repeticiones, **Then** la compuerta lo trata como reprobado.

---

### User Story 4 - Reporte legible y comparable (Priority: P2)

Quien revisa un cambio abre un reporte (texto y página única autocontenida) con resultados por caso, la comparación con la línea base (qué mejoró, qué empeoró) y el desglose por etiqueta.

**Why this priority**: Convierte los números en una decisión de revisión y es lo que se muestra en una demostración.

**Independent Test**: Generar el reporte tras la regresión provocada y verificar que muestra el caso que empeoró, el motivo y el desglose por etiqueta, abriéndose sin conexión a internet.

**Acceptance Scenarios**:

1. **Given** resultados y línea base, **When** se genera el reporte, **Then** lista casos nuevos, empeorados y mejorados, y el desglose por etiqueta.
2. **Given** que el reporte se abre sin internet, **When** se muestra, **Then** no depende de recursos externos.

---

### User Story 5 - Honestidad: «no medido» y juez opcional (Priority: P2)

Si una corrida no obtuvo datos suficientes (p. ej. el modelo nunca respondió, el agente no arrancó), EvalGate lo informa como **«no medido»** con un código de salida propio, distinto de éxito y de fallo, y **nunca** escribe un resultado que parezca una medición. Un «juez» basado en modelo puede usarse solo si se pide expresamente; sus veredictos se etiquetan como tales y nunca son el comportamiento por defecto.

**Why this priority**: Es el principio de diseño que da credibilidad al proyecto (viene de un error real: una corrida con 0 llamadas exitosas presentada como medición).

**Independent Test**: Apuntar a un agente que nunca responde y comprobar el código de salida «no medido», el motivo y que no se escribió ni actualizó línea base ni informe de resultados.

**Acceptance Scenarios**:

1. **Given** un agente que nunca devuelve respuesta, **When** se evalúa, **Then** el resultado es «no medido» con motivo y salida distinta de éxito y de fallo.
2. **Given** resultados «no medidos», **When** se intenta actualizar la línea base, **Then** se rechaza.
3. **Given** que no se pidió juez, **When** se evalúa, **Then** ningún veredicto proviene de un modelo.

---

### User Story 6 - Ejemplos reales y regresión documentada (Priority: P3)

Un visitante del repositorio puede clonar, ejecutar los ejemplos sin instalar nada más ni usar internet y ver: un agente de soporte ficticio determinista con casos reales, un agente opcional con modelo local, y **una regresión provocada** (qué se rompió, cómo la detecta la compuerta, cómo se ve en el reporte).

**Why this priority**: Es la prueba de que funciona y el material del portafolio; depende de las historias anteriores.

**Independent Test**: En un entorno limpio y sin red, ejecutar los ejemplos y reproducir la regresión documentada con un único comando por paso.

**Acceptance Scenarios**:

1. **Given** un clon limpio sin red, **When** se ejecuta el ejemplo determinista, **Then** pasa la compuerta con la línea base incluida.
2. **Given** la regresión documentada, **When** se aplica, **Then** la compuerta falla exactamente como describe la documentación.
3. **Given** que no hay modelo local, **When** se ejecuta el ejemplo opcional, **Then** se informa «no medido» (no falla ni miente).

---

### Edge Cases

- Caso con expectativas imposibles de cumplir a la vez (p. ej. exige y prohíbe la misma herramienta): se rechaza al cargar.
- Agente que se cuelga o excede el tiempo: el caso reprueba por tiempo; si **todos** los casos agotan el tiempo, la corrida es «no medida».
- Patrones de respuesta que podrían tardar sin límite: se acotan y un patrón inválido se informa al cargar.
- Resultados con costo o latencia ausentes: esas dimensiones se marcan «sin dato» y no se comparan ni se asumen cero.
- Línea base de otra versión de formato: se rechaza (código 2). Un caso cuya definición cambió desde la línea base: se marca «definición cambiada» y no se compara su estado hasta actualizar la línea base.
- Casos nuevos que no están en la línea base: se listan como nuevos y no bloquean salvo que sean críticos y reprueben.
- Datos sensibles en respuestas del agente: los reportes no deben exponer claves ni rutas privadas.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema MUST cargar casos desde archivos declarativos legibles y validar su forma antes de ejecutar, informando archivo y línea de cada error; la configuración (agente y umbrales) se valida con la misma regla.
- **FR-002**: Cada caso MUST poder declarar: entrada, expectativas de respuesta (exacta o patrón acotado), forma esperada de la respuesta, herramientas obligatorias y prohibidas, límites de pasos/costo/latencia, etiquetas y marca crítica.
- **FR-003**: El sistema MUST rechazar al cargar casos con expectativas contradictorias o patrones inválidos.
- **FR-004**: El sistema MUST conectar agentes mediante adaptadores finos de al menos tres tipos: función local, servicio por red y comando de terminal; el agente entrega respuesta y traza de herramientas (y opcionalmente costo/tokens); un agente que no responde dentro del tiempo límite se registra como tiempo agotado y no cuelga la corrida.
- **FR-005**: El sistema MUST ejecutar cada caso N veces (configurable, 1 por defecto) y reportar aprobaciones k/N y consistencia (por caso: max(k, N−k)/N; de la suite: fracción de casos con veredicto unánime).
- **FR-006**: El sistema MUST producir un veredicto por caso con el motivo de cada expectativa incumplida y un resumen global con tasa de aprobación, por etiqueta y por criticidad.
- **FR-007**: El sistema MUST guardar y leer una línea base versionada con formato identificable y compararla con la corrida actual.
- **FR-008**: La compuerta MUST fallar si baja la tasa de aprobación más allá de un umbral, si un caso crítico pasa a rojo, o si costo o latencia empeoran más allá de un umbral; los umbrales MUST ser configurables y tener valores por defecto documentados.
- **FR-009**: Actualizar la línea base MUST requerir una acción explícita y MUST rechazarse si la corrida es «no medida» o tiene casos sin resolver.
- **FR-010**: El sistema MUST generar un reporte en texto y en una página única autocontenida (sin recursos externos) con resultados por caso, comparación con la línea base y desglose por etiqueta.
- **FR-011**: El sistema MUST distinguir tres resultados de corrida con códigos de salida distintos: aprobada, reprobada (regresión o fallo) y «no medida» (un cuarto código, distinto, señala error de uso o de validación y no es un resultado de corrida); si el resultado a comparar es «no medido», la compuerta termina «no medida» sin comparar; nunca MUST presentar una corrida «no medida» como éxito ni escribir artefactos que parezcan una medición.
- **FR-012**: Un juez basado en modelo MUST ser opcional, activarse solo a pedido, y sus veredictos MUST etiquetarse como tales y reportarse aparte de los deterministas.
- **FR-013**: El sistema MUST incluir un agente de soporte ficticio determinista con casos reales y línea base, un agente opcional con modelo local, y una regresión provocada documentada que la compuerta detecta.
- **FR-014**: Todo lo necesario para ejecutar pruebas y ejemplos deterministas MUST funcionar sin acceso a internet (se permite el loopback local), sin claves y sin modelos de pago; solo la instalación de dependencias requiere red.
- **FR-015**: El sistema MUST ofrecer una forma de integrarse a un flujo de integración continua (una acción lista para usar y un ejemplo de flujo) que falle el trabajo según los códigos de salida.
- **FR-016**: Los reportes y resultados MUST NOT incluir secretos ni rutas privadas del equipo; los datos de ejemplo MUST ser ficticios; los resultados guardan, como máximo, una versión truncada (≤ 500 caracteres) de la salida del agente y existe una opción para no guardarla.
- **FR-017**: Cada cifra publicada en la documentación MUST poder reproducirse con un comando documentado, y una verificación automática MUST detectar discrepancias.

### Key Entities

- **Caso**: una entrada y un conjunto de expectativas, con etiquetas y criticidad.
- **Conjunto de casos**: colección versionada de casos para un agente.
- **Adaptador**: conexión que invoca al agente y devuelve respuesta, traza de herramientas y, si existen, costo y tiempo.
- **Corrida**: resultado de ejecutar un conjunto contra un agente (por caso: repeticiones, veredictos, motivos, medidas); estado global aprobada/reprobada/no medida.
- **Línea base**: corrida aceptada, con versión de formato y la huella de la definición de cada caso.
- **Umbral**: tolerancia configurable por dimensión (aprobación, costo, latencia).
- **Reporte**: vista legible de una corrida y su comparación con la línea base.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Una persona nueva clona el repositorio y obtiene su primera evaluación completa del agente de ejemplo, con las dependencias ya instaladas y sin acceso a internet durante la ejecución, en menos de 5 minutos siguiendo solo el README.
- **SC-002**: La regresión provocada documentada es detectada por la compuerta el 100 % de las veces, y revertirla devuelve el estado «aprobada».
- **SC-003**: Una corrida sin datos suficientes termina como «no medida» el 100 % de las veces y nunca modifica una línea base ni genera un resultado con apariencia de medición.
- **SC-004**: Un caso mal escrito se rechaza antes de ejecutar el 100 % de las veces, indicando archivo y línea.
- **SC-005**: El reporte se abre y se lee completo sin conexión a internet.
- **SC-006**: Conectar un agente nuevo y evaluar su primer caso requiere menos de 30 líneas de configuración propia.
- **SC-007**: Toda cifra del README coincide con su fuente reproducible (verificado en cada cambio).
- **SC-008**: La propia herramienta está respaldada por pruebas y por mutaciones (se rompe una propiedad de la herramienta y alguna prueba lo detecta); el porcentaje detectado se publica con su comando.

## Assumptions

- Público objetivo: ingenieras/os que ya tienen un agente y un CI en un repositorio de código; no es una plataforma ni un servicio.
- Es un proyecto de portafolio corto (≈1 semana); el alcance de la v1 es esta especificación, sin paneles web, sin base de datos ni servicios alojados.
- Los casos se escriben en archivos YAML y los resultados se guardan en JSON (formatos legibles y versionables); la herramienta se usa desde la terminal y desde un flujo de GitHub Actions.
- Los umbrales por defecto serán conservadores y documentados (se fijan en el plan técnico).
- El agente opcional con modelo local usa Ollama si está disponible; si no, se reporta «no medido».
- El «juez» con modelo queda fuera del camino por defecto y de CI; solo se documenta y se prueba con un modelo local simulado.
- Código, documentación pública y mensajes en inglés; los artefactos de Spec Kit en español.
- Los datos de los ejemplos son ficticios; no se manejan datos reales ni credenciales.
- Fuera de alcance: evaluación de imágenes/audio, métricas semánticas por embeddings, planificación de experimentos A/B, interfaz web.
