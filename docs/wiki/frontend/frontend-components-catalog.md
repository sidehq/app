---
title: Catálogo de componentes del front
status: stable
last-verified: 2026-12-14
owners: [frontend]
related:
  - "[[frontend-architecture]]"
  - "[[frontend-map-component]]"
  - "[[frontend-poi-reachable]]"
  - "[[frontend-onboarding-flow]]"
  - "[[frontend-admin-panel]]"
  - "[[open-items]]"
  - "[[adr-api-layer-by-domain]]"
sources: []
---

# Catálogo de componentes del front

## TL;DR

Los componentes reutilizables de `frontend/src/components`, agrupados por **de dónde sacan sus datos**. Sabiendo el tipo de un componente se sabe dónde buscar sus datos: un primitivo los recibe del padre, un autocontenido los trae él. Consultar antes de crear un componente nuevo, para reusar en vez de duplicar.

## Los tres tipos

| Tipo | Datos | Hace fetch | Ejemplo |
|---|---|---|---|
| **Primitivo** | todo por props, slots y `v-model` | no | `BaseModal`, `BaseButton`, `AuthLayout` |
| **Wrapper de dominio** | props con tipos del dominio; combina primitivos | no | `PhotoGalleryPopup`, `MapUser`, `PropertyCard` |
| **Autocontenido** | recibe un id o coordenadas y resuelve el resto con su composable | sí | `NearbyPlaces`, `OnboardingModal` |

La regla general del front: los datos bajan por props, los eventos suben por emits y decide quien es dueño del estado, casi siempre la view o su composable. Los autocontenidos son la excepción deliberada: se embeben y la view no se entera de sus datos.

Aparte de eso, un `.vue` puede llamar a una función de `api/` para una acción puntual sin estado, como los modales de borrar ([[adr-api-layer-by-domain]]). Eso no lo vuelve autocontenido: no es dueño de datos que la view necesite.

Los componentes de una sola pantalla (los pasos de `properties/create/`, las tarjetas de `properties/edit/`, los modales de cada tab de `admin/catalog/`) no están aquí: viven en la página de su flujo.

## Primitivos — `components/shared/`

| Componente | Props | Emits / `v-model` | Slots | Usos |
|---|---|---|---|---|
| `BaseButton` | `variant`, `size`, `type`, `disabled`, `loading`, `block`, `to` | — | default | 42 |
| `PageContainer` | — | — | default | 15 |
| `BaseSpinner` | — | — | — | 11 |
| `IconButton` | `label`, `variant`, `size`, `danger` | — | default (el ícono) | 9 |
| `BaseModal` | `modelValue`, `size` | `update:modelValue` | default | 7 |
| `BaseTable` | `columns`, `data`, `loading`, `emptyTitle`, `emptyDescription`, `rowKey`, `selectedKey` | `rowClick` | default | 7 |
| `EmptyState` | `title`, `description` | — | `icon`, default | 7 |
| `ChoiceChip` / `OptionCard` | `selected` | — | default | 7 / 5 |
| `FormMessage` | `variant` | — | default | 6 |
| `PaginationArrows` | `hasPrev`, `hasNext` | `prev`, `next` | — | 4 |
| `AuthLayout` | `illustration`, `title`, `subtitle` | — | `aside`, default (el formulario) | 3 |
| `FilterTabs` | `tabs`, `modelValue`, `getCount` | `update:modelValue` | — | 1 |

**Formularios — `components/shared/form/`:** `BaseInput` (23 usos), `FormField` (label, hint y error alrededor de un input; 11), `BaseSelect`, `BaseTextarea`, `PasswordInput` y `NewPasswordFields` (contraseña y confirmación, en settings y en reset). Todos con `v-model`.

**`AuthLayout`** es la pantalla partida del auth: ilustración con título a la izquierda y el formulario en el slot de la derecha. La usan Forgot, Reset y Reactivate; Login y Register todavía copian su markup ([[open-items]]).

## Primitivos del admin — `components/admin/shared/`

| Componente | Qué es | Usos |
|---|---|---|
| `AdminFormModal` | `BaseModal` con título, ícono, error y botones; emite `close` y `submit`, slots default y `footer` | 13 |
| `AdminSplitView` | layout de las tabs: slots `filters`, `table`, `footer` y `panel` | 8 |
| `AdminPaginationFooter` | rango, total y flechas; emite `prev` y `next` | 8 |
| `AdminStatusBadge` | activo o inactivo | 8 |
| `AdminFilterBar` | filtros declarativos; emite `apply` | 6 |
| `CascadeSelectFields` | selects encadenados (país → división → localidad), con `v-model`; los loaders llegan en `fields` | 5 |
| `AdminActionBar` / `AdminStatusModal` | botones de acción por fila y el modal de activar o desactivar | 4 / 4 |
| `AdminTabsNav` / `FileUploadField` | las tabs como rutas hijas y el input de archivo con validación | 3 / 3 |

Detalle en [[frontend-admin-panel]].

## Wrappers de dominio

| Componente | Props | Emits | Usado en |
|---|---|---|---|
| `PropertyCard` | `property`, `showFavorite`, `showStatus`, `showActions`, `showVisibilityToggle` | `edit`, `delete`, `toggle-favorite`, `toggle-visibility` | feed (lista y mapa), dashboard, perfil público |
| `PropertyOverview` | título, precio, estado, stats y detalles ya formateados | — | detalle y preview del admin |
| `PropertyPhotoGrid` | `gridImages` (5), `allImages`, `expand` | — (abre el popup él mismo) | detalle y edición |
| `PhotoGalleryPopup` | `isOpen`, `images`, `startIndex` | `close` | grilla y preview del admin |
| `MapUser` | `markers`, `hoveredId`, `minZoom`; `v-model:center` y `v-model:zoom` | `bbox`, `markerClick`, `markerHover` | feed, AVM y `NearbyPlaces` |
| `PoiPopup` / `MapLegend` | el popup de un POI y la leyenda | — | `MapUser` / `NearbyPlaces` |
| `AvmResult` | `price`, `barrio`, `estrato` | `reset` | AVM |

`PhotoGalleryPopup` es `BaseModal` más el carousel de `vue3-carousel`. `PropertyPhotoGrid` hace el `v-for` de la grilla y es dueño del estado del popup. `MapUser` se detalla en [[frontend-map-component]].

## Autocontenidos

| Componente | Recibe | Resuelve solo |
|---|---|---|
| `NearbyPlaces` | `lat`, `lon`, `propertyId` | isócronas y POIs con `useReachablePois` contra catalog ([[frontend-poi-reachable]]) |
| `OnboardingModal` | `v-model` de abierto | el wizard con `useOnboarding` y los stores ([[frontend-onboarding-flow]]) |
| `IntentSelector` | `v-model` de la intención | guarda con `usersApi.saveIntent` y emite `saved`; en el onboarding y en settings |
| `LocalitySelector`, `NeighborhoodSelector`, `PropertyTypeSelector` | — | las opciones de catalog con los composables de multiselect |
| `FeedFilters` | — | las ciudades con `useCityMultiselect`; emite `submit` con preferencias y filtros |
| `AvmForm` | — | el autocompletado de Google Places con `useAvmForm`; emite `submit` y `place-selected` |
| `NavBar` / `NavUser` | — | la sesión desde `useAuthStore` |

## Claims

- `AuthLayout` recibe `illustration`, `title` y `subtitle`, y pone el formulario en el slot default ([AuthLayout.vue:39](frontend/src/components/shared/AuthLayout.vue#L39)).
- `BaseModal` cierra emitiendo `update:modelValue` ([BaseModal.vue:32](frontend/src/components/shared/BaseModal.vue#L32)).
- `AdminSplitView` expone los slots `filters`, `table`, `footer` y `panel` ([AdminSplitView.vue:7](frontend/src/components/admin/shared/AdminSplitView.vue#L7)).
- `PhotoGalleryPopup` envuelve `BaseModal` con un `Carousel` de `vue3-carousel` ([PhotoGalleryPopup.vue:21](frontend/src/components/properties/photos/PhotoGalleryPopup.vue#L21)).
- `MapUser` emite `bbox`, `markerClick` y `markerHover` ([MapUser.vue:64](frontend/src/components/map/MapUser.vue#L64)).
- `PropertyCard` emite `edit`, `delete`, `toggle-favorite` y `toggle-visibility` ([PropertyCard.vue:248](frontend/src/components/properties/cards/PropertyCard.vue#L248)).
- `NearbyPlaces` trae sus datos con `useReachablePois` ([NearbyPlaces.vue:155](frontend/src/components/properties/detail/NearbyPlaces.vue#L155)).
- `IntentSelector` llama a `usersApi.saveIntent` ([IntentSelector.vue:216](frontend/src/components/onboarding/IntentSelector.vue#L216)).
