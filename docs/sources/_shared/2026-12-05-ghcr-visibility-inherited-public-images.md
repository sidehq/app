---
title: GHCR — el paquete hereda la visibilidad del repo y las imágenes van públicas
captured-from: conversation
captured-on: 2026-12-05
participants: [author, claude]
---

## Context
Corrige un punto de [2026-12-05-backend-image-push-ghcr.md](2026-12-05-backend-image-push-ghcr.md). Esa fuente dice que el primer push crea el paquete privado y que hay que pasarlo a público a mano. El autor señaló que, según la doc de GitHub, el paquete hereda la visibilidad, y la doc lo confirma.

## Key conclusions
- **Un paquete creado desde un workflow con `GITHUB_TOKEN` hereda la visibilidad y los permisos del repo donde corre el workflow** ([doc de GitHub](https://docs.github.com/en/packages/managing-github-packages-using-github-actions-workflows/publishing-and-installing-a-package-with-github-actions)). Solo el que se publica a mano empieza privado. Como `sidehq/app` es público, las imágenes salen públicas sin pasos manuales.
- **Decisión: imágenes públicas.** El pull secret `ghcr-credentials` de la base de `infra` y su secreto `shared-ghcr-credentials` sobran. Se sacan después, al ajustar los pods; ahí no hace falta ningún token.

## Open questions
- El punto del frontend de la fuente anterior queda para validarlo el 2026-12-06. El wiki ya registra un CD del front a Cloudflare Pages con `wrangler`, sin imagen.

## Next steps
- Quitar `ghcr-credentials` (ExternalSecret, `imagePullSecrets` y el secreto en Secret Manager) en `sidehq/infra`.
