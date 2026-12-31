---
title: Neon con Terraform, Job de migración corregido y Job de seed desde R2
captured-from: conversation
captured-on: 2026-12-28
participants: [author, claude]
---

## Context
Se revisó qué falta para tener datos en Neon antes de la demo. El proyecto se va a recrear varias veces mientras se estabiliza, así que el seed tiene que ser automático y no un paso a mano.

## Key conclusions
- **Dumps:**
  - los 4 de `infra/seeds/` cargan sin errores sobre las migraciones actuales: 14.001 cuentas, 1.202 barrios, 40.409 POIs y 18.233 propiedades; las bases quedan en 54 MB (catalog), 39 MB (properties) y 14 MB (users);
  - todos los dueños, barrios y ciudades que usan las propiedades existen en las otras bases;
  - son dumps `--data-only` con el `COPY` adentro, no CSV. Analytics y Keycloak no tienen seed;
  - traen una cuenta personal, datos de contacto de terceros en descripciones y emails en los errores de `bulk_jobs`: hay que limpiarlos antes de subirlos;
  - ninguna propiedad tiene fotos ni `ml_estimated_price`, las 3 promociones están vencidas y las cuentas no pueden iniciar sesión en un Keycloak nuevo.
- **Migraciones:** el comando del Job fallaba en 3 de los 4 servicios.
  - catalog y analytics: `env.py` importa `models`, que solo se encuentra desde `src/app`. Se arregla con `workingDir: /app/src/app` en `migration-job.yaml`;
  - properties: ninguna migración creaba PostGIS. Se agregó `CREATE EXTENSION IF NOT EXISTS postgis` al inicio de `9d80aa711364`. Las bases ya migradas no la vuelven a correr;
  - con los dos cambios, los 4 llegan a head en bases vacías, con el usuario y el disco de solo lectura del Job.
- **Job de seed (`templates/seed/`, un Component de Kustomize):**
  - lo usan users, catalog y properties; corre en la wave `1`, después de la migración (wave `0`);
  - un initContainer con `curl` baja los dumps a `/tmp` y un contenedor `postgres:17` los carga con `psql`. La imagen de los servicios no trae ninguno de los dos;
  - cada overlay declara `SEEDS` con pares `archivo:tabla` y la clave de `service-secrets` con la URL de su base;
  - si la tabla ya tiene filas, salta el dump. Cada dump va en una transacción y antes se verifica el `.gz`, así que un corte no deja datos a medias;
  - comparte wave con el Deployment para que un fallo de R2 no frene un deploy;
  - los parches de `kind: Job` ahora llevan nombre, porque sin él renombraban los dos Jobs.
- **R2:**
  - los tokens se limitan por bucket, no por carpeta, y solo con los permisos Object Read u Object Read & Write. Por carpeta solo se puede con credenciales temporales;
  - los seeds van en un bucket privado propio, en la raíz, con un token Object Read only para el Job;
  - las claves van en el secreto `shared-r2-seeds` de Secret Manager: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` y `R2_BUCKET`;
  - los primeros 100.000 buckets no se cobran; el free tier da 10 GB, 1 millón de operaciones clase A y 10 millones de clase B al mes;
  - el token de `.env.local` responde 401, así que `make bootstrap` falla hasta renovarlo.
- **Neon:**
  - son 5 proyectos con una base cada uno, no uno con 5 bases;
  - se aplica por separado con `terraform apply -target=module.neon`, o un solo proyecto con `-target='module.neon.neon_project.this["catalog"]'`;
  - el primer `apply` real creó el proyecto catalog, que después se destruyó. El state fue local, por ser una prueba;
  - "Primary" en la consola es el compute, no el nombre de la base.
- **Región: Virginia.** GKE en `us-east4` y Neon en `aws-us-east-1`. Medido desde la máquina del autor, conectar a AWS toma ~95 ms a Virginia y ~135 ms a São Paulo, al revés de lo que decía el wiki.
- **Devcontainer:** se agregó la feature oficial de Terraform, fijada en 1.17.2, sin tflint ni terragrunt. Un rebuild borra los venvs de `~/.venvs`.

## Open questions
- Configurar el backend del state en R2 antes del `apply` definitivo.
- Las URLs de Neon cambian al recrear un proyecto y Terraform solo las deja como output. Falta que las escriba en Secret Manager.
- El seed no se probó contra R2, Neon ni un cluster reales.
- No se confirmó que los seeds estén en R2, por el 401.

## Next steps
- Limpiar los dumps, subirlos al bucket y crear `shared-r2-seeds`.
- Usar la URL directa de Neon para migrar y sembrar, no la del pooler.
- Tras recrear Neon sin cambios en git, dar Sync a mano en Argo para que corran la migración y el seed.
