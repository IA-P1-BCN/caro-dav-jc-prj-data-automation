# T10 · Integración Compose y revisión de entrega en Mac

David Lafuente (@davidlafuentem), con asistencia de OpenCode. Conserva infraestructura de Juan
Carlos y dashboard de Carolay; ajuste Compose acordado con Juan Carlos por indicación del usuario.

## Why

La issue #10 requiere revisar el recorrido real integrado. Compose todavía invocaba el diagnóstico
T05 y no publicaba una generación T06; una CI verde de componentes no demuestra ese recorrido.

## What Changes

- Conectar publicación y dashboard mediante los contratos existentes de T01/T06/T08.
- Preparar cuenta SELECT-only sin reparar identidades existentes, y permisos solo sobre salida vacía.
- Completar Task/guía con construcción ordenada, publicación, lectura y configuración aislable.
- Verificar datos ficticios y Olist con Compose UUID, SQL independiente, reinicio y limpieza acotada.

## Impact

Compose, Task, preparación de cuenta/salida, pruebas y documentación T10. Sin modificar reglas,
consultas productivas o dashboard; sin despliegue, publicación o cambios de tarjetas. Windows,
revisión visual, explicación conjunta y aceptación final de #10 no se deducen de estas pruebas.
