---
title: Observabilidad del cluster — kube-prometheus-stack en la wave -2, reglas por componente y 4 nodos spot en dos pools
captured-from: conversation
captured-on: 2026-12-13
participants: [author, claude]
---

## Context
El cluster no tenía métricas ni alertas. Se pidió Prometheus y Grafana como apps de Argo, con reglas para el Gateway y los servicios de plataforma, y corregir el tamaño del cluster en Terraform.

## Key conclusions
- **Node pools (`infra` #10, mergeado).** `terraform/gke` cambia `machine_type`/`node_count` por un mapa `node_pools`: `medium` con 2 `e2-standard-4` y `small` con 2 `e2-standard-2`, todos spot. Managed Prometheus de GKE queda apagado (`monitoring_config`), para no recolectar las métricas dos veces.
- **kube-prometheus-stack 93.11.1 (`infra` #9, mergeado)** es una app de Argo en la wave -2, con ServerSideApply por los CRDs. Así `PodMonitor` y `PrometheusRule` ya existen cuando las apps de plataforma sincronizan en la -1. El namespace `monitoring` solo acepta tráfico desde adentro, salvo el webhook del operador.
- **Componentes apagados por ser GKE gestionado:** etcd, scheduler, controller-manager, kube-proxy y CoreDNS, con sus reglas por defecto. kube-dns queda prendido.
- **Prometheus guarda en un PVC de 10Gi** (`standard-rwo`) con 7 días o 8 GB de retención. Es una excepción al ADR de cluster sin estado: sin el PVC, cada vez que GCP recicla un nodo spot se borra el historial.
- **Grafana no tiene usuario admin** (`GF_SECURITY_DISABLE_INITIAL_ADMIN_CREATION`). Se entra con `kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80` como Editor anónimo; el login está apagado. Evita guardar una contraseña y que el password aleatorio del chart deje la app desincronizada en Argo.
- **Alertmanager no manda las alertas a ningún lado todavía:** se ven en su UI.
- **Cada componente lleva su `monitoring.yaml`** con su PodMonitor y sus reglas. Prometheus entra por NetworkPolicy solo al puerto de métricas.

  | Componente | Alertas |
  |---|---|
  | Gateway `edge` (puerto 19001) | por ruta: sin endpoints sanos, más de 5 % de 5xx y p95 > 1 s, ambas con un mínimo de 3 req/min |
  | cloudflared (2000) | tunnel sin conexiones a Cloudflare |
  | Keycloak (9000) | logins con error por realm, requests esperando conexión a la base, heap > 85 % después del GC |
  | ESO | ExternalSecret sin `Ready` por 15 minutos |
  | Workloads de plataforma (fuera de `*-ms`) | Deployment sin réplicas disponibles, OOMKilled, pods desalojados |

- **Keycloak exporta métricas** con `KC_METRICS_ENABLED`, `KC_FEATURES=user-event-metrics` y los eventos de login.
- **Las alertas genéricas** (CrashLoopBackOff, nodos caídos, la salud de Prometheus) vienen del chart: no se repiten por componente.
- **Validado sin cluster:** `kubeconform` 49/49, `promtool check rules` y `promtool test rules` con casos negativos, `helm template` con límites en todos los contenedores, y `terraform validate`. Los nombres de métricas se verificaron contra el código de cada versión; los de Keycloak, con la imagen corriendo en local.

## Open questions
- El destino de las alertas: Discord, Slack, Telegram o email. Falta también un Watchdog externo para enterarse si se cae el cluster entero.
- Exponer Grafana por el tunnel con Access, más adelante.

## Next steps
- `terraform apply` de GKE. El pool actual se reemplaza por los dos nuevos y los pods se reprograman; hasta entonces, el stack de monitoreo puede quedar en `Pending` por falta de capacidad.
- Exporters de Redis y Kafka; métricas propias de los microservicios en un puerto aparte (las escribe el autor); dashboards de Envoy y de tasa, errores y latencia por servicio.
- Métricas de Argo: requieren un upgrade de Helm por break-glass.
