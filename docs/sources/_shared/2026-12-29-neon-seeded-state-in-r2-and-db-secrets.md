---
title: Neon migrado y sembrado, state en R2 y secretos de base desde Terraform
captured-from: conversation
captured-on: 2026-12-29
participants: [author, claude]
---

## Context
Se crearon los projects definitivos de Neon y se corrieron a mano, contra Neon y R2 reales, los pasos que en el cluster hará Argo. En el camino aparecieron un formato de URL incompatible y un fallo del CI que no publicaba imágenes.

## Key conclusions
- **Neon:** los 5 projects existen en `aws-us-east-1`. Las migraciones de users, catalog, properties y analytics llegaron a head, y el seed cargó 14.001 cuentas, 1.202 barrios, 40.409 POIs y 18.233 propiedades. Se usaron los comandos, scripts y restricciones de los Jobs, en contenedores lanzados a mano.
- **State en R2:** `providers.tf` tiene el backend `s3` con las keys vacías. En local se completan con `terraform init -backend-config=r2.s3.tfbackend`, ignorado por git; en CI, con flags. Un bloque `backend` no acepta variables.
- **Credenciales del state:** un `profile` dentro del `.tfbackend` gana sobre las `AWS_*` del entorno; `AWS_PROFILE` no. El devcontainer ya trae `AWS_*` de analytics.
- **URLs de Neon:** el provider las entrega como `postgres://`, que SQLAlchemy 2 rechaza. Terraform las convierte a `postgresql://`.
- **Secretos de base:** Terraform escribe `<servicio>-db` para los 5 y ESO los une a `service-secrets`. No se crean a mano: si existen, el `apply` falla.
- **Mapbox:** nadie llama a `resolve-neighborhood`, el único endpoint que lee `MAPBOX_API_KEY`. Se eliminó `catalog-secrets`.
- **Secretos manuales (7):** `users-secrets`, `properties-secrets`, `analytics-secrets`, `keycloak-admin`, `shared-keycloak-clients`, `platform-r2-runtime` y `shared-r2-seeds`.
- **Buckets manuales:** seeds (`neon-seeds`), tfstate y el del modelo del AVM. Los de fotos y CSV siguen en Terraform.
- **CI:** desde que existe `shared_lib`, `build_push` se saltaba cuando ese job no corría, porque GitHub propaga el salto a los jobs que dependen de él. La imagen de `app` #62 no se publicó. Se corrige con `!cancelled()` y `needs.back-ci-ok.result == 'success'` (`app` #63).

## Open questions
- Los dumps se subieron y cargaron sin limpiar.
- El bucket público con la semilla del realm y el `realm.json` de producción no existen.
- El lock del state (`use_lockfile`) no se probó contra R2.
- Las NetworkPolicies solo limitan la entrada, no la salida.

## Next steps
- Elegir el nombre nuevo, comprar el dominio y conectarlo a Cloudflare y Resend.
- Cargar los secretos manuales y hacer el primer `apply` completo.
