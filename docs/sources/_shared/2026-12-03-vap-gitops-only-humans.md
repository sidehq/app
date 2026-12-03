---
title: ValidatingAdmissionPolicy gitops-only — las personas no cambian el cluster a mano
captured-from: conversation
captured-on: 2026-12-03
participants: [author, claude]
---

## Context
Para que el cluster sea 100% GitOps, el autor pidió bloquear cualquier cambio manual, incluidos los suyos. Solo los controladores (con sus KSA) y Argo deben escribir en el cluster. Va en la rama `feat/argo` de `sidehq/infra`.

## Key conclusions
- **Dónde vive:** `platform/admission-policies/gitops-only.yaml`, con una `ValidatingAdmissionPolicy` y su binding. La ApplicationSet `platform` la genera como la app `admission-policies`.
- **Qué bloquea:** CREATE, UPDATE y DELETE sobre todos los recursos y subrecursos (`resources: ["*/*"]`), con `failurePolicy: Fail` y `validationActions: [Deny]`.
- **A quién:** a las personas, definidas como un username con `@` que no termina en `.gserviceaccount.com`. En GKE las personas entran con su email; las KSA, los controladores y los agentes de Google no.
- **Excepciones:**
  - borrar pods, porque el ReplicaSet los recrea igual a lo que hay en git;
  - el grupo `gitops:break-glass`: `kubectl --as=<email> --as-group=gitops:break-glass ...`. Queda en el audit log, y el repo público no lleva emails;
  - el namespace `argocd`, excluido con un `namespaceSelector` por `kubernetes.io/metadata.name`, mientras Argo se instale a mano con Helm;
  - CONNECT (`exec` y `port-forward`), que la VAP no cubre. La consola de Keycloak sigue entrando por port-forward.
- **Dos criterios descartados por la prueba en k3s:**
  - "no empieza con `system:`" bloqueó al cloud-controller de k3s (`k3s-cloud-controller-manager`), y el nodo nunca perdió el taint `uninitialized`;
  - `resources: ["*"]` no matchea subrecursos, y `kubectl scale` pasaba por `deployments/scale`. Además, `*/*` tiene que ir solo en la lista.
- **Matriz validada en k3s v1.36,** impersonando a una persona con cluster-admin:
  - **denegado:** crear un ConfigMap, crear un namespace, `scale`, `rollout restart` y `cordon`;
  - **permitido:** crear algo en `argocd`, `exec`, `auth can-i`, borrar un pod y el break-glass;
  - los controladores siguieron funcionando: el rollout, CoreDNS y el pod recreado después del delete.
- **Límite:** Kubernetes no aplica VAPs sobre sus propios recursos de admisión, así que una persona puede borrar el binding. Argo lo recrea con `selfHeal`, pero el control de fondo es quién tiene `roles/container.admin` en IAM. La VAP evita el drift y los errores manuales; no frena a un cluster-admin malicioso.
- **Lo que agrega sobre `selfHeal`:** `selfHeal` solo revierte cambios en recursos que Argo maneja. La VAP también frena los recursos nuevos creados a mano y los deletes.
- **Lo que no frena:** las acciones desde la UI de Argo. Entran como la KSA `argocd-server`, así que las gobierna el RBAC de Argo.

## Open questions
- No se verificó en GKE que ningún componente gestionado escriba en el cluster con una identidad de email que no sea de cuenta de servicio de Google. Se confirma en el primer `apply` revisando los audit logs.

## Next steps
- Actualizar Argo con Helm (crea CRDs y ClusterRoles) requiere break-glass hasta que Argo se gestione a sí mismo. Después, `argocd` sale de la exclusión.
