---
title: Salida de backend-common a main (PRs apilados, CI) y búsqueda de barrios en el admin
captured-from: conversation
captured-on: 2026-12-28
participants: [author, claude]
---

## Context
`backend-common` (logging, errores base, Redis, storage y auth) se mergeó a `main` en PRs apilados: #56, #60, #58 y #59. En el camino salieron problemas de proceso y de CI. Después se revisó cómo funciona la búsqueda de la tab Barrios del panel admin.

## Key conclusions

**Imágenes**
- Los Dockerfiles instalan en dos pasos: terceros con `uv sync --no-build` (solo wheels) y después el wheel de `backend-common`, construido aparte. SonarCloud marcaba la falta de `--no-build`.
- Consecuencia: una dependencia que no publique wheel rompe el build de la imagen. El CI de los PRs no construye imágenes, así que se ve recién en `main`.
- `hiredis` llega a catalog y properties por el extra `redis[hiredis]` de la lib; users ya lo tenía. Se decidió dejarlo.

**Scaffold**
- `create_ms.sh` generaba su propio `BaseError`; el handler de un servicio nuevo no habría atrapado los errores de la lib. Ahora importa el de `backend_common` y declara `backend-common[redis,auth]`.

**PRs apilados**
- El #57 se mergeó contra `refactor/shared-lib-logging` cuando esa rama ya estaba en `main`, así que sus cambios no llegaron. Un PR mergeado no se reabre: se abrió el #60 con la misma rama contra `main`.
- GitHub cambia la base de un PR apilado solo si se borra la rama del anterior. Para evitar el error, los PRs restantes se apuntaron a `main` y se mergearon en orden; mientras tanto el diff muestra también los cambios de los anteriores.
- Un cambio en la rama de abajo se propaga hacia arriba con merges, sin force push.

**CI**
- Dos corridas simultáneas del mismo commit: la regla de concurrencia cancela una y sus `back-ci-ok` / `front-ci-ok` quedan en rojo, aunque la otra pase. Se arregla relanzando la cancelada.
- `ruff-action` descarga su lista de versiones de GitHub en cada job. En el push del #59 respondió 503, el lint de catalog falló sin correr ruff y no se publicaron imágenes. Se arregló con "Re-run failed jobs". Por una sola falla no se cambia el workflow.
- `main` pide una aprobación: "Blocked" con los checks en verde es por eso.

**Búsqueda de barrios (admin)**
- No es fuzzy: es un `LIKE '%texto%'` sobre `search_name`, sin tildes y en minúsculas. Con la base local (1202 barrios), `usaquen` da 3 resultados, `usaqen` da 0 y `norte chapinero` da 0.
- No hay debounce en el front, como decía el wiki: el texto queda en un borrador hasta Enter o "Aplicar".
- Solo existe en la tab Barrios. Localidades ya tiene `search_name`; países y divisiones no.
- La petición la dispara el `watch` de `useUrlFilters` sobre la URL. Al cambiar las filas, `useRowSelection` conserva el barrio elegido si sigue en la lista y si no toma el primero, lo que dispara el GET del detalle.
- `search_term` no tiene tests en el backend, y `pg_trgm` no está instalado en la base local.

## Open questions
- ¿Se lleva la búsqueda a localidades con el mismo `LIKE`? ¿Hace falta tolerar typos (`pg_trgm`)?

## Next steps
- Probar un login completo desde el front: el cambio de auth está en `main` y ese flujo no se probó.
