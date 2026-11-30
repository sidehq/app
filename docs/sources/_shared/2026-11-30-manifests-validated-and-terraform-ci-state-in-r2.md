---
title: Manifiestos validados con kustomize y kubeconform, y CI de Terraform con el state siempre en R2
captured-from: conversation
captured-on: 2026-11-30
participants: [author, claude]
---

## Context
Tras escribir la base de microservicios y `platform/` en `sidehq/infra` (ver `2026-11-30-k8s-manifests-base-platform-eso-identity.md`), se validaron los manifiestos con contenedores desechables y se definió cómo correrá Terraform desde GitHub Actions.

## Key conclusions
- **Render con `registry.k8s.io/kustomize/kustomize:v5.7.1`:**
  - la base `templates/microservice` construye;
  - un overlay de prueba de users (desechable, en el scratchpad) confirma los mecanismos:
    - el ConfigMap sale con hash (`service-config-<hash>`) y `envFrom` apunta a ese nombre solo;
    - `images:` pone el mismo digest en el Deployment y en el Job;
    - `labels` con `includeSelectors` e `includeTemplates` cambia metadata, selectores y pod templates;
    - patches JSON6902 renombran Deployment, Service y Job, y cambian `OVERRIDE_ME` por `DATABASE_URL`.
- **Schemas con `ghcr.io/yannh/kubeconform:v0.6.7`** (`-strict`, Kubernetes 1.33, catálogo de CRDs de datree para ESO): 22 recursos en 12 archivos, todos válidos. Incluye el render de users, la base, namespaces, Redis, Keycloak (Deployment, Service, Job de init, `eso.yaml`) y el ClusterSecretStore.
- **El overlay de prueba sirve de molde** para `services/users/kustomization.yaml`. Le faltan el `external-secret.yaml` y resolver `shared/platform.env`.
- **No hay entorno dev:** lo que la validación estática no cubre se prueba en vivo con el primer `apply`, aceptado por ser una demo sin datos en el cluster. Un kind local (`gitops/local/` ya tiene config y scripts) puede adelantar lo que no depende de GCP: pods en CrashLoop, probes y el orden de los hooks PreSync y PostSync con Argo.
- **Corridas de Terraform en GitHub Actions:** `apply` automático más un disparo manual, y `destroy` solo manual.
- **El state va siempre al bucket de R2**, en todas las corridas, automáticas o manuales, y también desde una máquina local. Nunca se hizo un `apply`, así que no hay state local que migrar: alcanza con configurar `backend "s3"` hacia R2 antes del primero.
- **Recomendaciones para el workflow:**
  - `paths: terraform/**`, para que los bumps de digest que el CI de `app` commitea en `infra` no disparen un `apply`;
  - `plan` en el PR y `apply` al mergear;
  - `concurrency` para serializar las corridas;
  - GCP por Workload Identity Federation con el OIDC de GitHub, sin key JSON; `NEON_API_KEY`, `CLOUDFLARE_API_TOKEN` y los valores de `terraform.tfvars` como secrets de un Environment;
  - el repo es público: sin `pull_request_target` con secrets, `plan` sin credenciales (o sin correr) en PRs de forks, y todo lo sensible marcado `sensitive`, porque los logs son públicos;
  - el `destroy` detrás de un Environment con aprobación o de un input de confirmación. Borra los projects de Neon con sus datos; los buckets de R2 con objetos fallan al destruirse.

## Open questions
- ¿R2 soporta las escrituras condicionales que necesita `use_lockfile`? Si no, el lock depende del `concurrency` del workflow, que no frena un `apply` local en paralelo.

## Next steps
- **El backend de R2:** crear a mano el bucket del state y su token, y configurar `backend "s3"` antes del primer `apply`.
- **Los workflows de Terraform en `sidehq/infra`:** plan, apply y destroy, según el esquema de arriba.
- **Opcional antes del `apply`:** probar los manifiestos en un kind local.
- **Herramientas:** sumar `kubectl`/kustomize al devcontainer, o dejar documentado el uso de los contenedores desechables.
