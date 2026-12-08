---
title: TLS en el borde de Cloudflare, sin certificado en el cluster, y la cookie de sesión sin Secure
captured-from: conversation
captured-on: 2026-12-08
participants: [author, claude]
---

## Context
Con el tunnel y las HTTPRoutes listos, quedaba la pregunta de si `api.<dominio>` necesita un certificado propio, dado que el tunnel entrega a un pod en HTTP plano.

## Key conclusions
- **No hace falta certificado en el cluster.** Hay tres tramos:
  - navegador → borde: HTTPS con Universal SSL de Cloudflare. Es gratis y automático para los registros con proxy, y cubre el dominio raíz y un nivel de subdominio;
  - borde → `cloudflared`: el tunnel cifrado (QUIC o HTTP/2 sobre TLS, puerto 7844), que abre `cloudflared` hacia afuera;
  - `cloudflared` → `envoy-edge` → pod: HTTP plano en la red de pods, con nodos privados y NetworkPolicies. Cifrarlo sería mTLS con un service mesh, y para la demo no compensa.
- **El modo SSL de la zona no aplica al tunnel**, solo a orígenes conectados por internet público (aquí, Pages y R2). Por eso `strict` es seguro.
- **Módulo `terraform/cloudflare/tls`**, con cuatro `cloudflare_zone_setting`:
  - `ssl = strict`;
  - `always_use_https = on`;
  - `min_tls_version = 1.2`;
  - HSTS (`security_header`): 6 meses, `include_subdomains`, `nosniff` y **sin `preload`**, porque salir de la lista de precarga de los navegadores tarda meses. Todos los subdominios web (`app.`, `api.`, `img.`, `avatars.`) van con proxy y HTTPS.
- **La cookie de sesión no lleva `Secure`.** En users-service, `set_auth_cookies` (`api/http/cookies.py`) tiene `secure=False` por defecto, y `routes/auth.py` la llama sin pasarlo. Detrás de HTTPS debería ser `True`, leído de config en `api/deps`. El `path="/"` de las cookies funciona bien con el prefijo `/users`.
- **Las URLs absolutas que arme FastAPI pierden el prefijo y el esquema.** El servicio ve `http://api.<dominio>/v1/...`, así que una redirección como la de `redirect_slashes` termina en un 404 de Envoy. El front tiene que llamar siempre a los paths exactos. Si hace falta generar URLs absolutas, se resuelve con `root_path` y los headers del proxy en uvicorn.

## Next steps
- Que users lea el flag `Secure` de config. Lo escribe el autor.
- `terraform apply` del módulo `tls` junto con el tunnel.
