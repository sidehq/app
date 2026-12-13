---
title: Front — variables al compilar desde el Environment de GitHub y las URLs de la API por prefijo
captured-from: conversation
captured-on: 2026-12-08
participants: [author, claude]
---

## Context
Quedaba pendiente validar el punto del front que abrió [2026-12-05-backend-image-push-ghcr.md](2026-12-05-backend-image-push-ghcr.md): si hacía falta una imagen por entorno o un `config.js` en runtime para las `VUE_APP_*`. Con la forma de la API ya decidida, también se pueden fijar los valores de las URLs.

## Key conclusions
- **El front no entra en el esquema de imágenes del back.** Va a Cloudflare Pages con `wrangler pages deploy`, sin imagen. El Dockerfile del front, que levanta el servidor de desarrollo, es solo para dev local.
- **Las `VUE_APP_*` se fijan al compilar, y alcanza con eso.** Ni imagen por entorno ni `config.js`: eso solo hace falta cuando el mismo artefacto se despliega en varios entornos, y aquí hay uno solo. Se confirma lo que decidió [2026-10-17-front-delivery-ci-cd-and-cloudflare-terraform.md](2026-10-17-front-delivery-ci-cd-and-cloudflare-terraform.md): los valores van en el Environment `production` de GitHub.
- **Las variables de entorno del proyecto de Pages no sirven con `wrangler pages deploy`.** Solo aplican cuando Pages compila desde Git o en Functions. Al subir un `dist/` ya construido, los valores tienen que estar en el paso de build de Actions.
- **En el front no hay secretos posibles:** todo lo que entra al build queda en el bundle. La key de Maps se protege restringiéndola por referrer en GCP, no escondiéndola.
- **Valores de las URLs:** `VUE_APP_<SERVICIO>_URL=https://api.<dominio>/<ms>`, con los prefijos `/users`, `/catalog`, `/properties` y `/analytics`. `VUE_APP_AVM_URL` apunta a `/analytics`, porque AVM es analytics. El código no cambia: `config/index.ts` ya usa `/api/<servicio>` como fallback, con el mismo esquema que el proxy de dev.
- **El front tiene que llamar siempre a los paths exactos.** Si FastAPI arma una redirección (por ejemplo `redirect_slashes`), el `Location` sale sin el prefijo y con `http://`.

## Open questions
- Ninguna sobre las variables. El workflow del front todavía no existe.

## Next steps
- Workflow del front:
  - en el PR: `lint:check`, `typecheck` y `build`;
  - en push a `main`: build con el Environment `production` y `wrangler pages deploy`, con un token limitado a *Pages: Edit*.
- Cargar en el Environment `production` las 4 URLs de la API (`USERS`, `CATALOG`, `PROPERTIES` y `AVM`) con el dominio real. `VUE_APP_IPAPI_URL` es externa y queda igual.
