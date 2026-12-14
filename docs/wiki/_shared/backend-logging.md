---
title: Logging del backend
status: stable
last-verified: 2026-12-14
owners: [_shared]
related:
  - "[[architecture]]"
  - "[[adr-shared-infra-lib]]"
  - "[[open-items]]"
  - "[[gitops-repo]]"
sources: [../../sources/_shared/2026-12-14-backend-structured-logging.md]
---

# Logging del backend

## TL;DR

Los 4 servicios loguean igual: una línea JSON por evento en stdout, con `request_id` y `user_id` en cada línea. Filtrando por `request_id` sale el flujo completo de una request, también cuando properties llama a catalog o users. Esta página es el contrato para leer esos logs y para agregar logs nuevos.

## Dónde vive

El mismo código, copiado byte a byte en cada servicio, porque `backend/_lib` ([[adr-shared-infra-lib]]) todavía no existe:

- `core/logging/context.py`: los contextvars `request_id_ctx` y `user_id_ctx`.
- `core/logging/formatter.py`: `JsonLogFormatter`.
- `core/logging/logger.py`: `setup_logging(service=...)` y `get_logger`.
- `api/middleware/request_logging.py`: `request_id`, la línea por request y el catch-all.

Un cambio en uno de estos archivos se copia en los cuatro. SonarCloud los excluye de la detección de duplicados (`.sonarcloud.properties`).

## Formato

| Campo | Origen |
|---|---|
| `timestamp` | `record.created`, ISO 8601 en UTC |
| `severity` | el nivel; es el campo que Cloud Logging y Loki leen como nivel |
| `service` | `users-service`, `catalog-service`, `properties-service`, `analytics-service`, o `analytics-worker` para el consumer de Kafka |
| `logger`, `message` | el nombre del logger y el mensaje |
| `request_id`, `user_id` | los contextvars; `null` fuera de una request o sin sesión |
| `exception` | el traceback completo, con las causas encadenadas |
| cualquier `extra=` | en primer nivel |

- `LOG_LEVEL` fija el nivel; por defecto `INFO`.
- Los logs de uvicorn pasan por el mismo handler; su access log está apagado porque lo reemplaza `request_completed`.
- `extra=` va plano: `extra={"property_id": ...}`, nunca `extra={"extra": {...}}`. Una clave que choca con un atributo de `LogRecord` (`name`, `module`, `args`...) tira `KeyError` al loguear, y una que choca con un campo del formatter se descarta. `tests/unit/core/test_logging_extras.py` revisa las tres cosas en cada servicio.

## Una línea por request

El middleware escribe `request_completed` con `method`, `route` (el template, p. ej. `/v1/properties/{property_id}`), `path`, `status` y `duration_ms`.

- **Nivel por status:** `INFO` debajo de 400, `WARNING` en 4xx, `ERROR` en 5xx.
- **`/v1/health` no se loguea:** las probes del kubelet taparían el tráfico real.
- **`request_id`:** se respeta el `X-Request-ID` entrante si cumple `[A-Za-z0-9._-]{1,128}`; si no, se genera un UUID. Vuelve en el header de la respuesta, y CORS lo expone (`expose_headers`) para que el front pueda leerlo.
- **Entre servicios:** properties lo reenvía a catalog y users con `request_id_headers()`.
- **`user_id`:** lo setea `get_current_principal` en cada servicio. La línea de acceso lo toma de `request.state.principal`, porque el endpoint corre en otra task y el contextvar no vuelve al middleware.
- **Excepción no prevista:** se loguea `unhandled_error` con traceback y se responde `500 {"message": "Internal server error", "code": "INTERNAL_ERROR"}`. CORS se registra después del middleware y lo envuelve, así que ese 500 lleva headers CORS.

## Niveles

- **`BaseError`:** el handler loguea `business_error` con `error_code` y `http_status`; `WARNING` si es 4xx y `ERROR` con traceback si es 5xx. Un 4xx deja dos líneas, `business_error` y `request_completed`, unidas por el `request_id`.
- **`CRITICAL`:** solo cuando lo que falla deja al proceso inutilizable. Hoy, una vez: cuando muere el worker de Kafka de analytics.
- **Errores tragados:** un `except` que sigue de largo deja un `WARNING` con `exc_info`. Los de cache no, porque el cliente de Redis ya loguea cada fallo ([[adr-cache-optional-layer]]).

## Auditoría

Cada mutación loguea un `INFO` después del commit:

- El mensaje es un evento en `snake_case` y pasado: `property_created`, `account_deactivated`, `promotion_created`.
- Lleva ids en `extra=`. El actor sale solo en `user_id`.
- Nada de PII: ni emails, ni tokens, ni contraseñas. Un email va como `email_hash` (`core/logging/utils.py` en users).
- Las lecturas no loguean nada propio: alcanza con `request_completed`.

## Recolección

Con JSON en stdout no hace falta cambiar código para recolectar. Cloud Logging de GKE ya toma el stdout de los pods (el cluster no lo desactiva), y Loki con Alloy encajaría con el Grafana del cluster ([[gitops-repo]]). Falta elegir; ver [[open-items]].

## Claims

- `JsonLogFormatter` escribe `severity`, `service`, `request_id` y `user_id` en cada línea y aplana los `extra=` ([formatter.py:25](backend/users-service/src/app/core/logging/formatter.py#L25)).
- Una clave de `extra=` con el nombre de un campo del formatter se descarta ([formatter.py:13](backend/users-service/src/app/core/logging/formatter.py#L13)).
- `setup_logging` lee el nivel de `LOG_LEVEL`, con `INFO` por defecto ([logger.py:21](backend/users-service/src/app/core/logging/logger.py#L21)).
- El access log de uvicorn está apagado ([logger.py:26](backend/users-service/src/app/core/logging/logger.py#L26)).
- `X-Request-ID` se acepta solo si cumple `[A-Za-z0-9._-]{1,128}` ([request_logging.py:16](backend/users-service/src/app/api/middleware/request_logging.py#L16)).
- `/v1/health` no deja línea de acceso ([request_logging.py:18](backend/users-service/src/app/api/middleware/request_logging.py#L18)).
- Una excepción no prevista responde 500 con `code: INTERNAL_ERROR` ([request_logging.py:34](backend/users-service/src/app/api/middleware/request_logging.py#L34)).
- El nivel de `request_completed` sale del status ([request_logging.py:71](backend/users-service/src/app/api/middleware/request_logging.py#L71)).
- `get_current_principal` setea `user_id_ctx` ([auth.py:107](backend/users-service/src/app/api/deps/auth.py#L107)).
- properties reenvía `X-Request-ID` a catalog y users ([request_headers.py:4](backend/properties-service/src/app/integrations/request_headers.py#L4)).
- `add_request_logging` se registra antes que `CORSMiddleware` ([main.py:19](backend/users-service/src/app/main.py#L19)).
- CORS expone `X-Request-ID` al navegador ([main.py:29](backend/users-service/src/app/main.py#L29)).
- El handler de `BaseError` loguea `ERROR` en 5xx y `WARNING` en 4xx ([exception_handlers.py:77](backend/users-service/src/app/api/handlers/exception_handlers.py#L77)).
- El worker de Kafka de analytics loguea `CRITICAL` al morir ([runner.py:40](backend/analytics-service/src/app/workers/listing_created/runner.py#L40)).
