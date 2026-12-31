---
title: Repo de GitOps (sidehq/infra)
status: draft
last-verified: 2026-12-30
owners: [_shared]
related:
  - "[[adr-kustomize-applicationsets-gitops]]"
  - "[[adr-stateless-cluster-external-data]]"
  - "[[project-roadmap-2026]]"
  - "[[open-items]]"
  - "[[dev-workflow]]"
  - "[[adr-keycloak-network-exposure]]"
sources:
  - ../../sources/_shared/2026-11-09-sidehq-org-gitops-repo-and-kustomize-layout.md
  - ../../sources/_shared/2026-11-11-terraform-gke-neon-cloudflare-modules.md
  - ../../sources/_shared/2026-11-30-k8s-manifests-base-platform-eso-identity.md
  - ../../sources/_shared/2026-11-30-manifests-validated-and-terraform-ci-state-in-r2.md
  - ../../sources/_shared/2026-12-01-kafka-and-ors-plain-deployments.md
  - ../../sources/_shared/2026-12-02-keycloak-prod-gateway-private-cluster.md
  - ../../sources/_shared/2026-12-03-argo-app-of-apps-applicationsets.md
  - ../../sources/_shared/2026-12-03-vap-gitops-only-humans.md
  - ../../sources/_shared/2026-12-05-backend-image-push-ghcr.md
  - ../../sources/_shared/2026-12-05-ghcr-visibility-inherited-public-images.md
  - ../../sources/_shared/2026-12-08-ci-manual-rebuild-and-ghcr-credentials-removal.md
  - ../../sources/_shared/2026-12-08-bump-infra-image-component.md
  - ../../sources/_shared/2026-12-08-bump-infra-first-run.md
  - ../../sources/_shared/2026-12-08-api-prefix-routes-and-tunnel-terraform.md
  - ../../sources/_shared/2026-12-08-edge-tls-and-cookie-secure.md
  - ../../sources/_shared/2026-12-13-cluster-monitoring-and-node-pools.md
  - ../../sources/_shared/2026-12-13-backend-dockerfiles-nonroot.md
  - ../../sources/_shared/2026-12-14-cors-and-cookie-from-env.md
  - ../../sources/_shared/2026-12-28-neon-terraform-and-seed-job.md
  - ../../sources/_shared/2026-12-29-neon-seeded-state-in-r2-and-db-secrets.md
  - ../../sources/_shared/2026-12-30-domi-rebrand-and-avm-session.md
---

# Repo de GitOps (sidehq/infra)

## TL;DR

Lo que se despliega vive en `sidehq/infra` (público), separado del código en `sidehq/app`. Argo CD lee solo ese repo. El CI de `app` construye las imágenes y escribe su digest ahí. Responde dónde está cada pieza del despliegue y cómo llega un cambio al cluster.

## Contenido

### Repos y nombres

- El 2026-11-09 el monorepo pasó de `raulhiguerac/side` a **`sidehq/app`**, y se creó **`sidehq/infra`**.
- La org se queda como `sidehq` aunque el producto se llame Domi (decidido el 2026-12-30). Los usuarios no la ven, y renombrarla obliga a cambiar las imágenes de GHCR, los workflows y el `repoURL` de Argo, que no se redirigen.
- El dominio es `domi.fyi`, registrado en Cloudflare. Los manifiestos todavía dicen `override-me.dev` ([[open-items]]).
- En local, `infra` se clona en `side/gitops/` (`side/infra/` ya existe con las deps del compose). Está excluido con `.git/info/exclude` de `app` y en el devcontainer aparece en `/workspace/gitops`, porque el compose monta `side/` entero. Cada carpeta tiene su propio `.git`.
- `infra` tiene SonarCloud con `build.yml` y `sonar-project.properties` (key `sidehq_infra`).

### Layout

Sembrado vacío el 2026-11-09 para dejar registro de cómo empezó ([[adr-kustomize-applicationsets-gitops]]):

```
argo/          root-app.yaml · bootstrap/values.yaml · projects/{platform,services}.yaml · apps/ · applicationsets/{platform,microservices}.yaml
templates/microservice/   base de Kustomize: deployment, service, migration-job (hook Sync)
services/<ms>/            kustomization.yaml · config.env · external-secret.yaml · httproute.yaml · image/kustomization.yaml (Component con el digest)
shared/                   Component de Kustomize con platform.env: config compartida no secreta (JWKS, issuer, audience, Redis)
platform/                 namespaces · keycloak · redis · kafka · ors · external-secrets · cloudflared · envoy-gateway · monitoring · network-policies · admission-policies
terraform/                raíz única: gke · neon · cloudflare (r2, front, access, tunnel, tls) · maps
local/                    kind + scripts de la rama infra/k8s (pendiente de decidir)
```

La rama `infra/k8s` de `app` se trajo con `git subtree split` (4 commits) y luego se reorganizó. Salieron el chart, CNPG, MinIO y MLflow, por [[adr-stateless-cluster-external-data]]. Desde el 2026-11-30 todos los YAML del repo usan la extensión `.yaml`.

### Cómo llega un cambio al cluster

1. Merge a `main` en `app` → el CI construye la imagen y la publica como `ghcr.io/sidehq/<ms>-service:<sha>`, pública ([[dev-workflow]]).
2. El CI hace commit en `infra` con el digest nuevo en `services/<ms>/image/kustomization.yaml`. Escribe con la GitHub App `sidehq-bot` de la org (`contents: write`, instalada solo en `infra`), porque `GITHUB_TOKEN` no sirve entre repos. Es un único job `bump_infra`, sin matriz: cada build sube su digest como artefacto y el job hace un solo commit, porque cuatro pushes concurrentes a `infra/main` chocarían. **Update 2026-12-08:** implementado y verificado en el primer run: `sidehq-bot[bot]` fijó los 4 digests en un solo commit. Los detalles están en [[dev-workflow]]. Hace push directo a `main`, que no tiene protección: si gana un ruleset, la App necesita bypass.
3. Argo detecta el commit y sincroniza. La migración corre como hook `Sync` en la wave 0, después de los ExternalSecrets (wave -1) y antes de que roten los pods (wave 1).

Dependabot (o Renovate) no forma parte del CD: solo fija por digest las imágenes upstream (Keycloak, Redis, cloudflared) y mantiene al día las deps.

### Base de microservicios (`templates/microservice/`)

Escrita el 2026-11-30 y validada en contenedores desechables. `kustomize build` (v5.7.1) construye la base, y un overlay de prueba de users comprobó que el hash del ConfigMap se propaga a `envFrom`, que `images:` cambia el Deployment y el Job, y que `labels` con `includeSelectors` llega a los selectores. kubeconform (`-strict`, Kubernetes 1.33) da 22 de 22 recursos válidos, incluidos `platform/` y los CRDs de ESO. El orden de las waves y los hooks se probó en k3s el 2026-12-03 (ver Argo CD); que los pods arranquen, todavía no. La base solo lista recursos; lo propio de cada servicio va en su overlay `services/<ms>/kustomization.yaml` (`configMapGenerator`, `images:`, labels y patches), y el ApplicationSet solo pone nombre, namespace y política de sync.

- **Lo que cada overlay sobrescribe:** `override-me` en el nombre del Deployment, del Service y del contenedor, y el del Job pasa a `<ms>-migrate`. El `images:` reemplaza la imagen en el Deployment y en el Job a la vez. Desde el 2026-12-08 vive en el Component `services/<ms>/image/`, porque `kustomize edit set image` reescribe el archivo entero; así el bot solo toca ese archivo y el overlay queda para las personas.
- **Convenciones fijas en todos los namespaces:**
  - el ConfigMap `service-config`, que arma `configMapGenerator` y Kustomize renombra con el hash;
  - el Secret `service-secrets`, que entra entero con `envFrom`. Sus claves se llaman como la variable que lee el servicio (`DATABASE_URL` en users, `DATABASE_<SVC>_URL` en los otros tres);
  - sin pull secret: las imágenes de GHCR son públicas. El ExternalSecret `ghcr-credentials` y el `imagePullSecrets` del Deployment y del Job se quitaron el 2026-12-08 (`infra` #6). Un pull anónimo de las 4 imágenes responde 200;
  - el puerto `http` 8000.
- **Deployment:**
  - `replicas: 1`, `revisionHistoryLimit: 2`, requests `500m`/`512Mi` y limits `1`/`2Gi`;
  - probes sobre `/v1/health`: startup con 150 s de margen, readiness, y liveness con `timeoutSeconds: 3`;
  - non-root con UID 10001, `readOnlyRootFilesystem` con `/tmp` en un `emptyDir` y `HOME=/tmp`, `drop: [ALL]` y sin token de SA. Desde el 2026-12-13 (`app` #51) los Dockerfiles declaran `USER 10001:10001` y arrancan con `/app/.venv/bin/uvicorn`: `uv run` intentaba sincronizar `.venv` sobre el filesystem de solo lectura y el pod no levantaba;
  - labels `app.kubernetes.io/{name, part-of: side-ms, managed-by: argo}`.
- **Migración:** un Job con hook `Sync` en la wave 0 (el Deployment va en la 1), con la misma imagen y el mismo digest que el Deployment. No es `PreSync` porque, en el primer sync, `PreSync` corre antes de que exista el Secret de ESO. Corre `/app/.venv/bin/alembic -c /app/src/app/alembic.ini upgrade head`, igual en los 4 servicios. Una imagen aparte no sirve: el `env.py` de alembic importa los modelos de la app. Desde el 2026-12-28 (`infra` #12) lleva `workingDir: /app/src/app`, porque el `env.py` de catalog y analytics importa `models` y sin eso fallaba. Con ese cambio y la extensión PostGIS de properties (`app` #62), los 4 llegan a head en bases vacías.
- **Seed (2026-12-28, `infra` #13):** un Component en `templates/seed/` que usan users, catalog y properties.
  - Un Job `seed` en la wave 1, después de la migración. Comparte wave con el Deployment para que un fallo de R2 no frene un deploy.
  - Un initContainer con `curl` baja los dumps de un bucket privado de R2 a `/tmp`, y `postgres:17` los carga con `psql`.
  - Cada overlay declara `SEEDS` (pares `archivo:tabla`) y la clave de `service-secrets` con la URL de su base.
  - Si la tabla ya tiene filas, salta el dump. Cada dump va en una transacción, después de verificar el `.gz`.
  - Las claves de R2 salen de `shared-r2-seeds` en Secret Manager, con un token Object Read only limitado a ese bucket.
  - El 2026-12-29 se corrió a mano contra R2 y Neon reales, con los mismos scripts e imágenes. Falta dentro de un cluster.
  - Si se recrea Neon sin cambios en git, hay que dar Sync a mano en Argo para que corran la migración y el seed.

### Platform

- **Namespaces:** `users-ms`, `catalog-ms`, `properties-ms`, `analytics-ms`, `platform`, `keycloak`, `ors`, `cloudflare`, `envoy-gateway-system` y `monitoring`. Los 4 `*-ms` llevan el label `gateway-access: "true"`, que les permite colgar rutas del Gateway. Redis, Keycloak, Kafka y ORS llevan `part-of: side-infra` y no usan operadores; `local/scripts/02-plataforma.sh` ya no instala Strimzi.
- **Resources (2026-12-02):** todos los contenedores, initContainers incluidos, tienen requests y limits de CPU, memoria y `ephemeral-storage` (reglas S6864/S6873/S6892/S6897/S6870 de Sonar). El limit de `ephemeral-storage` cubre los `emptyDir` del pod, porque kubelet los suma al límite del pod: Kafka 2Gi contra 1,5Gi de `emptyDir`, ORS 2Gi contra 1,25Gi.
- **Redis:** es solo caché.
  - imagen fijada por digest;
  - `maxmemory 256mb`;
  - sin RDB ni AOF (`--save ""`, `--appendonly no`), lo que permite el filesystem de solo lectura.
- **Keycloak (2026-12-02):** `start --import-realm` con la imagen fijada por digest. Sin ruta pública ([[adr-keycloak-network-exposure]]).
  - non-root con UID 1000, pero con el filesystem escribible: sin imagen propia, `start` hace el build de Quarkus al arrancar (163 MB, ~34 s hasta estar listo en local);
  - startup, readiness y liveness sobre `/health/*` en el puerto de management 9000;
  - requests `250m/768Mi` y limits `1/1Gi`. Usa ~570 MiB en reposo y llegó a 620 MiB con 200 logins concurrentes;
  - ConfigMap `keycloak-config` con `KC_DB`, `KC_HEALTH_ENABLED`, `KC_HTTP_ENABLED`, `KC_HOSTNAME` y `SEED_BASE_URL`. Desde el 2026-12-03 sale de `configMapGenerator` (`keycloak.env`), con hash en el nombre;
  - `KC_HOSTNAME=http://keycloak.keycloak:8080`: el issuer y el `iss` de los tokens son la URL interna, y es la que deben usar los `KC_ISSUER` de los servicios;
  - la base sale del ExternalSecret `keycloak-db` (`DATABASE_KEYCLOAK_URL` en JDBC, `DATABASE_KEYCLOAK_USERNAME` y `DATABASE_KEYCLOAK_PASSWORD`). Keycloak solo lee `KC_DB_*`, así que el Deployment hace el puente con `secretKeyRef`. El Secret `keycloak-secret` junta el admin bootstrap (desde `keycloak-admin`) y los secrets de los clientes (desde `shared-keycloak-clients`, que también lee users).
- **Kafka (2026-12-01):** un Deployment plano con `apache/kafka:4.3.2`, en KRaft con un solo nodo y los datos en un `emptyDir`. Perder mensajes cuando se recrea el pod se acepta: lo cubren un batch job con cron y un consumo idempotente.
  - `strategy: Recreate`, para no tener dos brokers con el mismo `node.id`, y `enableServiceLinks: false`, porque la imagen convierte todo `KAFKA_*` en config;
  - `advertised.listeners` con la IP del pod; los clientes entran por el Service `kafka:9092`;
  - `auto.create.topics.enable=false`. Los topics `listing-created`, `price-predicted` y `listing-created-dlq` los crea un `postStart` con `--if-not-exists`, porque un hook de Argo no corre si el pod se recrea fuera de un sync;
  - retención de 24 h o 128Mi por partición, con `sizeLimit` de 1Gi: si el `emptyDir` lo pasa, kubelet desaloja el pod;
  - heap de 512m, requests 250m/768Mi y limits 1/1Gi.
- **ORS (2026-12-01):** `openrouteservice:v10.1.1` en el namespace `ors`, con root de solo lectura y UID 1000. Detalle de memoria y config en [[catalog-service-ors]].
  - un initContainer `curlimages/curl` baja `runtime/infra/ors/files/bogota.osm.pbf` del bucket privado de R2 con `--aws-sigv4`;
  - `/home/ors` es un solo `emptyDir` de 1Gi con el `.pbf`, los grafos y la elevación. El grafo se reconstruye en cada arranque (~40 s);
  - el config sale de un `configMapGenerator`. El archivo del repo es `ors-config.yaml` y la key es `ors-config.yml`, porque el entrypoint solo acepta `.yml`;
  - `XMX=1g`, requests 250m/1280Mi y limits 1/1792Mi; JMX remoto atado a `127.0.0.1`;
  - Service en 8082. Catalog lo lee en `http://ors.ors.svc.cluster.local:8082/ors`.
- **La semilla del realm:** `--import-realm` solo importa si el realm todavía no existe, así que el JSON es una semilla; los cambios posteriores entran por la Admin API ([[adr-infra-reconciled-by-init-jobs]]).
  - **Dónde vive:** `realm.json` e `init.sh` están en `app` (`infra/keycloak/`) y se publican en un bucket R2 público propio. El bucket va separado del tfstate porque los tokens de R2 se limitan por bucket.
  - **Cómo llega al pod:** un initContainer con curl baja `realm.json` a `/opt/keycloak/data/import`.
  - **`init.sh`:** corre en el Job `keycloak-init`, con hook `PostSync`.
  - **Paso manual:** un cambio en el bucket no dispara a Argo; hay que darle Sync a mano.

### Monitoreo

Desde el 2026-12-13 (`infra` #9) el cluster tiene métricas y alertas.

- **kube-prometheus-stack 93.11.1** es una app de Argo en la wave -2, con `ServerSideApply` por los CRDs, en el namespace `monitoring`. Así `PodMonitor` y `PrometheusRule` ya existen cuando el ApplicationSet `platform` sincroniza en la -1.
- **Lo que GKE gestiona queda apagado:** etcd, scheduler, controller-manager, kube-proxy y CoreDNS, con sus reglas por defecto. kube-dns queda prendido. Managed Prometheus de GKE también está apagado en Terraform, para no recolectar dos veces.
- **Prometheus guarda en un PVC de 10Gi** (`standard-rwo`), con 7 días o 8 GB de retención. Es una excepción a [[adr-stateless-cluster-external-data]]: sin el PVC, cada reciclaje de un nodo spot borra el historial.
- **Grafana no crea usuario admin** (`GF_SECURITY_DISABLE_INITIAL_ADMIN_CREATION`). Se entra con `kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80` como Editor anónimo, con el login apagado. Así no hay contraseña que guardar, y el password aleatorio del chart no deja la app desincronizada en Argo. La VAP no cubre `port-forward`.
- **Alertmanager no tiene receiver todavía:** las alertas se ven en su UI.
- **Cada componente lleva su `monitoring.yaml`** con el PodMonitor y sus reglas:

  | Componente | Puerto | Alertas |
  |---|---|---|
  | Gateway `edge` | 19001 | por ruta: sin endpoints sanos, más de 5 % de 5xx y p95 > 1 s, con un mínimo de 3 req/min |
  | `cloudflared` | 2000 | tunnel sin conexiones a Cloudflare |
  | Keycloak | 9000 | logins con error por realm, requests esperando conexión a la base y heap > 85 % después del GC |
  | ESO | `metrics` | un ExternalSecret sin `Ready` por 15 minutos |
  | Workloads de plataforma (`platform/monitoring/`, fuera de `*-ms`) | — | Deployment sin réplicas disponibles, OOMKilled y pods desalojados |

  Keycloak exporta con `KC_METRICS_ENABLED` y `KC_FEATURES=user-event-metrics` en `keycloak.env`. CrashLoopBackOff, nodos caídos y la salud de Prometheus vienen de las reglas del chart.
- **Validado sin cluster:** `kubeconform` 49/49, `promtool check rules` y `promtool test rules` con casos negativos, y `helm template` con límites en todos los contenedores.

### Entrada y NetworkPolicies

Desde el 2026-12-02 el tráfico entra así: `cloudflared` → `envoy-edge` → HTTPRoutes. Se validó en un k3s con enforcement de NetworkPolicies.

- **Gateway API con Envoy Gateway v1.10.0 (Helm), no un Ingress controller.**
  - El controlador de Gateway de GKE crea un Load Balancer de Google, que cuesta y es público.
  - Envoy Gateway separa el control plane del proxy, así que el pod que recibe el tráfico no tiene token de la API.
  - En k3s, el proxy usó ~17 MB y el controlador ~40 MB.
- **`platform/envoy-gateway/gateway.yaml`:**
  - `EnvoyProxy` `edge` con resources, un `patch` que le pone limits al sidecar `shutdown-manager` y el Service fijo `envoy-edge` (ClusterIP), que es el destino del tunnel;
  - `GatewayClass` `envoy`;
  - `Gateway` `edge`, con un listener HTTP en el 80 (10080 en el pod) que solo admite rutas de namespaces con `gateway-access: "true"`.
- **`cloudflared` 2026.11.0** (con digest) en el namespace `cloudflare`. El token llega por ESO desde `cloudflare-tunnel-token`. El tunnel es gestionado desde Cloudflare, así que sus reglas de ingress viven allá. Desde el 2026-12-08 las define `terraform/cloudflare/tunnel`.
- **`platform/network-policies/`:** un archivo por namespace, todas de ingress salvo la de `cloudflare`, que también limita el egress.

  | Namespace | Quién entra |
  |---|---|
  | `users-ms`, `catalog-ms` | Envoy del Gateway y `properties-ms` |
  | `properties-ms`, `analytics-ms` | Envoy del Gateway |
  | `keycloak` | los 4 `*-ms` en el 8080, su propio namespace (Job de init) y Prometheus en el 9000; el Gateway no |
  | `platform` | Redis (6379) para los 4 `*-ms`; Kafka (9092) solo para `analytics-ms` |
  | `ors` | `catalog-ms` en el 8082 |
  | `envoy-gateway-system` | al proxy, `cloudflared` en el 10080 y Prometheus en el 19001. El controlador queda libre por el xDS y el webhook |
  | `cloudflare` | Prometheus en el 2000. Su egress solo permite DNS, el edge de Cloudflare (7844 TCP/UDP y 443, fuera de rangos privados) y el Envoy: el tunnel no llega directo a ningún Service |
  | `monitoring` | solo su propio namespace, salvo el webhook del operador |

### Argo CD

Escrito el 2026-12-03 en la rama `feat/argo` de `infra`, apilada sobre infra#4.

- **Bootstrap, a mano y una sola vez:**
  ```bash
  helm install argocd argo/argo-cd --version 10.20.4 -n argocd --create-namespace -f argo/bootstrap/values.yaml
  kubectl apply -f argo/root-app.yaml
  ```
  - Los values instalan Argo CD 3.6.4 sin dex ni notifications, con resources en todos los componentes, y registran el repo OCI `docker.io/envoyproxy`.
  - También agregan el health check de `argoproj.io/Application` en `argocd-cm`. Argo no lo trae, y sin él el root app no espera a que cada Application esté Healthy.
- **Root app:** lee `argo/` en modo recursivo, con `include` de `projects/`, `apps/` y `applicationsets/`.

  | Wave | Qué sincroniza |
  |---|---|
  | -5 | AppProjects `platform` y `services` |
  | -4 | `namespaces` |
  | -3 | `network-policies`: ningún workload arranca sin sus policies |
  | -2 | `external-secrets-operator` (chart 2.15.0), `envoy-gateway-controller` (v1.10.0) y `kube-prometheus-stack` (93.11.1). Los tres con `ServerSideApply`, porque los CRDs no caben en un apply del lado del cliente |
  | -1 | ApplicationSet `platform` |
  | 0 | ApplicationSet `microservices` |

- **AppProjects:**
  - `platform`: todos los recursos de cluster y cualquier namespace menos `argocd`;
  - `services`: solo los `*-ms`, ningún recurso de cluster, y una lista cerrada de kinds (ConfigMap, Service, ServiceAccount, Deployment, Job, ExternalSecret, SecretStore y HTTPRoute). Un overlay comprometido no puede crear RBAC ni tocar NetworkPolicies.
- **ApplicationSets**, con generador de directorios de git y `goTemplate`:
  - `platform` genera una app por carpeta de `platform/*`, menos `namespaces` y `network-policies`. El namespace lo pone la kustomization de cada carpeta; `envoy-gateway` lo lleva en cada manifiesto, porque Kustomize se lo pondría al `GatewayClass`;
  - `microservices` genera una app por carpeta de `services/*`, en `<carpeta>-ms`;
  - las dos tienen `prune`, `selfHeal`, `PruneLast=true`, retry (5 intentos, de 10 s a 3 min) y `preserveResourcesOnDeletion`.
- **Overlays:**
  - `config.env` solo tiene las claves no secretas que lee el código, con los hosts del cluster (`ors.ors:8082`, `catalog.catalog-ms:8000`, `users.users-ms:8000`). Los dominios y R2 quedan en `override-me`;
  - los 4 llevan `CORS_ORIGINS=https://app.<dominio>` y users además `COOKIE_SECURE=true` (2026-12-14). Sin ellas los servicios usan los valores de local;
  - `image/kustomization.yaml` (Component) apunta a `ghcr.io/sidehq/<ms>-service:override-me` hasta que el CI escriba el digest. El ApplicationSet usa `services/*`, así que `image/` no genera una app;
  - `httproute.yaml` (2026-12-08) publica el servicio en `api.<dominio>/<ms>`. Hace `PathPrefix /<ms>` con `URLRewrite` `ReplacePrefixMatch: /` hacia `<ms>:8000`, así que `/users/v1/health` llega como `/v1/health`. No lleva `hostnames`: el hostname vive en el tunnel;
  - `external-secret.yaml` trae la KSA `eso-<ms>`, el SecretStore y `service-secrets`, todo en la wave -1. La KSA tiene que ir en esa misma wave: el SecretStore la usa para autenticarse.
- **Validado en k3s con Argo 3.6.4 y un git local:**
  - se generaron las 16 apps y se respetaron las waves;
  - el proyecto `services` rechazó una NetworkPolicy;
  - con el provider `fake` de ESO, la migración arrancó después de la wave -1.
- **Un sync en retry usa la revisión con la que empezó.** Un commit nuevo no entra hasta que se agotan los intentos o se termina la operación.

#### Solo GitOps (VAP `gitops-only`)

`platform/admission-policies/` tiene una `ValidatingAdmissionPolicy` que impide a las personas cambiar el cluster a mano, incluido el autor.

- **Qué bloquea:** CREATE, UPDATE y DELETE sobre todos los recursos y subrecursos (`resources: ["*/*"]`), con `failurePolicy: Fail`.
- **A quién:** a las personas, definidas como un username con `@` que no termina en `.gserviceaccount.com`. En GKE las personas entran con su email; las KSA, los controladores y los agentes de Google no.
- **Excepciones:**
  - borrar pods, porque el ReplicaSet los recrea igual a lo que hay en git;
  - el break-glass: `kubectl --as=<email> --as-group=gitops:break-glass ...`. Queda en el audit log, y el repo no lleva emails;
  - el namespace `argocd`, mientras Argo se instale a mano. Por eso, actualizar Argo con Helm (que crea CRDs y ClusterRoles) necesita break-glass;
  - `exec` y `port-forward`, que son CONNECT y la VAP no los cubre.
- **Criterios descartados en k3s:**
  - "no empieza con `system:`" bloqueó al cloud-controller de k3s, que entra como `k3s-cloud-controller-manager`, y el nodo nunca quedó listo;
  - `resources: ["*"]` deja pasar los subrecursos, por ejemplo `kubectl scale`.
- **Validado en k3s:**
  - una persona con cluster-admin no puede crear ConfigMaps ni namespaces, ni hacer `scale`, `rollout restart` o `cordon`;
  - sí puede hacer `exec`, borrar pods, crear en `argocd` y usar el break-glass;
  - los controladores siguieron funcionando.
- **Límites:**
  - Kubernetes no aplica VAPs sobre sus propios recursos de admisión, así que una persona puede borrar el binding. Argo lo recrea con `selfHeal`;
  - el control de fondo es quién tiene `roles/container.admin` en IAM. La VAP evita el drift y los errores, no a un cluster-admin malicioso;
  - las acciones desde la UI de Argo entran como `argocd-server`, así que las gobierna el RBAC de Argo.
- **Lo que agrega sobre `selfHeal`:** frena los recursos nuevos creados a mano y los deletes, que `selfHeal` no ve.

### Config y secretos

- **Config no secreta:** `configMapGenerator` la arma al hacer el build, con un hash en el nombre. Si la config cambia, los pods se reinician.
- **Secretos:** External Secrets Operator contra GCP Secret Manager, diseñado para que un namespace comprometido solo exponga lo suyo:
  - **un `SecretStore` por namespace**, autenticado con su propia KSA `eso-<app>`, ligada por Workload Identity a una GSA `eso-<app>`;
  - **`secretAccessor` con condición IAM** `resource.name.startsWith("projects/<número>/secrets/<app>-")`. Las labels de Secret Manager no sirven en condiciones IAM;
  - **convención de nombres en Secret Manager:** `<app>-<nombre>`;
  - **el ClusterSecretStore `gcp-secret-manager-shared`:** para lo que de verdad comparten varias apps. Usa la KSA `external-secrets/eso-shared`, solo lee `shared-*` y `conditions.namespaces` lo limita a `keycloak` y los 4 `*-ms`;
  - **`cloudflare`:** lee `cloudflare-*`, con su propia KSA `eso-cloudflare`;
  - **lo que usa hoy el store compartido:** `shared-keycloak-clients` (Keycloak y users). `shared-ghcr-credentials` ya no lo lee nadie desde el 2026-12-08. Un ExternalSecret mezcla los dos stores con `dataFrom[].sourceRef.storeRef`;
  - **una excepción, `ors`:** lee `platform-r2-*`, porque el token de R2 es de plataforma y no de ORS. Su ExternalSecret `r2-runtime` extrae el JSON `platform-r2-runtime`, que tiene `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` y `R2_BUCKET`;
  - **el controller de ESO no tiene GSA.** Si se compromete, igual expone todo, porque puede pedir tokens de cualquier KSA.
- **Cómo se juntan:** el pod une las dos fuentes con `envFrom`. `configMapGenerator` no puede leer Secrets del cluster.

GCP Secret Manager ya está probado en `pde`, pero se va con el crédito el día 91.

### Cluster

GKE Standard **zonal**, reusando el módulo de Terraform del proyecto `pde`: VPC, subnet con rangos secundarios, Workload Identity, node pool aparte y el binding KSA↔GSA para ESO. Autopilot se descartó porque es regional y cobra por los requests de cada pod. Los arreglos pendientes del módulo están en [[open-items]], sección "Despliegue k8s (`sidehq/infra`)".

**Privado desde el 2026-12-02:**
- **Nodos sin IP pública:** `private_cluster_config` con `enable_private_nodes` y `enable_private_endpoint` (Sonar S6404).
- **`kubectl` por el endpoint DNS de GKE, autenticado con IAM:** `gcloud container clusters get-credentials <cluster> --zone <zona> --dns-endpoint`. No hay allowlist de IPs.
- **Salida por Cloud NAT con IP estática reservada** (`<name>-nat`, output `cluster_nat_ip`): asignación dinámica de puertos y logs solo de errores. Las APIs de Google van por Private Google Access, sin pasar por el NAT.
- **Flow logs en la subnet:** 10 min, muestreo de 0,5 (Sonar S6258).
- **Dataplane V2 (`ADVANCED_DATAPATH`):** sin él, GKE ignora las NetworkPolicies. Cambiarlo obliga a recrear el cluster.
- **Shielded nodes:** Secure Boot y monitoreo de integridad.
- **No hay reglas de entrada:** el tunnel solo sale y la VPC niega lo entrante por defecto, así que no hace falta abrir los rangos de Cloudflare.

### Terraform

Desde el 2026-11-11 está escrito y validado con `terraform validate` en el contenedor `hashicorp/terraform:1.17.2`, porque el devcontainer no tenía `terraform`. Desde el 2026-12-28 (`app` #62) lo instala, fijado en 1.17.2; `gcloud` sigue faltando. Desde el 2026-12-29 están aplicados los 5 projects de Neon; GCP y Cloudflare, todavía no.

- **Una raíz en `terraform/`**, con un solo `init` y un solo state. Los providers se configuran solo ahí:
  - `google` por ADC, sin key JSON;
  - `neon` por `NEON_API_KEY`;
  - `cloudflare` por `CLOUDFLARE_API_TOKEN`.
  Los módulos solo declaran `required_providers`. Los valores van en `terraform.tfvars`, ignorado por git; el `.example` es público.
- **State:** el bucket de R2 que lo guarda se crea a mano, fuera de Terraform, con un token limitado a ese bucket. Desde el primer `apply` definitivo, el state va siempre a R2, en todas las corridas: automáticas, manuales o desde una máquina local. Desde el 2026-12-29 (`infra` #14) el backend está en `providers.tf` con las keys vacías: en local se completan con `terraform init -backend-config=r2.s3.tfbackend` (ignorado por git) y en CI con flags. Un `profile` en ese archivo gana sobre las `AWS_*` del entorno, que el devcontainer ya trae para analytics; `AWS_PROFILE` no.
- **GitHub Actions** (planeado, todavía sin workflows):
  - `plan` en el PR;
  - `apply` automático al mergear, filtrado por `paths: terraform/**` para que los bumps de digest no lo disparen, más un disparo manual;
  - `destroy` solo manual, detrás de un Environment con aprobación;
  - `concurrency` para serializar las corridas, y GCP por OIDC con Workload Identity Federation, sin key JSON.
- **`gke`** (adaptado de `pde`, sin Cloud SQL ni Airflow): submódulos `services`, `network`, `cluster` e `identity`.
  - CIDR: nodos `10.10.0.0/24`, pods `10.20.0.0/20` y services `10.30.0.0/22`.
  - 64 pods por nodo, que en GKE es un /25 por nodo.
  - Nodos `spot` con una cuenta propia (`roles/container.defaultNodeServiceAccount`). Desde el 2026-12-13 (`infra` #10) son 4 en dos pools, definidos en el mapa `node_pools`: `medium` con 2 `e2-standard-4` y `small` con 2 `e2-standard-2`.
  - Managed Prometheus apagado en `monitoring_config`: las métricas las junta kube-prometheus-stack.
  - Workload Identity con `GKE_METADATA`. El módulo `identity` recibe un mapa `{ namespace, secret_prefix }` y crea una GSA `eso-<app>` por entrada (keycloak, users, catalog, properties, analytics, ors, cloudflare y shared), con `secretAccessor` condicionado a su prefijo. Una validación exige que el prefijo termine en `-`.
- **`neon`:** un `neon_project` por servicio, porque las cuotas del plan Free son por project.
  - Las bases se llaman como en dev y la branch es `main`.
  - `history_retention_seconds = 21600`, porque el plan Free solo guarda 6 horas.
  - Las URIs con credenciales salen como output sensitive y quedan en el state. Cambian al recrear un project.
  - Desde el 2026-12-29 (`infra` #14) la raíz escribe un secreto `<servicio>-db` por base en Secret Manager, con las variables que lee cada servicio. Convierte `postgres://`, que SQLAlchemy rechaza, en `postgresql://`; Keycloak recibe JDBC, usuario y contraseña. No hay que crearlos a mano: el `apply` falla si existen.
  - Esos secretos dependen del módulo `gke`, así que `-target=module.neon` crea las bases sin escribirlos.
  - Se aplica sin GCP ni Cloudflare con `-target=module.neon`, o un solo project con `-target='module.neon.neon_project.this["catalog"]'`.
  - Cambiar `region_id` o la key de `databases` destruye el project con sus datos y crea otro.
- **`cloudflare/r2`:** `profile-photos`, `property-images` y `properties`. El del modelo del AVM salió de Terraform el 2026-12-29 (`infra` #14): se crea a mano, como el de seeds (`neon-seeds`) y el del tfstate.
  - Públicos: `img.` con TTL largo, porque las keys tienen UUID, y `avatars.` con TTL corto, porque la foto se sobrescribe en la misma key.
  - CORS de `PUT` desde `app.` donde el navegador sube con URL presignada.
  - Un solo `cloudflare_ruleset` de caché, porque la zona admite uno por fase.
- **`cloudflare/front`:** proyecto de Pages sin fuente de Git, con el dominio `app.` y su CNAME. El deploy lo hace el workflow del front en `app` con `wrangler pages deploy` ([[dev-workflow]]).
- **`cloudflare/tunnel` (2026-12-08):** el tunnel `side-edge` gestionado desde Cloudflare.
  - Ingress: `api.<dominio>` → `http://envoy-edge.envoy-gateway-system:80`, y `http_status:404` para todo lo demás.
  - El CNAME `api.` va con proxy hacia `<tunnel-id>.cfargotunnel.com`.
  - La raíz escribe el token en el secreto `cloudflare-tunnel-token` de Secret Manager, de donde lo lee ESO. El token queda en el state. Los otros secretos que crea Terraform son los `<servicio>-db`.
- **`cloudflare/tls` (2026-12-08):** el TLS de la zona: `ssl = strict`, `always_use_https`, TLS 1.2 como mínimo y HSTS (6 meses, `include_subdomains`, `nosniff`, sin `preload`).
  - El certificado del borde es el Universal SSL de Cloudflare. En el cluster no hay certificados: el tunnel va cifrado, y de `cloudflared` al pod el tráfico va en HTTP plano dentro de la red de pods.
  - `strict` no afecta al tunnel; solo aplica a Pages y R2.
- **`cloudflare/access`:** Zero Trust Access solo delante de `api.<dominio>/<ms>/v1/admin/*`, una regla por cada prefijo de `api_prefixes` (los 4 servicios). La ruta `/admin` del SPA navega en el cliente y nunca pasaría por Access.
  - `options_preflight_bypass` deja que el CORS de FastAPI responda el preflight.
  - La cookie es `HttpOnly` y `SameSite=Lax`, y como `app.` y `api.` son el mismo sitio, viaja sola en los `fetch`.
- **`maps`:** una key nueva de Maps, restringida a `https://app.<dominio>/*` y a `maps-backend` y `places`. La vieja está en el historial de git y hay que rotarla.

## Claims

- La rama `infra/k8s` sigue existiendo en `sidehq/app` con el chart genérico en `k8s/charts/microservice/` (`git show origin/infra/k8s:k8s/charts/microservice/Chart.yaml`).
- El servicio `develop` del compose monta la raíz del repo en `/workspace` ([docker-compose.yml](docker-compose.yml)).
- Los 4 Dockerfiles del backend levantan uvicorn en el puerto 8000 ([users Dockerfile](backend/users-service/Dockerfile)).
- Los 4 Dockerfiles del backend corren como `USER 10001:10001` y arrancan con `/app/.venv/bin/uvicorn` ([users Dockerfile](backend/users-service/Dockerfile)).
- Los `alembic.ini` de los 4 servicios usan `script_location = %(here)s/migrations` ([users alembic.ini](backend/users-service/src/app/alembic.ini)).
