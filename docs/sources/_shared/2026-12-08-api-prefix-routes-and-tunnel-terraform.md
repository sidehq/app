---
title: API en api.<dominio>/<ms> — HTTPRoutes con rewrite de prefijo y el tunnel de Cloudflare en Terraform
captured-from: conversation
captured-on: 2026-12-08
participants: [author, claude]
---

## Context
El Gateway `edge` no tenía rutas, y la regla de ingress del tunnel no estaba en ningún lado: el tunnel es gestionado desde Cloudflare y no estaba en Terraform. Faltaba decidir la forma de la API por fuera, que también bloquea las `VUE_APP_*_URL` del front.

## Key conclusions
- **Un solo `api.<dominio>`, con un prefijo corto por servicio:** `/users`, `/catalog`, `/properties` y `/analytics`. AVM es analytics. Los 4 servicios montan todo bajo `/v1` y comparten rutas como `/v1/health`, así que un solo host necesita el prefijo. Es el mismo esquema que ya usa el proxy de dev (`/api/users` → users sin prefijo), así que en el front solo cambia el valor de `VUE_APP_*_URL` (por ejemplo `https://api.<dominio>/users`).
- **Recorrido de una request:**
  1. el CNAME `api.` apunta a `<tunnel-id>.cfargotunnel.com`, con proxy;
  2. el borde de Cloudflare aplica TLS, WAF y Access;
  3. la regla del tunnel manda `api.<dominio>` a `http://envoy-edge.envoy-gateway-system:80`;
  4. Envoy elige la HTTPRoute por path;
  5. la HTTPRoute llega al Service `<ms>:8000`.
- **Una HTTPRoute por overlay**, en `services/<ms>/httproute.yaml`:
  - `parentRef` al Gateway `edge` (listener `http`);
  - `PathPrefix /<ms>` con `URLRewrite` `ReplacePrefixMatch: /`;
  - `backendRef` al Service `<ms>` en el 8000.
  - Va sin `hostnames`: el hostname vive solo en el tunnel, y a Envoy solo le llega lo que el tunnel le manda.
- **El dominio de las rutas no es config de la app.** Es un campo del manifiesto, no una variable de entorno. Lo que sí necesitan los servicios (front, CORS, cookie) sigue en el ConfigMap con `envFrom`.
- **Módulo `terraform/cloudflare/tunnel`:**
  - `cloudflare_zero_trust_tunnel_cloudflared` (`side-edge`, `config_src = "cloudflare"`);
  - `..._config` con dos reglas: `api.<dominio>` hacia el `envoy-edge`, y `http_status:404` para todo lo demás;
  - el CNAME con proxy;
  - el token, que sale del data source `cloudflare_zero_trust_tunnel_cloudflared_token`.
- **El token va directo a Secret Manager.** La raíz crea el secreto `cloudflare-tunnel-token` y su versión, de donde ESO ya lo leía. Es el primer secreto que Terraform escribe en Secret Manager. El token queda en el state, que vive en R2.
- **Access cambia a una regla por prefijo:** `api.<dominio>/<ms>/v1/admin/*` para los 4 servicios, con la variable `api_prefixes`. Hoy solo catalog y properties tienen `/admin`, pero así un admin nuevo queda protegido desde el principio.
- **Validado:**
  - `terraform fmt` y `validate` (1.17.2, cloudflare 5.28.1, google 8.11.0);
  - `kustomize build` v5.7.1 de los 4 overlays;
  - `kubeconform -strict` (Kubernetes 1.33 y los CRDs de Gateway API): 32/32 válidos.
  - El rewrite no se probó contra un Envoy real.

## Open questions
- El `plan` y el `apply` no se pueden correr desde el devcontainer, que no tiene credenciales de Cloudflare ni de GCP.
- Si ya existía un tunnel creado a mano, el `apply` crea uno nuevo. El viejo hay que borrarlo desde el dashboard.

## Next steps
- `terraform apply` con el dominio real, y después comprobar `https://api.<dominio>/users/v1/health`.
- Front: `VUE_APP_*_URL=https://api.<dominio>/<ms>` en el Environment `production`, junto con el workflow del front.
