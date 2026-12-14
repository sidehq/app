---
title: CORS y cookie Secure por variable de entorno, con los valores de local por defecto
captured-from: conversation
captured-on: 2026-12-14
participants: [author, claude]
---

## Context
Los orígenes CORS estaban fijos en código en los 4 servicios y la cookie de sesión de users salía sin `Secure`. Con el front en `app.<dominio>` y la API en `api.<dominio>`, eso bloqueaba el deploy. Se buscó que local siguiera igual sin configurar nada.

## Key conclusions
- **`CORS_ORIGINS`** es una lista separada por comas que se lee en `core/config/settings.py` de cada servicio. Si no está, valen `http://localhost:8080` y `http://127.0.0.1:8080`. Analytics, que solo tenía `localhost`, queda como los demás.
- **`COOKIE_SECURE`** se lee en users y por defecto es `false`. `api/http/cookies.py` la aplica al setear y al borrar las cookies; se quitó el parámetro `secure`, que nadie pasaba.
- **No hace falta `Domain`:** los 4 servicios cuelgan de `api.<dominio>/<ms>`, así que una cookie host-only con `path=/` llega a todos, y `app.` y `api.` son el mismo sitio para `SameSite=Lax`.
- **En `infra`:** `CORS_ORIGINS=https://app.override-me.dev` en los 4 `config.env` y `COOKIE_SECURE=true` en el de users.
- **El orden de merge no importa:** la imagen actual ignora las variables y la nueva sin ellas se comporta como antes.
- **Riesgo aceptado:** si en prod falta la variable, el servicio arranca igual y el navegador bloquea por CORS; no abre nada, porque solo quedan permitidos orígenes `localhost`.

## Next steps
- Push y PR de `app` `fix/cors-and-cookie-from-env` y de `infra` `feat/cors-and-cookie-config`. Chocan con el PR de logging (`app` #53) en los 4 `main.py`.
- Al mergear, cerrar los open items de CORS fijo, cookies y CORS en el dominio público, y la cookie sin `Secure`.
