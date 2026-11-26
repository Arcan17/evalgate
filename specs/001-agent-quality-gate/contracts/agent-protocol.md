# Contrato — agente y adaptadores

## Lo que el agente devuelve (JSON)
```json
{
  "response": "text or JSON value",
  "tool_calls": [{"name": "lookup_order", "args": {"id": "A-1001"}}],
  "steps": 3,
  "cost_usd": 0.0004,
  "latency_ms": 120,
  "tokens": {"input": 310, "output": 88}
}
```
Obligatorio: `response`. Todo lo demás es opcional; lo ausente se reporta «sin dato» (nunca 0).

## Adaptadores
| Tipo | Configuración (`evalgate.yaml`) | Invocación |
|---|---|---|
| `python` | `target: "paquete.modulo:funcion"` | `funcion(input) -> dict` en el mismo proceso, en un hilo con tiempo límite (`timeout_s`); un hilo que no termina se abandona (límite conocido) |
| `http` | `url: http://127.0.0.1:8000/run`, `timeout_s` | `POST` con `{"input": ...}`; respuesta JSON |
| `command` | `argv: ["python", "agent.py"]`, `timeout_s` | JSON por stdin → JSON por stdout; **sin shell**; código ≠ 0 = `error` |

## Fallos del adaptador
- Tiempo agotado → `timeout`; excepción/código ≠ 0/JSON inválido → `error` (con motivo, sin volcar variables de entorno).
- Si **ninguna** ejecución obtiene respuesta ⇒ la corrida es `not_measured` (código 3).
