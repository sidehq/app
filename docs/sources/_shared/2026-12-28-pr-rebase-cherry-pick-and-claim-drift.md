---
title: Rebasear PRs con conflicto por cherry-pick en un worktree, y los claims que se corren al mergear
captured-from: conversation
captured-on: 2026-12-28
participants: [author, claude]
---

## Context
#53 (logging), #54 (CORS y cookie) y #55 (catálogo de componentes) chocaban con `main` y entre sí: `open-items.md`, `dev-workflow.md`, los `main.py` de los 4 servicios y las páginas de arquitectura. Se rebasearon de a uno, cada uno sobre el `main` que dejó el merge anterior, sin tocar el checkout del autor, que tenía cambios sin commitear.

## Key conclusions
- **Flujo por PR:**
  1. Crear un worktree desde `origin/main` en `.claude/.cache/wtNN` (está en el gitignore) y hacer cherry-pick de los commits del PR.
  2. Resolver los conflictos y verificar.
  3. Subir con `git push --force-with-lease=<rama>:<sha-viejo> origin HEAD:<rama>`.
  4. Esperar el CI con `gh pr checks N --watch`.
  5. Borrar el worktree y la rama temporal. El autor hace el merge en la UI.
- **El worktree va dentro del repo, no en el scratchpad.** El devcontainer solo monta el repo, así que ruff y pytest corren únicamente sobre un worktree visible en `/workspace/.claude/.cache/wtNN`.
- **Hooks en el host:** pre-commit no está instalado en el host, y por eso `cherry-pick --continue` falla. Hacer el cherry-pick con `git -c core.hooksPath=/dev/null cherry-pick` y, después de resolver, commitear con `git commit --no-verify -C <sha-original>`, que conserva el mensaje y el autor.
- **Verificar que el rebase no cambió el PR:** `git range-diff <base-vieja>..<head-viejo> origin/main..HEAD -- backend` tiene que salir idéntico. Lo único que puede cambiar es lo que trajo `main`; en #53 fueron los Dockerfiles de #51.
- **Conflictos en la wiki:** casi todos son mecánicos.
  - `last-verified`: queda la fecha más nueva.
  - `sources:`: la unión de los dos lados.
  - Listas de items y de Cerrados: se conservan los dos lados.
  - Lo que no es mecánico se resuelve a mano. Por ejemplo, el bullet de `allow_origins=["*"]` que #54 reemplaza por `CORS_ORIGINS`.
- **Los claims con número de línea se corren al mergear, sin conflicto que avise.**
  - El logging de #53 y el 401 por token malformado movieron `auth.py` entre 1 y 4 líneas en users, catalog y analytics.
  - Con eso, los claims de 8 páginas quedaron apuntando a líneas equivocadas.
  - Después de rebasear sobre código que toca los mismos archivos, hay que revisar los claims con `sed -n` y corregirlos en un commit aparte. En #54 fue `a207116`.
- **Chequeo de links sin `make audit`:** extraer la función `wiki_links` de `scripts/audit.sh` y correrla con bash, `ROOT=<worktree> bash -c "$(sed -n '/^wiki_links() {/,/^}/p' scripts/audit.sh); wiki_links"`. En zsh, una variable de bucle llamada `path` pisa el `PATH`.
- **`main` ya tenía 14 links rotos** (`.env.example`, `poi_provider.py`, `models/property.py`, `useAvmForm.ts`, `tailwind.css`, entre otros). Ningún rebase los causó.
- **Merge commit en la práctica:**
  - Desde #44 (2026-12-05), todos los PRs entraron con merge commit gracias al bypass de admin.
  - El ruleset de `main` sigue exigiendo `required_linear_history`, y la wiki dice "Rebase and merge".

## Open questions
- ¿La regla vuelve a ser merge commit, quitando `required_linear_history` del ruleset? ¿O se sigue con Rebase and merge? Hoy la wiki y la práctica no coinciden.

## Next steps
- Arreglar los 14 links rotos en un PR chico, si el autor lo pide.
- Mergear infra#11 (`CORS_ORIGINS` y `COOKIE_SECURE` en los `config.env`).
