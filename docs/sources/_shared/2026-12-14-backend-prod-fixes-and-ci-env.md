---
title: Ajustes rápidos del back para prod y el entorno del devcontainer que tapa fallos de CI
captured-from: conversation
captured-on: 2026-12-14
participants: [author, claude]
---

## Context
Antes de mergear los PRs de logging (`app` #53) y de CORS/cookie (`app` #54) se sumaron tres ajustes chicos pendientes del back. Uno de los tests nuevos pasó en el devcontainer y falló en CI.

## Key conclusions
- **`X-Request-ID` expuesto al front (#53):** `expose_headers=[REQUEST_ID_HEADER]` en el `CORSMiddleware` de los 4 servicios; sin eso el navegador oculta el header al JS. Un `tests/unit/test_main.py` por servicio lo verifica con la app real.
- **Token malformado → 401 (#54):** catalog, analytics y users atrapan `InvalidTokenError` alrededor de `get_signing_key_from_jwt`, como ya hacía properties. Un test por servicio; sin el fix falla con `DecodeError`.
- **`pool_pre_ping=True` (#54)** en el `create_engine` de los 4 servicios, por la suspensión de Neon a los 5 minutos.
- **SonarCloud:** con `.sonarcloud.properties` (`sonar.cpd.exclusions` para las copias del logger y sus tests) el quality gate de #53 pasa. El análisis es automático, sin step en CI.
- **El devcontainer tiene las variables de las bases y CI no.** Un test que importa `app.main` crea el engine al importar: pasa local y en CI corta la colección con `ArgumentError`. Se resolvió con un `tests/unit/conftest.py` con `os.environ.setdefault` de la URL de la base en catalog y analytics, el patrón que ya usaba users.
- **Para reproducir CI desde el devcontainer:** correr los tests con el entorno vacío, `env -i PATH=$PATH HOME=$HOME $(which uv) run pytest tests/unit`.

## Next steps
- Merge: #50 y #51, después #52; #53 y #54 en cualquier orden, con rebase del segundo; `infra` #11 cuando sea.
