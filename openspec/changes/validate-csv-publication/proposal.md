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
- Adaptador MySQL/contenedor que reutiliza T05 integrada y sus comprobaciones T04 en la misma
  instantánea. Dashboard y configuración Compose final permanecen en sus entregas coordinadas.

## Impact

Solo núcleo T06 y sus pruebas/documentación; sin datos reales, cambios de servicios o publicación.
Estado parcial y límites reproducibles en `docs/verification/T06.md`.
