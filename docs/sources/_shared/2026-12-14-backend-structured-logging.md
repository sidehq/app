---
title: Logging estructurado en el backend — logger JSON común, una línea por request y logs de auditoría
captured-from: conversation
captured-on: 2026-12-14
participants: [author, claude]
---

## Context
Cada servicio logueaba distinto: catalog y analytics imprimían un string que se rompía con comillas y descartaban los `extra=`, y solo users tenía `request_id`. Se estandarizó el logger para seguir el flujo completo de una request y dejar los logs listos para recolectarlos (PR `app` #53). Es solo monitoreo: no cambia lógica.

## Key conclusions
- **Mismo código en los 4 servicios:** `core/logging/{context,formatter,logger}.py` y `api/middleware/request_logging.py`, idénticos byte a byte. ADR-0006 propone llevar el logging a `backend/_lib`, que todavía no existe.
- **Formato:** una línea JSON por log en stdout con `timestamp`, `severity`, `service`, `logger`, `message`, `request_id`, `user_id`, `exception` (traceback completo) y los `extra=` en primer nivel. `severity` es el campo que Cloud Logging y Loki leen como nivel. `LOG_LEVEL` fija el nivel (por defecto `INFO`).
- **`extra` plano:** se migraron los 56 `extra={"extra": {...}}`. Un test por servicio falla si alguno se anida otra vez o choca con un atributo de `LogRecord` o un campo del formatter.
- **Uvicorn** pasa por el mismo handler, y su access log queda apagado.
- **`request_completed`, una línea por request:** `method`, `route` (template), `path`, `status`, `duration_ms` y `user_id`. `INFO` por debajo de 400, `WARNING` en 4xx, `ERROR` en 5xx; `/v1/health` no se loguea.
- **`request_id`:** `X-Request-ID` se respeta si cumple `[A-Za-z0-9._-]{1,128}` y si no se genera uno; vuelve en la respuesta. properties lo reenvía a catalog y users.
- **`user_id`:** lo setea `get_current_principal`. La línea de acceso lo toma de `request.state.principal`, porque el endpoint corre en otra task.
- **Excepción no prevista:** el middleware loguea `unhandled_error` con traceback y responde un 500 JSON `INTERNAL_ERROR`. CORS se registra después y envuelve al logging, así que ese 500 lleva headers CORS.
- **Handlers:** `BaseError` va como `WARNING` si es 4xx y `ERROR` con traceback si es 5xx. Un 4xx deja dos líneas (`business_error` y `request_completed`) unidas por `request_id`. `CRITICAL` solo cuando muere el worker de Kafka de analytics.
- **Auditoría:** cada mutación loguea un `INFO` después del commit, con ids y sin PII (emails como `email_hash`), en los 4 servicios.
- **Los `except: pass` que no son de cache** ahora dejan un `WARNING`. Los de cache se dejaron porque el cliente de Redis ya loguea.
- **Validado:** ruff y tests unitarios en los 4 servicios; catalog con un uvicorn real.

## Open questions
- SonarCloud falla el quality gate de #53 por 80,4 % de duplicación en código nuevo (umbral 3 %), por las 4 copias. Opciones: excluir esos archivos de la detección de duplicados o crear `backend/_lib` ya.
- Qué colector usar: Cloud Logging de GKE (prendido por defecto) o Loki con Alloy junto al Grafana del cluster.

## Next steps
- Mover el logging a `backend/_lib` cuando exista (ADR-0006).
- Más adelante: métricas propias por servicio y trazas con OpenTelemetry (`trace_id` en lugar de `request_id`).
