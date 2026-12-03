---
title: Argo CD con app de apps, dos ApplicationSets y overlays de Kustomize por servicio
captured-from: conversation
captured-on: 2026-12-03
participants: [author, claude]
---

## Context
Con `platform/` listo (infra#4), se armó el CD con Argo en `sidehq/infra` (rama `feat/argo`, apilada sobre `feat/k8s-keycloak-gateway`): el app de apps, las ApplicationSets y los overlays de `services/*` con `configMapGenerator`.

## Key conclusions
- **Bootstrap:** Argo CD 3.6.4 (chart `argo-cd` 10.20.4) se instala a mano con Helm y `argo/bootstrap/values.yaml`, y después se aplica `argo/root-app.yaml`.
  - Los values apagan dex y notifications, ponen resources a todos los componentes y registran el repo OCI `docker.io/envoyproxy`.
  - También agregan el health check de `argoproj.io/Application` en `argocd-cm`: Argo 3.6.4 no lo trae, y sin él las sync-waves entre Applications no esperan.
- **Root app:** lee `argo/` en modo recursivo con `include: {projects/*.yaml,apps/*.yaml,applicationsets/*.yaml}`. Corre en el proyecto `default`.
- **Waves del root app:**

  | Wave | Qué sincroniza |
  |---|---|
  | -5 | AppProjects |
  | -4 | Application `namespaces` (ahora incluye `external-secrets`) |
  | -3 | Application `network-policies`: ningún workload arranca sin sus policies |
  | -2 | `external-secrets-operator` (chart 2.15.0) y `envoy-gateway-controller` (v1.10.0, OCI). Ambos con resources y `ServerSideApply=true`, porque los CRDs no caben en un apply del lado del cliente |
  | -1 | ApplicationSet `platform` |
  | 0 | ApplicationSet `microservices` |

- **AppProjects:**
  - `platform`: todos los recursos de cluster, cualquier namespace menos `argocd`, y como fuentes este repo y los charts de ESO y Envoy Gateway.
  - `services`: solo los namespaces `*-ms`, ningún recurso de cluster, y una lista cerrada de kinds (ConfigMap, Service, ServiceAccount, Deployment, Job, ExternalSecret, SecretStore y HTTPRoute). Se comprobó que rechaza una NetworkPolicy.
- **Una sola ApplicationSet por grupo,** con generador de directorios de git y `goTemplate`:
  - `platform` genera una app por carpeta de `platform/*`, menos `namespaces` y `network-policies`. Cada carpeta tiene su `kustomization.yaml` con su `namespace:`. `envoy-gateway` es la excepción: lleva el namespace en cada manifiesto, porque Kustomize se lo pondría al `GatewayClass`;
  - `microservices` genera una app por carpeta de `services/*`, en el namespace `<carpeta>-ms`;
  - las dos llevan `prune`, `selfHeal`, `PruneLast=true`, retry (5 intentos, de 10 s a 3 min) y `preserveResourcesOnDeletion`.
- **Overlays de `services/<ms>`:**
  - la base es `templates/microservice`. Los patches renombran el Deployment, el Service, el contenedor y el Job (`<ms>-migrate`), y `labels` con `includeSelectors` fija `app.kubernetes.io/name`;
  - `images:` apunta a `ghcr.io/sidehq/<ms>-service` con `newTag: override-me` hasta que el CI publique;
  - el ConfigMap `service-config` sale del `config.env` del overlay. `shared/` es un Component de Kustomize que le hace `behavior: merge` con `platform.env`, porque los generadores del component corren después de los del overlay. Esto resuelve el bloqueo de `LoadRestrictionsRootOnly`;
  - `platform.env` lleva `REDIS_URL` (`redis.platform`), `KC_ISSUER` y `KC_JWKS_URL` internos (`keycloak.keycloak:8080`), `OIDC_AUDIENCE` y `ADMIN_ROLE`;
  - los `config.env` solo tienen las claves no secretas que el código lee, con los hosts del cluster (`ors.ors:8082`, `catalog.catalog-ms:8000`, `users.users-ms:8000`). Los dominios y R2 quedan en `override-me`.
- **Secrets por servicio:**
  - KSA `eso-<ms>`, SecretStore `gcp-secret-manager` y ExternalSecret `service-secrets`, que extrae el JSON `<ms>-secrets`. Las claves del JSON se llaman igual que la variable que lee el servicio (`DATABASE_URL` o `DATABASE_<SVC>_URL`, storage, SMTP, `MAPBOX_API_KEY`);
  - la base inyecta el Secret con `envFrom`. Desaparecen el placeholder `OVERRIDE_ME` y la clave `database-url`.
- **Secrets compartidos por el ClusterSecretStore:**
  - `shared-keycloak-clients` (`KC_ADMIN_SECRET` y `KC_AUTH_SECRET`) lo leen users (`dataFrom` con `sourceRef.storeRef`) y `keycloak-secret`. Ahora `keycloak-admin` solo tiene el admin bootstrap;
  - `shared-ghcr-credentials` (el `.dockerconfigjson` completo) llega a la base como ExternalSecret `ghcr-credentials`, de tipo `kubernetes.io/dockerconfigjson`.
- **La migración pasa de `PreSync` a un hook `Sync` en la wave 0:**
  - en el primer sync, `PreSync` corre antes de que exista el Secret de ESO, así que la migración fallaría;
  - el orden queda: KSA, SecretStore y ExternalSecrets en la wave -1, la migración en la 0 y el Deployment en la 1.
- **Keycloak:** la config pasa de `config.yaml` a `configMapGenerator` (`keycloak.env`), con hash en el nombre.
- **Validación:**
  - `kustomize build` pasa en las 13 carpetas, y kubeconform con `-strict` da 92 de 92 válidos, con los schemas de Argo y ESO;
  - en k3s con Argo 3.6.4 y un git local, se generaron las 16 apps y se respetaron las waves. El Gateway quedó `Programmed` y Kafka y Redis en Running;
  - con el provider `fake` de ESO, el Secret de users salió con las claves de los dos stores y la migración arrancó después de la wave -1. Llegó a `ErrImagePull`, que es esperado porque la imagen todavía no existe;
  - la prueba encontró un deadlock, ya corregido: la KSA `eso-<ms>` estaba en la wave 0, después del SecretStore que la usa.
- **Comportamiento de Argo a tener en cuenta:** un sync en retry reintenta con la revisión con la que empezó. Un commit nuevo no entra hasta que se agotan los intentos (unos 5 minutos) o se termina la operación.

## Open questions
- analytics: sus `MLFLOW_*` quedan en `override-me`, porque no hay MLflow en el cluster (ADR-0013). Falta decidir de dónde sirve el modelo.
- El worker de Kafka de analytics (`workers/listing_created/consumer.py`) no se despliega: la base solo tiene el web server. Sus `KAFKA_*` y `WORKER_PRINCIPAL` no están en el overlay.

## Next steps
- Crear o reorganizar en Secret Manager: `keycloak-admin` (solo el admin bootstrap), `shared-keycloak-clients`, `shared-ghcr-credentials` y `<ms>-secrets`.
- Que el CI de `app` publique las imágenes y escriba el digest con `kustomize edit set image`.
- Las HTTPRoutes de los servicios, cuando se decida la forma de la API.
