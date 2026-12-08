---
title: CI de backend — build y push de imágenes a GHCR al mergear a main, y la GitHub App para escribir en infra
captured-from: conversation
captured-on: 2026-12-05
participants: [author, claude]
---

## Context
Siguiente paso del CD de ADR-0016: el CI de `sidehq/app` tiene que publicar las imágenes de los 4 servicios para que `sidehq/infra` las fije por digest. Se revisó primero que las imágenes públicas no lleven secretos y después se armó el push sobre el CI de backend que ya existía.

## Key conclusions
- **Las imágenes del backend no llevan secretos.** Los Dockerfiles solo copian `pyproject.toml`, `uv.lock` y `src/`. Los `settings.py` tienen default vacío en URLs y credenciales, y no hay `ARG` ni `ENV` sensibles. Los secretos llegan en runtime por ESO con `envFrom`. Quien tenga `kubectl exec` al pod sí los ve: eso lo protege RBAC, no la imagen.
- **Regla para el CI:** nunca pasar secretos como `--build-arg` ni como `ENV`, porque quedan en `docker history`.
- **Imágenes públicas en GHCR.** El repo ya es público, así que una imagen privada no oculta nada. La org está en el plan free: las privadas tienen 500 MB de almacenamiento y 1 GB de transferencia al mes, y cada pull desde GKE cuenta. El primer push crea el paquete como privado; se pasa a público a mano, una vez por paquete, y no se puede revertir.
- **Push con `GITHUB_TOKEN`, sin PAT.** El permiso `packages: write` se da solo en el job que llama al build. El workflow reutilizable declara lo mismo, porque el llamado no puede pedir más que el que llama.
- **Workflow reutilizable `_backend-build-push-image.yml`.** Recibe `service`. Hace checkout, login, buildx, `metadata-action` y `build-push-action` con `context: backend/<service>`, solo `linux/amd64` (los nodos `e2-standard-2` son x86) y caché `gha` separada por servicio. Publica `ghcr.io/sidehq/<service>:<sha completo>` con los labels OCI. La org va fija en el archivo; solo el servicio es input.
- **`backend-ci.yml` también corre en `push` a `main`.** Un merge genera ese evento aunque los pushes directos estén bloqueados. El job `build_push` (matriz por servicio) depende de `ci-ok` y tiene `if: github.event_name == 'push'`, así que en los PRs no se construye nada. No se usa `pull_request: closed`: con rebase-merge, su `github.sha` no corresponde a ningún commit de `main`.
- **Concurrency por `run_id` en `main`.** Si las ejecuciones de `main` compartieran grupo, una cancelada dejaría su commit sin imagen, y el siguiente push solo compara contra su commit anterior. En los PRs sigue por número de PR.
- **En push, `changes` necesita checkout.** `paths-filter` lee el diff por API en los PRs, pero en push necesita el repo.
- **GitHub App `sidehq-bot` para escribir en `sidehq/infra`.** `GITHUB_TOKEN` no sirve entre repos. Se eligió una App en lugar de un PAT o una deploy key: pertenece a la org y su token dura una hora. Tiene `contents: write` y `metadata: read`, sin webhook, y está instalada solo en `sidehq/infra`. Los permisos de una App no se pueden editar por API, solo desde la UI, y la instalación tiene que aceptar el cambio.
- **El bump va por digest y en un solo job.** Cada job de la matriz sube su digest como artefacto. Un único `bump_infra` los junta y hace un solo commit en `infra`. Si cada servicio hiciera su commit desde la matriz, los pushes concurrentes chocarían con non-fast-forward.

## Open questions
- **El frontend no entra en este esquema.** Vue CLI escribe los `VUE_APP_*` en el bundle al compilar. La key de Maps, que de todos modos es pública, se protege con restricción por referrer y por API en GCP. Para las URLs por entorno falta decidir entre una imagen por entorno o un `config.js` en runtime. Además, el Dockerfile del front levanta el servidor de desarrollo.
- Sacar `ghcr-credentials` de gitops, que sobra con imágenes públicas.
- Los Dockerfiles usan `ghcr.io/astral-sh/uv:latest` sin fijar versión y corren como root.

## Next steps
- Implementar `bump_infra` y el artefacto del digest. Por ahora `backend-ci.yml` solo deja un TODO.
- Después del primer merge, pasar los 4 paquetes a públicos en GHCR.
