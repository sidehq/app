---
title: ADR-0006 — Librería interna compartida para clientes de infra (Redis/MinIO)
status: stable
last-verified: 2026-12-28
owners: [_shared]
related:
  - "[[architecture]]"
  - "[[open-items]]"
  - "[[adr-cache-optional-layer]]"
  - "[[catalog-service-architecture]]"
  - "[[properties-service-architecture]]"
  - "[[users-service-architecture]]"
  - "[[backend-logging]]"
sources: [../../../sources/_shared/2026-12-14-backend-structured-logging.md, ../../../sources/_shared/2026-12-28-shared-lib-rollout-and-admin-search.md]
decision-date: 2026-06-12
decision-status: accepted
---

## TL;DR

Los clientes de infraestructura (Redis, MinIO, y a futuro otros como el dep de auth JWT/cookie) se centralizan en un paquete interno del monorepo (`backend/shared/_lib/`) instalado por path con uv. Los **ports se quedan en cada servicio** (el contrato pertenece al consumidor); lo compartido es solo el adapter/cliente y las excepciones base. Regla dura de scope: **solo infra, nunca lógica ni schemas de dominio**. Implementado el 2026-12-28: logging, errores base, Redis, storage y auth.

## Contexto

Cada microservicio copia su propio stack de cache y storage:

- **Redis** por triplicado en catalog, properties y users: `integrations/cache/redis/cache.py` + `services/shared/adapters/redis_cache_adapter.py` + `services/shared/ports/cache.py` + `core/exceptions/cache.py`.
- **MinIO** por duplicado en properties y users: `integrations/storage/minio/storage.py` + adapter + port + exceptions.

Las copias **ya divergieron** (verificado 2026-06-12, ningún hash coincide entre servicios): el port de cache de users tiene los 7 métodos base, catalog agrega `set_nx`, properties agrega `mget`/`mget_json`/`mset`/`mset_json` y `delete` multi-key. En storage la divergencia es funcional: properties expone presigned PUT URLs y users hace `upload_file` server-side. Un bugfix o mejora en una copia no se propaga a las demás salvo copy-paste manual.

La objeción clásica a shared libs en microservicios (acoplan equipos, rompen deployabilidad independiente) asume N equipos con ciclos de release propios. Aquí hay un solo dev en un monorepo con commits atómicos: actualizar la lib y los N servicios en el mismo commit es un solo diff, no coordinación entre equipos.

## Decisión

Crear un paquete interno `backend/_lib/` (nombre del package a definir al implementar) que centraliza:

1. **Cliente Redis** — superset de métodos de las tres copias actuales (base + `set_nx` + familia `mget`/`mset` + `delete` multi-key).
2. **Cliente MinIO** — expone **ambas** estrategias (presigned PUT URLs y `upload_file` server-side); la divergencia actual no es accidental, son dos operaciones legítimas y cada servicio usa la suya.
3. **Excepciones base** de cache y storage.

Mecanismo de instalación: **uv workspace** (dependencia por path dentro del monorepo) — es el feature de uv diseñado para esto y evita publicar a un registry.

Reglas que sostienen la decisión:

- **Los ports se quedan en cada servicio.** El contrato le pertenece al consumidor (hexagonal): que users declare un port de 7 métodos aunque la lib ofrezca 12 es correcto — consume lo que necesita. Lo que se centraliza es el adapter/cliente, no el contrato del dominio.
- **Scope infra-only (regla dura).** Cache, storage, y candidatos futuros del mismo tipo (auth dep JWT/cookie, logging estructurado). Nunca schemas, entidades ni lógica de dominio "porque dos servicios la usan" — ahí muere la arquitectura.
- La lib respeta [[adr-cache-optional-layer]]: el cliente Redis centralizado mantiene la semántica de degradación silenciosa.

## Alternativas consideradas

- **Dejar las copias y sincronizar a mano** — es el statu quo; el drift ya demostró que la sincronización manual no ocurre.
- **Template/scaffolding sync (copier, cookiecutter)** — sincroniza archivos pero cada servicio sigue siendo dueño de su copia; los conflictos de merge en archivos divergidos son peores que un import.
- **Publicar a un registry privado (PyPI interno)** — versionado independiente formal, pero agrega infraestructura (registry, releases, bump de versiones) que un dev solo no amortiza; uv workspace da lo mismo sin ceremonia.
- **Mover también los ports a la lib** — menos duplicación aparente, pero acopla los contratos de dominio de N servicios a una definición central; rompe el principio de que el port pertenece al consumidor.

## Consecuencias

- **Positivo**: un bugfix en el cliente Redis/MinIO llega a todos los servicios en el mismo commit.
- **Positivo**: el superset de métodos queda disponible para todos (p. ej. catalog gana `mget_json` sin copy-paste).
- **Negativo / coste principal**: los **Dockerfiles** deben ajustarse — hoy cada servicio construye con su carpeta como build context; una dependencia por path obliga a subir el contexto a `backend/` (o configurar uv workspace en el build). Es el ~80 % del esfuerzo del refactor; el código de la lib es trivial.
- **Negativo**: un cambio breaking en la lib obliga a actualizar N servicios en lockstep (aceptable con un solo dev y commits atómicos; re-evaluar si el equipo crece).
- **A futuro**: candidatos de segunda ola — auth dep (JWT/cookie), logging estructurado JSON ([[open-items]] § Observabilidad), correlation_id middleware.

**Update 2026-12-14:** el logging estructurado se hizo antes que `_lib`, así que `core/logging/` y `api/middleware/request_logging.py` están copiados byte a byte en los 4 servicios ([[backend-logging]]). SonarCloud los excluye de la detección de duplicados (`.sonarcloud.properties`). Pasan a `_lib` cuando exista.

**Update 2026-12-28 — implementado para el logging.** El paquete se llama `backend-common`, vive en `backend/shared/_lib/` y trae `logging/` y `middleware/request_logging.py`. Lo que cambió respecto a la decisión original:

- **Dependencia por path, no uv workspace.** Un workspace deja un solo `uv.lock` para los 4 servicios y los obliga a compartir versiones; hoy difieren (starlette va de 0.50 a 1.0). Por path, cada servicio conserva su lock.
- **Docker:** el contexto pasó a `backend/`. La imagen instala las dependencias de terceros con `--no-build` (solo wheels, sin ejecutar scripts de instalación) y después construye e instala el wheel de la lib.
- **`BaseError` y Redis (mismo día).** `RedisCache` recibe la URL por constructor y tiene los métodos del `CachePort` de cada servicio, así que los tres `RedisCacheAdapter`, que solo reenviaban llamadas, se borraron. Cada servicio conserva su port.
- **Storage (mismo día).** `S3Storage` reúne upload, presign y lectura. Recibe las credenciales por constructor, porque cada servicio usa variables distintas; los dos `MinioStorageAdapter` se borraron. Un fallo de lectura ahora es `STORAGE_READ_FAILED`: antes salía como `STORAGE_PRESIGN_FAILED`.
- **Auth (mismo día).** `JwtAuth` y un solo `Principal`, sin `scope`, que nadie leía. Un JWKS caído pasa a ser 503 en los 4: catalog, properties y analytics respondían 401. Ver [[adr-auth-keycloak-jwt]].
- **Kafka queda fuera:** solo lo usa analytics.
- **Coste de `--no-build`:** una dependencia que no publique wheel rompe el build de la imagen. El CI de los PRs no construye imágenes, así que se ve recién en `main`.
- **Scaffold:** `create_ms.sh` genera servicios que ya usan la lib. Con un `BaseError` propio, su handler no atraparía los errores de `backend_common`.

## Claims

- `RedisCache` cumple los tres `CachePort`, que difieren entre servicios a propósito ([catalog ports/cache.py](backend/catalog-service/src/app/services/shared/ports/cache.py), [properties ports/cache.py](backend/properties-service/src/app/services/shared/ports/cache.py), [users ports/cache.py](backend/users-service/src/app/services/shared/ports/cache.py)).
- `S3Storage` cumple los dos `StoragePort`, que son distintos a propósito: presigned PUT URLs vs `upload_file` server-side ([properties ports/storage.py](backend/properties-service/src/app/services/shared/ports/storage.py), [users ports/storage.py](backend/users-service/src/app/services/shared/ports/storage.py)).
- Los 4 servicios declaran `backend-common` como dependencia por path a `backend/shared/_lib` ([users pyproject.toml:25](backend/users-service/pyproject.toml#L25)).
- Los Dockerfiles copian `shared/_lib` e instalan su wheel aparte de las dependencias de terceros, que van con `--no-build` ([users Dockerfile:13](backend/users-service/Dockerfile#L13)).
- `create_ms.sh` genera un handler que importa `BaseError` de `backend_common` ([create_ms.sh](backend/scripts/create_ms.sh)).
- analytics-service no tiene stack de cache Redis propio al 2026-06-12 — será consumidor directo de la lib cuando lo necesite.
