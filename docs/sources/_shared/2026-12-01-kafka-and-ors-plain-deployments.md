---
title: Kafka y ORS como Deployments planos con emptyDir, sin operadores
captured-from: conversation
captured-on: 2026-12-01
participants: [author, claude]
---

## Context
Se siguió con `platform/` en `sidehq/infra` (rama `feat/k8s-manifests`, todavía sin commit). Keycloak y Redis se dieron por buenos. Faltaban Kafka, que antes iba con Strimzi, y ORS, que antes iba con un PVC para los grafos. Se probaron las dos imágenes reales en contenedores desechables con root de solo lectura y UID no root.

## Key conclusions
- **Kafka sin Strimzi:**
  - un Deployment stateless con los datos en un `emptyDir`. Perder mensajes al recrearse el pod se acepta: lo cubren un batch job con cron y un procesamiento idempotente. El consumer de analytics ya usa `auto.offset.reset: earliest` y commit manual;
  - el `emptyDir` sobrevive a los reinicios del contenedor, pero no a la recreación del pod (rollout, actualización del nodo, nodo spot).
- **`platform/kafka/deployment.yaml`:**
  - imagen `apache/kafka:4.3.2` con digest, en KRaft con un solo nodo (`broker,controller`) y un `CLUSTER_ID` fijo;
  - `strategy: Recreate`: con RollingUpdate habría dos brokers con el mismo `node.id` detrás del Service;
  - `enableServiceLinks: false`: la imagen convierte todo `KAFKA_*` en config, y el Service `kafka` inyectaría `KAFKA_PORT` y otras;
  - `advertised.listeners` con la IP del pod (downward API). Los clientes entran por el Service `kafka:9092` y el manifiesto no queda atado al namespace;
  - `auto.create.topics.enable=false` y `offsets.topic.num.partitions=1`;
  - los topics (`listing-created`, `price-predicted`, `listing-created-dlq`) se crean en un `postStart` con `--if-not-exists`, porque viven en el `emptyDir` y un hook de Argo no corre si el pod se recrea fuera de un sync. librdkafka no crea topics al suscribirse. El `postStart` corre con `KAFKA_HEAP_OPTS=-Xmx128m` para no heredar el heap del broker;
  - retención de 24 h o 128Mi por partición, con segmentos de 32Mi y `sizeLimit` de 1Gi. Si el `emptyDir` pasa su `sizeLimit`, kubelet desaloja el pod;
  - el entrypoint escribe el config en `/opt/kafka/config`, que va en un `emptyDir`; los logs van a `/tmp` con `LOG_DIR`;
  - heap de `-Xms512m -Xmx512m`, requests 250m/768Mi y limits 1/1Gi. En reposo usa ~296MiB.
- **`local/scripts/02-plataforma.sh`:** se quitó Strimzi. Solo queda CNPG como operador.
- **ORS en su propio namespace `ors`:**
  - imagen `openrouteservice/openrouteservice:v10.1.1` con digest, en vez de `nightly`;
  - un initcontainer `curlimages/curl` baja `runtime/infra/ors/files/bogota.osm.pbf` del bucket privado de R2 con `curl --aws-sigv4 "aws:amz:auto:s3"`, sin rclone ni aws-cli. La key sale de `make bootstrap`, que copia `runtime/` a la raíz del repo;
  - un solo `emptyDir` de 1Gi en `/home/ors` (`ORS_HOME` tiene que ser escribible) para el `.pbf`, los grafos (169M) y el caché de elevación (204M). Los grafos se construyen en cada arranque, en 34-40 s en local;
  - el config sale de `ORS_CONFIG_LOCATION=/etc/ors/ors-config.yml`, desde un `configMapGenerator`. El archivo del repo es `ors-config.yaml` y la key del ConfigMap es `ors-config.yml`, porque el entrypoint solo acepta rutas `.yml` y si no carga el config de ejemplo;
  - `Recreate` (dos pods construyendo grafos no caben en el nodo), `enableServiceLinks: false`, root de solo lectura, UID 1000;
  - probes sobre `/ors/v2/health`: startup 10 s × 60, readiness y liveness;
  - Service ClusterIP en 8082. Catalog solo usa `/v2/isochrones/{profile}`.
- **Memoria de ORS:**
  - el `-Xmx6g` del compose nunca se aplicó, porque el entrypoint arma `JAVA_OPTS` con `XMS` y `XMX` (por defecto 1g y 2g);
  - con `XMX=1g` construye y sirve los 3 perfiles. La JVM usa ~1.2g de RSS;
  - quedó con requests 250m/1280Mi y limits 1/1792Mi.
- **JMX de ORS:** el entrypoint siempre abre JMX remoto sin autenticación en el 9001. `ADDITIONAL_CATALINA_OPTS=-Dcom.sun.management.jmxremote.host=127.0.0.1` lo ata a loopback. El conector local, en un puerto aleatorio, tiene `local.only=true` y rechaza a otros pods.
- **Secreto de R2 para ORS:**
  - se llama `platform-r2-runtime` en Secret Manager, porque el token es de plataforma y no de ORS; es un JSON con `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` y `R2_BUCKET`;
  - la identidad `ors = { namespace = "ors", secret_prefix = "platform-r2-" }`: la GSA `eso-ors` solo lee `platform-r2-*` y no otros `platform-*`;
  - `platform/ors/eso.yaml` lleva la KSA `eso-ors`, el SecretStore y el ExternalSecret `r2-runtime` (`dataFrom.extract`).
- **Validación:**
  - Kafka: topics creados, re-ejecución idempotente, un mensaje producido y consumido, y producir a un topic inexistente da `UNKNOWN_TOPIC_OR_PARTITION`;
  - initcontainer de ORS contra un S3 desechable: mismo sha256 que el `.pbf` local, y 403 con credenciales malas;
  - sin `.pbf`, ORS termina con error en lugar de colgarse;
  - kubeconform `-strict`: Kafka 2/2, ORS renderizado con kustomize 6/6, namespaces 7/7;
  - `terraform fmt -check` y `validate` pasan.

## Open questions
- **Elevación en ORS:** cada arranque baja 204MB de SRTM de internet. Apagarla (`ors.engine.profile_default.build.elevation: false`) hace que `cycling-regular` ignore las pendientes. La alternativa es subir el caché a R2 y que lo baje el initcontainer.
- **Capacidad del nodo:** con Kafka (768Mi), ORS (1280Mi), Keycloak, Redis y los 4 servicios (512Mi cada uno), el `e2-standard-2` queda muy justo.
- **Lo que solo se ve en el cluster:** si la IP del pod como listener de Kafka funciona y si los clientes reconectan cuando cambia de IP. Se ve en kind o en el primer `apply`.

## Next steps
- **Commit:** Kafka y ORS en `feat/k8s-manifests` (infra#2), cuando el autor lo apruebe.
- **R2 y Secret Manager:** crear `platform-r2-runtime` con un token de solo lectura limitado al bucket.
- **Catalog:** `ORS_URL=http://ors.ors.svc.cluster.local:8082/ors` en su overlay.
- **`ors-config` duplicado:** existe en `app/infra/ors/config/ors-config.yml` y en `infra/platform/ors/ors-config.yaml`. Decidir cuál es la fuente.
- **`02-plataforma.sh`:** aplica `$K8S_DIR/bootstrap/namespaces.yaml`, que no existe (los namespaces están en `platform/namespaces/`). Ya estaba roto antes de este cambio.
- **El compose:** `JAVA_OPTS` no tiene efecto en el `router`; habría que usar `XMX`/`XMS`.
