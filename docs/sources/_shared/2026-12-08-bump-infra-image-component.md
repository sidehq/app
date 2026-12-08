---
title: bump_infra — el digest en un Component propio por servicio, commit único con reintento y guarda contra retrocesos
captured-from: conversation
captured-on: 2026-12-08
participants: [author, claude]
---

## Context
Implementación de `bump_infra`, el paso que fija en `sidehq/infra` el digest de cada imagen que publica el CI de `app`. Al probar `kustomize edit set image` sobre un overlay apareció un problema de formato que cambió dónde vive el digest.

## Key conclusions
- **`kustomize edit` reescribe el archivo entero.** Sobre `services/users/kustomization.yaml` cambió unas 80 líneas (sangría de listas, orden de claves) para un cambio de una línea.
- **Decisión: la imagen va en su propio archivo.** `services/<ms>/image/kustomization.yaml` es un `Component` con solo el bloque `images:`, y el overlay lo incluye en `components` junto a `../../shared`. El bot solo edita ese archivo y el overlay queda para las personas. Con `kustomize build` v5.7.1, los 4 overlays generan exactamente lo mismo que antes. El ApplicationSet usa `services/*`, así que la subcarpeta `image/` no genera una app.
- **El template base no se toca:** `image: override-me` es solo el nombre que el `images:` reemplaza.
- **Digest por artefacto.** El reusable guarda `steps.build.outputs.digest` en un artefacto `digest-<service>` (retención de 1 día).
- **Un solo job `bump_infra`, sin matriz.** Corre después de `build_push`, incluso si falló un servicio, para fijar los que sí se construyeron. Junta los artefactos, saca un token de `sidehq-bot` con solo `contents: write` sobre `infra` y corre `.github/scripts/bump-infra.sh`.
- **El script:**
  - quita `-service` del nombre para hallar la carpeta;
  - corre `kustomize edit set image override-me=ghcr.io/sidehq/<service>@<digest>` con la imagen oficial de kustomize fijada por digest;
  - valida con `kustomize build` cada servicio que cambió;
  - hace un solo commit `bump(services): <ms…> a app@<sha corto>` con el trailer `App-Commit: <sha completo>`, directo a `main` de `infra`, que no tiene protección.
- **Sin grupo de concurrency.** Uno sin cancelar deja en cola solo el último run pendiente y cancela los del medio, y un servicio que solo tocó uno de esos se perdería. En su lugar:
  - **reintento:** si el push choca, vuelve a partir del `main` nuevo, hasta 5 intentos;
  - **guarda por servicio:** lee el `App-Commit` del último commit que tocó `services/<ms>/image/kustomization.yaml` y compara con la API de GitHub. Si el commit propio es anterior (`behind`), salta ese servicio. Un re-run viejo o un build lento no retrocede un digest.
- **La App se autentica con `client-id`:** `app-id` está deprecado en `actions/create-github-app-token` v3.
- **Probado en local** contra una copia de `infra` con digests falsos:
  - el primer bump escribe el commit con su trailer;
  - un commit más viejo salta;
  - repetir no hace nada;
  - un push rechazado reintenta y entra;
  - la guarda decide por servicio;
  - el asunto del commit nombra solo los servicios que cambiaron.

## Open questions
- No se pudo comprobar dónde están cargados la variable y el secreto de la App: a nivel repo salen vacíos y los de la org piden `admin:org`.
- Si `infra/main` gana un ruleset, la App necesita bypass.

## Next steps
- Crear la variable `INFRA_BOT_CLIENT_ID` en `sidehq/app`.
- Mergear primero el Component en `infra` y después el PR de `app`. El primer run real valida el token y el push.
