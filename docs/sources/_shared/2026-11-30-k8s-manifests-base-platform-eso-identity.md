---
title: Manifiestos k8s — base de microservicios, platform (Redis, Keycloak) e identidad de ESO por namespace
captured-from: conversation
captured-on: 2026-11-30
participants: [author, claude]
---

## Context
Primera tanda de manifiestos en `sidehq/infra` (rama `feat/k8s-manifests`): la base de Kustomize que comparten los 4 microservicios, la limpieza de `platform/` y el diseño de secretos con ESO para que un namespace comprometido no exponga los de los demás. Antes se mergearon infra#1 (Terraform) y app#42 (wiki), y se restauró el bypass del ruleset de `sidehq/app`. Nada se validó con `kustomize build` ni kubeconform: el contenedor de kubeconform fue denegado y el devcontainer no tiene `kubectl`.

## Key conclusions
- **Repos:**
  - el ruleset `main` de `sidehq/app` quedó con `bypass_actors: []` al transferirlo a la org; se restauró con `OrganizationAdmin` y el rol `admin` del repo, en modo `always`;
  - app#42 entró con Rebase and merge, como dice la regla;
  - infra#1 entró con merge commit: `infra` no tiene ruleset que lo impida.
- **Base `templates/microservice/` (Deployment, Service, Job, `kustomization.yaml`):**
  - nombre, contenedor e imagen van como `override-me`; el `images:` del overlay reemplaza la imagen en el Deployment y en el Job a la vez;
  - convenciones fijas en todos los namespaces: ConfigMap `service-config` (`configMapGenerator`) y Secret `service-secrets`, con la clave `database-url`;
  - lo único que cada servicio sobrescribe es el nombre de la variable de la base: users lee `DATABASE_URL` y los demás `DATABASE_<SVC>_URL`. Queda como `OVERRIDE_ME` para que un olvido falle al arrancar.
- **Deployment:**
  - `replicas: 1` y `revisionHistoryLimit: 2`; requests `500m`/`512Mi` y limits `1`/`2Gi`;
  - puerto `http` 8000, igual en los 4 (los Dockerfiles ya levantan uvicorn en 8000);
  - probes sobre `/v1/health`: startup 5 s × 30, readiness 10 s × 3, liveness 20 s × 3 con `timeoutSeconds: 3`;
  - seguridad: `runAsNonRoot` (UID/GID 10001), seccomp `RuntimeDefault`, `readOnlyRootFilesystem`, `drop: [ALL]` y `automountServiceAccountToken: false`;
  - `/tmp` es un `emptyDir` de 1Gi y `HOME=/tmp`;
  - `imagePullSecrets: ghcr-credentials`;
  - labels `app.kubernetes.io/{name, part-of: side-ms, managed-by: argo}`; el selector solo usa `name`.
- **Service:** `ClusterIP`, puerto 8000 y `targetPort: http`.
- **Migración:** Job con hook `PreSync` y `BeforeHookCreation`, que usa la misma imagen del servicio. Se descartó alpine + `uv add alembic`, porque `env.py` importa los modelos de la app (sqlmodel, geoalchemy2, shapely) y se saltaría el `uv.lock`. Corre `/app/.venv/bin/alembic -c /app/src/app/alembic.ini upgrade head`, igual en los 4 servicios. Usa `backoffLimit: 2` por el arranque en frío de Neon y `activeDeadlineSeconds: 300`.
- **Dónde va cada cosa:** la base solo lista recursos; el overlay `services/<ms>/kustomization.yaml` lleva el `configMapGenerator`, `images:`, labels y patches. El ApplicationSet solo pone nombre, namespace y política de sync, como dice el ADR-0016.
- **`platform/`:**
  - namespaces sin labels `env`; `identity` pasó a llamarse `keycloak`;
  - Redis y Keycloak llevan `part-of: side-infra` y no usan operadores;
  - todo el repo pasó a `.yaml`, incluido `build.yaml`.
- **Redis:**
  - imagen `redis:7.4.12-alpine@sha256:7f7d30b7…`;
  - `maxmemory 256mb` con limit `384Mi`;
  - `--save ""` y `--appendonly no`, que permiten el filesystem de solo lectura y evitan que Redis rechace escrituras si falla un save;
  - probes `tcpSocket` y UID/GID 999/1000.
- **Keycloak:**
  - `securityContext` con UID 1000 y GID 0, pero `readOnlyRootFilesystem: false`, porque `kc.sh` reconstruye Quarkus al arrancar;
  - `KC_HEALTH_ENABLED=true` y readiness sobre `/health/ready` en el puerto `management` 9000. Hace falta para que el PostSync no corra antes de tiempo.
- **Semilla del realm:**
  - `--import-realm` solo importa si el realm `core` no existe, así que el JSON es una semilla y no la fuente de verdad. Los cambios posteriores entran por la Admin API (`init.sh`);
  - `realm.json` e `init.sh` viven en `sidehq/app` (`infra/keycloak/`) y se publican en un bucket R2 público propio, separado del bucket del tfstate porque los tokens de R2 son por bucket. Público porque no tiene secretos y el repo ya es público;
  - un initContainer `curlimages/curl:8.23.0@sha256:3fb7e13e…` baja `realm.json` con `curl -fsS` a un `emptyDir` en `/opt/keycloak/data/import`; reemplaza al ConfigMap `keycloak-realm`;
  - el Job `keycloak-init`, hook `PostSync`, baja `init.sh` y lo corre con la imagen `keycloak:26.4.7`, igual que el `keycloak-init` del compose;
  - un cambio en el bucket no dispara a Argo: hay que darle Sync a mano para que corra de nuevo el PostSync. Es un paso manual aceptado porque se trata de una demo;
  - `realm-dev.json` no contiene correos. Su único usuario es `service-account-users-ms-admin`, con `manage-users` y `view-users`, y no se puede quitar.
- **ESO con mínimo privilegio:**
  - una KSA `eso-<app>` y una GSA `eso-<app>` por namespace; cada SecretStore se autentica con la KSA de su namespace (`workloadIdentity.serviceAccountRef`);
  - `secretAccessor` a nivel de proyecto, con la condición `resource.name.startsWith("projects/<número>/secrets/<app>-")`. Las labels de Secret Manager no sirven en condiciones IAM; los tags de Resource Manager sí, pero se descartaron porque suman piezas;
  - convención en Secret Manager: `<app>-<nombre>`. Un secret que no la siga no lo puede leer nadie;
  - el controller de ESO ya no tiene GSA propia. Si se compromete, igual expone todo, porque puede pedir tokens de cualquier KSA. Eso no se puede evitar;
  - prescindir de las GSAs dando IAM directo a la KSA no está confirmado para el proveedor `gcpsm`, así que se usa el patrón con anotación `iam.gke.io/gcp-service-account`.
- **Terraform `gke/modules/identity`:** `workload_identities` pasó a ser un mapa de `{ namespace, secret_prefix }` (keycloak, users, catalog, properties, analytics y shared). El prefijo tiene que terminar en `-`; lo exige una validación. Pasa `terraform validate` en `hashicorp/terraform:1.17.2`.
- **Store compartido:** el ClusterSecretStore `gcp-secret-manager-shared` usa la KSA `external-secrets/eso-shared` y solo lee `shared-*`. `conditions.namespaces` lo limita a `keycloak` y los 4 `*-ms`. Va para `ghcr-credentials` y los secrets de los clientes de Keycloak, que comparten `keycloak-init` y users-service.

## Open questions
- **La CPU:** 4 servicios a 500m más Keycloak y Kafka no caben en un `e2-standard-2`. ¿Se bajan los requests o se agranda el pool?
- **Kafka:** ¿en el cluster, con Redpanda o gestionado?
- **ORS:** ¿en el cluster, que pide varios GB para el grafo, o la API pública con key?
- **El nombre del namespace:** ¿`{{path.basename}}-ms` en el ApplicationSet, o renombrar las carpetas?
- **`shared/platform.env`:** queda fuera de la carpeta del overlay. ¿Component de Kustomize, o `--load-restrictor LoadRestrictionsNone` en `kustomize.buildOptions`?
- **Redis sin autenticación:** ¿`requirepass`, que cambia el `REDIS_URL` de los servicios, o NetworkPolicy, que requiere activar network policy en el módulo `gke`?

## Next steps
- **Validación:** tener `kubectl` en el devcontainer (o kubeconform) y renderizar con `kustomize build` el overlay de users de punta a punta antes de replicarlo.
- **Lo que falta escribir:**
  - los `kustomization.yaml` de `services/*` y `platform/*`;
  - todo `argo/` (root-app, project y ApplicationSets);
  - los ExternalSecrets.
- **Keycloak:**
  - pasar de `start-dev` a `start` (`KC_HOSTNAME`, `KC_PROXY_HEADERS`, `KC_HTTP_ENABLED`) y agregarle `resources`;
  - reemplazar `keycloak-db-app` con el formato de CNPG por un secret de Neon vía ESO;
  - crear `keycloak-config` con `SEED_BASE_URL`.
- **El bucket de la semilla:** el bucket público en el módulo `r2`, con su subdominio. En `app`, el `realm.json` de prod (sin usuarios de prueba, con `${VAR}` para lo que varía) y la action que hace `wrangler r2 object put` cuando cambia `infra/keycloak/**`, con un token limitado a ese bucket.
- **El namespace `external-secrets`:** agregarlo a `namespaces.yaml`, o dejar que lo cree la app de Argo de ESO con `CreateNamespace`.
- **Back (lo escribe el autor):**
  - `USER 10001` y un CMD que llame a `/app/.venv/bin/uvicorn`, porque `uv run` rompe con el filesystem de solo lectura;
  - CORS desde env, porque hoy está fijo en `localhost:8080`;
  - fijar la imagen `ghcr.io/astral-sh/uv:latest`.
- **Sonar en `infra`:** siguen S6404 (cluster sin `private_cluster_config`) y S6258 (subnet sin `log_config`), y es probable que se sume la imagen `override-me` sin tag. Se revisan antes del despliegue real.
- **Commits:** separar en base de microservicios, `platform` + ESO y el `identity` del Terraform.
