---
title: Primer run del CD de backend en main — imágenes públicas en GHCR y digests fijados en infra
captured-from: conversation
captured-on: 2026-12-08
participants: [author, claude]
---

## Context
Se mergearon `sidehq/infra` #6 (fuera `ghcr-credentials`), #7 (Component de la imagen) y `sidehq/app` #47 (build, push y `bump_infra`). Este es el resultado del primer run real en `main`.

## Key conclusions
- **El run `48171710654` de Backend CI pasó entero** sobre `2684b7b`, el merge del #47. Corrieron `changes`, los 8 jobs de lint y tests, `ci-ok`, los 4 `build_push` y `bump_infra`.
- **El bot hizo commit en `infra`:** `dad78a8 bump(services): analytics catalog properties users a app@2684b7b`, de `sidehq-bot[bot]`, con el trailer `App-Commit: 2684b7bcc75aadd47431ae14f39068994b344fd3`. El token de la App con `INFRA_BOT_CLIENT_ID` e `INFRA_BOT_PRIVATE_KEY` (ambos a nivel org) funciona.
- **Los digests coinciden con GHCR:** en los 4 servicios, el digest fijado en `services/<ms>/image/kustomization.yaml` es el del tag `2684b7b…` en `ghcr.io/sidehq/<ms>-service`.
- **Las imágenes son públicas:** un pull anónimo del manifest responde 200 en los 4, sin pasos manuales en GHCR. Esto confirma que el paquete hereda la visibilidad del repo.
- **La variable de org `INFRA_BOT_APP_ID` ya no la usa ningún workflow.**
- **Los secretos de org se pueden ver con el scope `repo`:** `gh api repos/<owner>/<repo>/actions/organization-secrets` (y `organization-variables`) lista los que el repo puede usar. `orgs/<org>/actions/...` sí pide `admin:org`.

## Next steps
- Si `shared-ghcr-credentials` se creó a mano en Secret Manager, borrarlo.
- Opcional: borrar la variable de org `INFRA_BOT_APP_ID`.
