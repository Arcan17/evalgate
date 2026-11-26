# CLAUDE.md — EvalGate

Arnés pequeño para evaluar agentes de IA y bloquear el CI cuando empeoran. Proyecto de portafolio corto (~1 semana).

<!-- SPECKIT START -->
Plan vigente: `specs/001-agent-quality-gate/plan.md` (spec, research, data-model, contracts y quickstart en la misma carpeta). Constitución: `.specify/memory/constitution.md`.
<!-- SPECKIT END -->

## Reglas
- Flujo Spec Kit completo antes de implementar; no implementar sin `tasks.md` y sin revisión del autor.
- Todo determinista y offline en CI: sin modelos de pago, sin red, sin claves.
- «No medido» (exit 3) nunca se presenta como éxito; toda cifra publicada se verifica contra su fuente.
- Código, README y mensajes públicos en inglés; artefactos de Spec Kit en español.
- No hacer commit ni push sin que el autor lo pida.
