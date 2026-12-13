---
title: CI del front — Vitest en los composables, workflow con lint, typecheck, tests y build, y deploy a Pages con wrangler
captured-from: conversation
captured-on: 2026-12-13
participants: [author, claude]
---

## Context
El front no tenía tests ni CI. Se empezó por los tests de los composables mientras el autor armaba el workflow, y después se sumó el deploy a Cloudflare Pages (PR `app` #50).

## Key conclusions
- **Vitest, no Jest.** Ninguno de los dos necesita una action: el paso es `npm run test`. Jest pedía `ts-jest`, un `moduleNameMapper` para `@/` y un mapeo de axios 1.x (ESM), y se tira si el front migra a Vite. Vitest marca los fallos en el diff del PR con su reporter `github-actions`.
- **Setup:** Vitest 5.1.2 con su propio `vitest.config.mts` (solo el alias `@`, `mockReset` y un setup que mockea `logger`); el build sigue en Vue CLI. `happy-dom` solo en los specs que montan un componente. Vitest 5 pide Node ^22.12 o ^24.
- **Tests en `tests/unit/composables/<dominio>/`**, con `vi.mock` de los módulos de `@/api`, de los stores y de `vue-router`. Los errores de API son `AxiosError` reales, porque los composables los clasifican por `status` y `code`. Helpers: `axiosError`, `withSetup` (para `onMounted`) y `flushPromises`.
- **Primera tanda: 67 tests en 9 composables:** `usePagination`, `useAdminPage`, `useRowSelection`, `useModerateProperty`, `useFeed`, `useResetPassword`, `useChangePassword`, `useReactivateAccount` y `useUrlFilters`. Se comprobó que detectan fallos rompiendo tres composables a propósito.
- **`lint:check` también lintea `tests/`**, y `vue-tsc` ya los revisaba por el `include` del tsconfig.
- **Efectos en el lockfile:** Vitest trae `vite` como peer, `@types/node` pasa de 20 a 26 y `postcss` a 8.5.35. Build y typecheck siguen verdes.
- **Workflow `.github/workflows/frontend.yml`:**
  - `changes`: `paths-filter` sobre `frontend/**` y el propio workflow; una corrida manual cuenta como cambio;
  - `lint_and_test`: `npm ci --ignore-scripts` (SonarCloud S6505), `lint:check`, `typecheck`, `test` y `build` en Node 24;
  - `front-ci-ok`: el check agregado;
  - `cloudflare_push`: solo en `main` (push o manual) y si `lint_and_test` pasó. Corre en el Environment `production`, falla antes del build si falta alguna `VUE_APP_*` o `CLOUDFLARE_PAGES_PROJECT`, y hace `wrangler pages deploy dist --branch=main` con `cloudflare/wrangler-action` v4.1.3 y wrangler 4.169.1 fijados. Un deploy a la vez y sin cancelar.
- **Las `VUE_APP_*` vacías no caen al default:** `config/index.ts` usa `??` y `""` no es nulo, por eso el chequeo previo.
- **`ci-ok` se separa en `back-ci-ok` y `front-ci-ok`:** con el mismo nombre en los dos workflows, un ruleset que pidiera `ci-ok` podía darse por cumplido con el del backend. El ruleset `main` todavía no exige checks.
- **El SPA no necesita `_redirects`:** `public/` no tiene `404.html`, así que Pages sirve `index.html` en cualquier ruta.

## Open questions
- `useFeed.loadPrev` pone `loading` en `false` sin haberlo puesto en `true`; ningún test fija ese comportamiento.

## Next steps
- En el Environment `production` de `sidehq/app`: restringir *Deployment branches* a `main`; secrets `CLOUDFLARE_API_TOKEN` (solo *Pages: Edit*) y `CLOUDFLARE_ACCOUNT_ID`; variables `CLOUDFLARE_PAGES_PROJECT` y las 5 `VUE_APP_*` (`VUE_APP_IPAPI_URL` queda con su default).
- Marcar `back-ci-ok` y `front-ci-ok` como checks requeridos en el ruleset de `main`.
- Segunda tanda de tests: los ~40 composables restantes (casi todos CRUD admin) y los utils.
