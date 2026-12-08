---
title: CI de backend — run manual que reconstruye los 4 servicios, y fuera ghcr-credentials de infra
captured-from: conversation
captured-on: 2026-12-08
participants: [author, claude]
---

## Context
Al revisar qué le falta al CI de imágenes además de `bump_infra`, apareció que no hay forma de recuperar un servicio que quedó sin imagen. Además, con las imágenes públicas, el pull secret de `infra` ya no hace falta.

## Key conclusions
- **Hueco de recuperación.** En `main`, `changes` solo compara contra el commit anterior. Si el build de un servicio falla y el merge siguiente no lo toca, ese servicio se queda sin imagen nueva y nadie lo vuelve a construir. Re-run desde la UI solo sirve si el error fue pasajero y el run sigue disponible.
- **`workflow_dispatch` en `backend-ci.yml`.** En un run manual, `changes` no corre `paths-filter` y devuelve los 4 servicios. Sirve también para el arranque inicial y para reconstruir todo cuando cambia la imagen base.
- **`build_push` se gatea por `github.ref == 'refs/heads/main'`** en lugar de por el evento. Cubre push y run manual. En un PR el ref es `refs/pull/<n>/merge`, así que queda *skipped*. Un run manual desde otra rama corre lint y tests pero no publica.
- **Fuera `ghcr-credentials` de `templates/microservice/`.** Se borra el ExternalSecret y el `imagePullSecrets` del Deployment y del Job. Los 4 overlays se renderizan con kustomize v5.7.1 sin referencias al pull secret.
- **Forma de `bump_infra` acordada:** espera a que termine toda la matriz de `build_push`, junta lo que dejó cada servicio y cambia los digests en `infra` en un solo commit atómico. Necesita concurrency propia y controlada: hoy dos merges seguidos corren en paralelo (concurrency por `run_id`), y si el anterior termina después, fijaría un digest viejo.

## Open questions
- Cómo se escribe el digest en los `kustomization.yaml` de `infra`: lo define el autor.
- La validación del frontend, que quedó para el 2026-12-06, sigue pendiente.

## Next steps
- Mergear el PR de `infra`, esperar a que Argo sincronice y después borrar `shared-ghcr-credentials` de Secret Manager. No está en Terraform: se creó a mano.
- Implementar `bump_infra` con su concurrency.
