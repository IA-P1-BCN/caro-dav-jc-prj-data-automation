# T06 · Publicación consistente de CSV

Autor: David Lafuente (@davidlafuentem), con asistencia de OpenCode.

## Why

La issue #6 necesita bloquear conjuntos inválidos y evitar mezclas entre tres CSV durante
fallos o actualizaciones. El acuerdo físico está en
`docs/development.md#publicacion-csv`; las reglas de negocio siguen solo en T01.

## What Changes

- Núcleo independiente de validación contra T01 y evidencia de origen suministrada.
- Generaciones, exclusión desde antes de extracción, manifiesto y activación final del selector.
- Ayudante de lectura fijada a una generación y pruebas sintéticas con fallos/permisos.
- Integración MySQL/contenedor pendiente de T05; dashboard permanece en T07/T08.

## Impact

Solo núcleo T06 y sus pruebas/documentación; sin datos reales, cambios de servicios o publicación.
Estado parcial y límites reproducibles en `docs/verification/T06.md`.
