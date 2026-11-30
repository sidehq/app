---
title: Repo de GitOps (sidehq/infra)
status: draft
last-verified: 2026-11-30
owners: [_shared]
related:
  - "[[adr-kustomize-applicationsets-gitops]]"
  - "[[adr-stateless-cluster-external-data]]"
  - "[[project-roadmap-2026]]"
  - "[[open-items]]"
  - "[[dev-workflow]]"
sources:
  - ../../sources/_shared/2026-11-09-sidehq-org-gitops-repo-and-kustomize-layout.md
  - ../../sources/_shared/2026-11-11-terraform-gke-neon-cloudflare-modules.md
  - ../../sources/_shared/2026-11-30-k8s-manifests-base-platform-eso-identity.md
  - ../../sources/_shared/2026-11-30-manifests-validated-and-terraform-ci-state-in-r2.md
---

# Repo de GitOps (sidehq/infra)

## TL;DR

Lo que se despliega vive en `sidehq/infra` (público), separado del código en `sidehq/app`. Argo CD lee solo ese repo. El CI de `app` construye las imágenes y escribe su digest ahí. Responde dónde está cada pieza del despliegue y cómo llega un cambio al cluster.

## Contenido

### Repos y nombres

- El 2026-11-09 el monorepo pasó de `raulhiguerac/side` a **`sidehq/app`**, y se creó **`sidehq/infra`**.
- `sidehq` es un nombre provisional porque viene un rebrand. La org se renombra **antes** de cablear GHCR, workflows reutilizables o el `repoURL` de Argo, porque esas referencias no se redirigen.
- En local, `infra` se clona en `side/gitops/` (`side/infra/` ya existe con las deps del compose). Está excluido con `.git/info/exclude` de `app` y en el devcontainer aparece en `/workspace/gitops`, porque el compose monta `side/` entero. Cada carpeta tiene su propio `.git`.
- `infra` tiene SonarCloud con `build.yml` y `sonar-project.properties` (key `sidehq_infra`).

### Layout

Sembrado vacío el 2026-11-09 para dejar registro de cómo empezó ([[adr-kustomize-applicationsets-gitops]]):

```
argo/          root-app.yaml (app-of-apps) · projects/ · applicationsets/{microservices,platform}.yaml
templates/microservice/   base de Kustomize: deployment, service, migration-job (PreSync)
services/<ms>/            kustomization.yaml · config.env · external-secret.yaml
shared/platform.env       config compartida no secreta (JWKS, issuer, audience, Redis)
platform/                 namespaces · keycloak · redis · kafka · ors · external-secrets · cloudflared
terraform/                raíz única: gke · neon · cloudflare (r2, front, access) · maps
local/                    kind + scripts de la rama infra/k8s (pendiente de decidir)
```

La rama `infra/k8s` de `app` se trajo con `git subtree split` (4 commits) y luego se reorganizó. Salieron el chart, CNPG, MinIO y MLflow, por [[adr-stateless-cluster-external-data]]. Desde el 2026-11-30 todos los YAML del repo usan la extensión `.yaml`.

### Cómo llega un cambio al cluster

1. Merge a `main` en `app` → el CI construye la imagen y la publica.
2. El CI hace commit en `infra` con el digest nuevo en `services/<ms>/kustomization.yaml`.
3. Argo detecta el commit y sincroniza. La migración corre como hook `PreSync` antes de que roten los pods.

Dependabot (o Renovate) no forma parte del CD: solo fija por digest las imágenes upstream (Keycloak, Redis, cloudflared) y mantiene al día las deps.

### Base de microservicios (`templates/microservice/`)

Escrita el 2026-11-30 y validada en contenedores desechables. `kustomize build` (v5.7.1) construye la base, y un overlay de prueba de users comprobó que el hash del ConfigMap se propaga a `envFrom`, que `images:` cambia el Deployment y el Job, y que `labels` con `includeSelectors` llega a los selectores. kubeconform (`-strict`, Kubernetes 1.33) da 22 de 22 recursos válidos, incluidos `platform/` y los CRDs de ESO. No está probado que los pods arranquen ni el orden de los hooks. La base solo lista recursos; lo propio de cada servicio va en su overlay `services/<ms>/kustomization.yaml` (`configMapGenerator`, `images:`, labels y patches), y el ApplicationSet solo pone nombre, namespace y política de sync.

- **Lo que cada overlay sobrescribe:**
  - `override-me`: nombre, contenedor e imagen. El `images:` del overlay reemplaza la imagen en el Deployment y en el Job a la vez;
  - `OVERRIDE_ME`: el nombre de la variable de la base, porque users lee `DATABASE_URL` y los otros tres `DATABASE_<SVC>_URL`. Si un servicio no lo parcha, falla al arrancar.
- **Convenciones fijas en todos los namespaces:**
  - el ConfigMap `service-config`, que arma `configMapGenerator` y Kustomize renombra con el hash;
  - el Secret `service-secrets`, con la clave `database-url`;
  - el pull secret `ghcr-credentials`;
  - el puerto `http` 8000.
- **Deployment:**
  - `replicas: 1`, `revisionHistoryLimit: 2`, requests `500m`/`512Mi` y limits `1`/`2Gi`;
  - probes sobre `/v1/health`: startup con 150 s de margen, readiness, y liveness con `timeoutSeconds: 3`;
  - non-root con UID 10001, `readOnlyRootFilesystem` con `/tmp` en un `emptyDir` y `HOME=/tmp`, `drop: [ALL]` y sin token de SA;
  - labels `app.kubernetes.io/{name, part-of: side-ms, managed-by: argo}`.
- **Migración:** un Job con hook `PreSync` que usa la misma imagen y el mismo digest que el Deployment. Corre `/app/.venv/bin/alembic -c /app/src/app/alembic.ini upgrade head`, igual en los 4 servicios. Una imagen aparte no sirve: el `env.py` de alembic importa los modelos de la app.

### Platform

- **Namespaces:** `users-ms`, `catalog-ms`, `properties-ms`, `analytics-ms`, `platform` y `keycloak`, sin labels. Redis y Keycloak llevan `part-of: side-infra` y no usan operadores.
- **Redis:** es solo caché.
  - imagen fijada por digest;
  - `maxmemory 256mb`;
  - sin RDB ni AOF (`--save ""`, `--appendonly no`), lo que permite el filesystem de solo lectura.
- **Keycloak:**
  - non-root con UID 1000, pero con el filesystem escribible, porque reconstruye Quarkus al arrancar;
  - readiness sobre `/health/ready` en el puerto de management 9000.
- **La semilla del realm:** `--import-realm` solo importa si el realm todavía no existe, así que el JSON es una semilla; los cambios posteriores entran por la Admin API ([[adr-infra-reconciled-by-init-jobs]]).
  - **Dónde vive:** `realm.json` e `init.sh` están en `app` (`infra/keycloak/`) y se publican en un bucket R2 público propio. El bucket va separado del tfstate porque los tokens de R2 se limitan por bucket.
  - **Cómo llega al pod:** un initContainer con curl baja `realm.json` a `/opt/keycloak/data/import`.
  - **`init.sh`:** corre en el Job `keycloak-init`, con hook `PostSync`.
  - **Paso manual:** un cambio en el bucket no dispara a Argo; hay que darle Sync a mano.

### Config y secretos

- **Config no secreta:** `configMapGenerator` la arma al hacer el build, con un hash en el nombre. Si la config cambia, los pods se reinician.
- **Secretos:** External Secrets Operator contra GCP Secret Manager, diseñado para que un namespace comprometido solo exponga lo suyo:
  - **un `SecretStore` por namespace**, autenticado con su propia KSA `eso-<app>`, ligada por Workload Identity a una GSA `eso-<app>`;
  - **`secretAccessor` con condición IAM** `resource.name.startsWith("projects/<número>/secrets/<app>-")`. Las labels de Secret Manager no sirven en condiciones IAM;
  - **convención de nombres en Secret Manager:** `<app>-<nombre>`;
  - **el ClusterSecretStore `gcp-secret-manager-shared`:** para lo que de verdad comparten varias apps. Usa la KSA `external-secrets/eso-shared`, solo lee `shared-*` y `conditions.namespaces` lo limita a `keycloak` y los 4 `*-ms`;
  - **el controller de ESO no tiene GSA.** Si se compromete, igual expone todo, porque puede pedir tokens de cualquier KSA.
- **Cómo se juntan:** el pod une las dos fuentes con `envFrom`. `configMapGenerator` no puede leer Secrets del cluster.

GCP Secret Manager ya está probado en `pde`, pero se va con el crédito el día 91.

### Cluster

GKE Standard **zonal**, reusando el módulo de Terraform del proyecto `pde`: VPC, subnet con rangos secundarios, Workload Identity, node pool aparte y el binding KSA↔GSA para ESO. Autopilot se descartó porque es regional y cobra por los requests de cada pod. Los arreglos pendientes del módulo están en [[open-items]], sección "Despliegue k8s (`sidehq/infra`)".

### Terraform

Desde el 2026-11-11 está escrito y validado con `terraform validate` en el contenedor `hashicorp/terraform:1.17.2`, porque el devcontainer no tiene `terraform` ni `gcloud`. Todavía no se aplicó.

- **Una raíz en `terraform/`**, con un solo `init` y un solo state. Los providers se configuran solo ahí:
  - `google` por ADC, sin key JSON;
  - `neon` por `NEON_API_KEY`;
  - `cloudflare` por `CLOUDFLARE_API_TOKEN`.
  Los módulos solo declaran `required_providers`. Los valores van en `terraform.tfvars`, ignorado por git; el `.example` es público.
- **State:** el bucket de R2 que lo guarda se crea a mano, fuera de Terraform, con un token limitado a ese bucket. Desde el primer `apply`, el state va siempre a R2, en todas las corridas: automáticas, manuales o desde una máquina local. Como nunca se aplicó, no hay state local que migrar.
- **GitHub Actions** (planeado, todavía sin workflows):
  - `plan` en el PR;
  - `apply` automático al mergear, filtrado por `paths: terraform/**` para que los bumps de digest no lo disparen, más un disparo manual;
  - `destroy` solo manual, detrás de un Environment con aprobación;
  - `concurrency` para serializar las corridas, y GCP por OIDC con Workload Identity Federation, sin key JSON.
- **`gke`** (adaptado de `pde`, sin Cloud SQL ni Airflow): submódulos `services`, `network`, `cluster` e `identity`.
  - CIDR: nodos `10.10.0.0/24`, pods `10.20.0.0/20` y services `10.30.0.0/22`.
  - 64 pods por nodo, que en GKE es un /25 por nodo.
  - Nodos `spot` con una cuenta propia (`roles/container.defaultNodeServiceAccount`).
  - Workload Identity con `GKE_METADATA`. El módulo `identity` recibe un mapa `{ namespace, secret_prefix }` y crea una GSA `eso-<app>` por entrada (keycloak, users, catalog, properties, analytics y shared), con `secretAccessor` condicionado a su prefijo. Una validación exige que el prefijo termine en `-`.
- **`neon`:** un `neon_project` por servicio, porque las cuotas del plan Free son por project.
  - Las bases se llaman como en dev y la branch es `main`.
  - `history_retention_seconds = 21600`, porque el plan Free solo guarda 6 horas.
  - Las URIs con credenciales salen como output sensitive y quedan en el state.
- **`cloudflare/r2`:** los 4 buckets de dev.
  - Públicos: `img.` con TTL largo, porque las keys tienen UUID, y `avatars.` con TTL corto, porque la foto se sobrescribe en la misma key.
  - CORS de `PUT` desde `app.` donde el navegador sube con URL presignada.
  - Un solo `cloudflare_ruleset` de caché, porque la zona admite uno por fase.
- **`cloudflare/front`:** proyecto de Pages sin fuente de Git, con el dominio `app.` y su CNAME. El CI corre lint y tests y después `wrangler pages deploy`.
- **`cloudflare/access`:** Zero Trust Access solo delante de `api.<dominio>/v1/admin/*`. La ruta `/admin` del SPA navega en el cliente y nunca pasaría por Access.
  - `options_preflight_bypass` deja que el CORS de FastAPI responda el preflight.
  - La cookie es `HttpOnly` y `SameSite=Lax`, y como `app.` y `api.` son el mismo sitio, viaja sola en los `fetch`.
- **`maps`:** una key nueva de Maps, restringida a `https://app.<dominio>/*` y a `maps-backend` y `places`. La vieja está en el historial de git y hay que rotarla.

## Claims

- La rama `infra/k8s` sigue existiendo en `sidehq/app` con el chart genérico en `k8s/charts/microservice/` (`git show origin/infra/k8s:k8s/charts/microservice/Chart.yaml`).
- El servicio `develop` del compose monta la raíz del repo en `/workspace` ([docker-compose.yml](docker-compose.yml)).
- Los 4 Dockerfiles del backend levantan uvicorn en el puerto 8000 ([users Dockerfile](backend/users-service/Dockerfile)).
- Los `alembic.ini` de los 4 servicios usan `script_location = %(here)s/migrations` ([users alembic.ini](backend/users-service/src/app/alembic.ini)).
