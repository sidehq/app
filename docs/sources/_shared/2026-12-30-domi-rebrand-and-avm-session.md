---
title: Rebrand a Domi, dominio domi.fyi y sesión obligatoria en el avalúo
captured-from: conversation
captured-on: 2026-12-30
participants: [author, claude]
---

## Context
Faltaba un nombre y un dominio para mostrar la app por internet. Al aplicar el rebrand se revisó el botón principal de la portada y aparecieron fallos en el acceso al avalúo.

## Key conclusions
- **Nombre y dominio:** el producto se llama Domi. `domi.fyi` está registrado en Cloudflare hasta el 2027-12-30. `domi.co` estaba en reventa por 50.000 USD.
- **Org de GitHub:** se recomendó dejar `sidehq`. Los usuarios no la ven, y renombrarla obliga a tocar imágenes, Argo y CI.
- **Logo:** casa isométrica de líneas con ventanas amarillas, redibujada en SVG a partir de una imagen generada. Las líneas son blancas, así que solo sirve sobre fondo oscuro.
- **Favicon:** `favicon.svg` es el principal y `favicon.ico` el respaldo. El `.ico` no se actualiza solo al cambiar el SVG.
- **Correo:** Resend envía desde `no-reply@domi.fyi` por SMTP. Un correo de restablecer contraseña llegó a la bandeja de entrada desde el entorno local.
- **Avalúo con cuenta:** `/avm` era pública, pero su API responde 401 sin sesión. Ahora la ruta exige sesión.
- **Cookie del avalúo:** el cliente de `/avm` no usaba `withCredentials`. En local no se notaba, porque todo sale por el mismo origen. En producción, `app.` y `api.` son el mismo sitio pero distinto origen, y sin esa opción el navegador no envía la cookie.
- **Volver al destino:** el guard guarda la ruta en `/login?redirect=`, y `usePostAuthRedirect` vuelve a ella si es interna y existe.
- **Conócenos:** `/about` cuenta el origen del proyecto y explica las isócronas. Aclara que el modelo usa unas 53.000 propiedades de Bogotá con datos de 2024 y que no reemplaza un avalúo oficial. Las 18.233 propiedades cargadas en Neon son un subconjunto.
- **ORS local:** Docker mató el `router` por falta de memoria (`OOMKilled`) mientras corrían el build y los chequeos del front. No volvió porque no tiene política de reinicio. Sin ORS fallan las isócronas que no estén en caché.

## Open questions
- La portada promete "el valor real de cualquier inmueble", más de lo que el modelo cubre.
- El login completo con una cuenta real y la cookie entre subdominios no se han probado.
- El onboarding puede abrirse encima del avalúo para una cuenta nueva.
- No se revisó si "Domi" está registrada como marca en la SIC.

## Next steps
- Cambiar `override-me.dev` por `domi.fyi` en `infra`, incluidos `CORS_ORIGINS` y `FRONT_BASE_URL`.
- Recibir correo en `soporte@domi.fyi` con Email Routing de Cloudflare.
- Limitar la memoria de ORS en el compose con `XMX` y darle política de reinicio.
- Preparar el realm de producción de Keycloak, que bloquea el login.
