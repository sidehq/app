---
title: Dockerfiles del backend — UID 10001 del securityContext y uvicorn directo del venv
captured-from: conversation
captured-on: 2026-12-13
participants: [author, claude]
---

## Context
Con el `securityContext` de la base de `infra` (`runAsNonRoot`, `runAsUser: 10001`, `readOnlyRootFilesystem`), los pods de los servicios no arrancaban: los Dockerfiles no tenían `USER` y `uv run` intenta sincronizar `.venv` al arrancar (PR `app` #51).

## Key conclusions
- **Mismo cambio en los 4 Dockerfiles:**
  - `USER 10001:10001`, numérico para que `runAsNonRoot` lo pueda verificar;
  - el CMD llama a `/app/.venv/bin/uvicorn` en vez de `uv run uvicorn`;
  - `uv` fijado en `0.13.10` en vez de `latest`.
- **El Job de migración no cambia:** ya llama a `/app/.venv/bin/alembic`.
- **Los Dockerfiles solo se usan para las imágenes de producción:** en dev los servicios corren en el devcontainer.
- **Probado sin cluster:** las 4 imágenes corren con `--user 10001:10001 --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges`. `alembic` responde y uvicorn carga la app; solo corta por la config que falta (JWKS en users, la URL de la base en el resto).

## Open questions
- Con un UID sin entrada en `/etc/passwd`, `HOME` es `/`, de solo lectura. Si analytics (MLflow o boto) escribe cache en `~`, va a fallar; el arreglo sería `HOME=/tmp` en su ConfigMap.
- `python:3.10-slim` no está fijado ni por versión de patch ni por digest.
