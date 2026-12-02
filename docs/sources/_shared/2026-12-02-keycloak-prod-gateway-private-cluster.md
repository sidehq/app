---
title: Keycloak para prod, entrada por tunnel y Gateway API, NetworkPolicies y cluster privado con NAT
captured-from: conversation
captured-on: 2026-12-02
participants: [author, claude]
---

## Context
Antes de empezar con Argo se revisó qué faltaba en `platform/` de `sidehq/infra` (rama `feat/k8s-keycloak-gateway`). Keycloak seguía en `start-dev` y sin secrets, `cloudflared` estaba vacío y no había entrada al cluster ni NetworkPolicies. Además, Sonar marcaba issues de resources y de Terraform.

## Key conclusions
- **Keycloak listo para prod:**
  - dos ExternalSecrets con el SecretStore del namespace:
    - `keycloak-db`, que sale de `keycloak-db` en Secret Manager y trae `DATABASE_KEYCLOAK_URL` (JDBC de Neon), `DATABASE_KEYCLOAK_USERNAME` y `DATABASE_KEYCLOAK_PASSWORD`. Keycloak solo lee `KC_DB_*`, así que el Deployment hace el puente con `secretKeyRef`;
    - `keycloak-secret`, que sale de `keycloak-admin` y trae `KC_BOOTSTRAP_ADMIN_USERNAME`, `KC_BOOTSTRAP_ADMIN_PASSWORD`, `KC_ADMIN_SECRET` y `KC_AUTH_SECRET`;
  - `start --import-realm` en vez de `start-dev`. Sin imagen propia, el build corre al arrancar: en local quedó listo en 34 s y la capa escribible ocupa 163 MB;
  - imagen fijada por digest, con startup, readiness y liveness probes en el puerto 9000;
  - requests `250m/768Mi` y limits `1/1Gi`. Usa ~570 MiB en reposo y llegó a 620 MiB con 200 logins concurrentes, sin OOM;
  - el ConfigMap `keycloak-config` tiene `KC_DB`, `KC_HEALTH_ENABLED`, `KC_HTTP_ENABLED`, `KC_HOSTNAME` y `SEED_BASE_URL` (el último con `override-me`).
- **Keycloak sigue sin ruta pública (ADR-0010):**
  - el navegador no le habla: el login es un password grant que users-service hace por dentro del cluster. El seed de R2 es tráfico de salida, no de entrada;
  - `KC_HOSTNAME=http://keycloak.keycloak:8080`: el issuer y el `iss` de los tokens son la URL interna, y los `KC_ISSUER` de los overlays deben usarla. Sin `KC_PROXY_HEADERS`;
  - la consola va por `kubectl port-forward -n keycloak svc/keycloak 8080` con `127.0.0.1 keycloak.keycloak` en `/etc/hosts`. `KC_HOSTNAME_ADMIN=http://localhost:8080` no sirve: el form de login del realm master hace POST a `KC_HOSTNAME`. El puerto local tiene que ser el 8080, que el devcontainer ocupa en `127.0.0.1`;
  - con Dataplane V2 de GKE no hay policies L7, así que la regla de "solo `/certs`" para catalog, properties y analytics queda en L4 (puerto 8080).
- **Entrada al cluster: `cloudflared` → Envoy Gateway → HTTPRoutes:**
  - Gateway API con Envoy Gateway v1.10.0 (Helm), en lugar de un Ingress controller. El de GKE crea un Load Balancer de Google, que cuesta y es público. Envoy Gateway separa el control plane del proxy, así que el pod que recibe el tráfico no tiene token de la API;
  - `platform/envoy-gateway/gateway.yaml`:
    - `EnvoyProxy` `edge` con resources, un `patch` que le pone limits al sidecar `shutdown-manager` y el Service fijo `envoy-edge` (ClusterIP), que es el destino del tunnel;
    - `GatewayClass` `envoy`;
    - `Gateway` `edge` con un listener HTTP en el 80 (10080 en el pod), que solo admite rutas de namespaces con el label `gateway-access: "true"` (los 4 microservicios);
  - `cloudflared` 2026.11.0, con digest, en su propio namespace `cloudflare`. El token llega por ESO desde `cloudflare-tunnel-token`, con una identidad nueva `cloudflare` de prefijo `cloudflare-` en `workload_identities`;
  - en k3s, el proxy usa ~17 MB y el controlador ~40 MB.
- **NetworkPolicies en `platform/network-policies/`, un archivo por namespace:**
  - los 4 microservicios solo reciben tráfico del Envoy del Gateway, más los flujos internos que existen en el código: properties → users y catalog;
  - `keycloak` no recibe del Gateway: solo los 4 servicios en el 8080 y su propio namespace (el Job de init);
  - `platform`: Redis solo para los 4 servicios y Kafka solo para analytics. `ors`: solo catalog;
  - `cloudflare`: sin ingress. El egress solo permite DNS, el edge de Cloudflare (7844 TCP/UDP y 443, fuera de rangos privados) y el Envoy en el 10080. El tunnel no puede llegar directo a un Service;
  - en `envoy-gateway-system` solo se restringe el proxy, para no romper el xDS ni el webhook del controlador;
  - se validó en k3s con enforcement: el tunnel llega solo vía Envoy, y `default` → cualquier namespace, properties → Kafka y users → ORS quedan bloqueados.
- **Requests y limits en todos los contenedores, incluidos `ephemeral-storage` e initContainers** (Sonar S6864/S6873/S6892/S6897/S6870). El limit de `ephemeral-storage` tiene que cubrir los `emptyDir` del pod, porque kubelet los suma al límite del pod.
- **Cluster privado (`terraform/gke`):**
  - nodos sin IP pública y endpoint por IP solo privado (`private_cluster_config`, S6404);
  - `kubectl` por el endpoint DNS de GKE, autenticado con IAM (`get-credentials --dns-endpoint`), sin allowlist de IPs;
  - Cloud NAT con IP estática reservada (`side-nat`) para toda la salida, con asignación dinámica de puertos y logs solo de errores;
  - Private Google Access en la subnet y flow logs (10 min, muestreo 0,5; S6258);
  - Dataplane V2 (`ADVANCED_DATAPATH`); sin él, GKE ignora las NetworkPolicies. Obliga a recrear el cluster;
  - Shielded nodes: Secure Boot y monitoreo de integridad;
  - no hace falta abrir entrada a los rangos de Cloudflare: el tunnel solo sale y la VPC niega lo entrante por defecto.
- `local/scripts/01-cluster.sh`: los `curl` llevan `--proto '=https' --tlsv1.2` (Sonar S6506).

## Open questions
- Si el endpoint DNS combinado con `enable_private_endpoint` funciona sin más ajustes; se confirma en el primer `apply`.
- `remove_default_node_pool` está deprecado desde GKE 1.36.4 (la alternativa es `initial_node_count = 0`), pero la versión del cluster no está fijada.

## Next steps
- Crear en Secret Manager `keycloak-db`, `keycloak-admin` y `cloudflare-tunnel-token`.
- El tunnel y su config (destino `http://envoy-edge.envoy-gateway-system:80`) en `terraform/cloudflare`.
- Valores de Helm del controlador de Envoy Gateway (trae 256Mi de request y no tiene limit de CPU), cuando se haga lo de Argo.
- HTTPRoutes de los microservicios y `KC_ISSUER` interno en sus overlays.
