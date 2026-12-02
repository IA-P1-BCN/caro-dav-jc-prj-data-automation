# T01 · Contrato inicial de datos Olist

## Why

La issue [#1](https://github.com/IA-P1-BCN/caro-dav-jc-prj-data-automation/issues/1)
debe fijar el significado de datos y métricas antes de integrar SQL, ETL y dashboard.
Una unión directa de artículos y pagos puede multiplicar importes. El origen también contiene
ausencias que no se deben ocultar borrando pedidos ni convirtiendo importes desconocidos en cero.

## What Changes

- Especificación inicial en `specs/olist-data/spec.md`: fuente autorizada de requisitos y contratos.
- Ejemplos ficticios con resultados calculados a mano y comprobación ejecutable independiente.
- Perfilado reproducible y agregado de los nueve CSV oficiales; sin datos de personas en Git.
- Manual T01 con prerrequisitos, pruebas, resultados esperados y límites.

## Impact

- T03 conserva las nueve tablas y todos los estados; T04 implementará consultas conformes.
- T05/T06 implementarán extracción, controles y publicación consistente; T07/T08 consumirán contratos.
- T09/T10 comprobarán ejecución real multiplataforma. Estos bloques no se implementan aquí.
- Rama de entrega: `docs/1-initial-data-contract`, desde `main`; PR hacia `main`.
- Responsabilidad: David; revisión solicitada a Juan Carlos y Carolay. No crear una bitácora general
  en esta entrega: su ubicación y preparación pertenecen a T02; el registro de sesión está en T01.md.

## Estado y coordinación

Los acuerdos funcionales fueron aceptados por David en conversación; eso no demuestra revisión
independiente de Juan Carlos o Carolay. La issue sigue abierta hasta resolver la revisión y la
integración autorizada. No se archiva este cambio OpenSpec como si ya estuviera integrado.

Inspección de dependencias del 2026-12-02:
- PR #11, T03, revisión observada `3bee82a9f5aa0e3244bfadb873da199ed0468049`:
  hashes del ZIP y nueve CSV coinciden con la evidencia de T01. No se altera Compose/importación.
- PR #12, T07, revisión observada `fd0f7ffac38802862566f0a32a0eeeea8f860f16`:
  sus fixtures de pedidos no tienen `order_status` y las de artículos no tienen
  `product_category_name`, ambas columnas del contrato acordado. Coordinar con Carolay antes de
  integrar datos reales; no se modifican sus archivos ni se considera su PR revisada por esta nota.
- `README.md` es un archivo compartido con #11: al integrar, conservar ambas aportaciones y sus
  enlaces; no sustituir instrucciones de infraestructura por el resumen documental.
- Readiness de automatización incompleta: falta `.github/personal-github.json` en main y el
  Project #68 no tiene estado de revisión. T02 debe proponer solución y obtener autorizaciones;
  T01 no modifica estados disponibles, secretos, protecciones ni workflows.

## Attribution

Preparado por David Lafuente (@davidlafuentem), con asistencia de OpenCode, a partir de acuerdos
del equipo y datos/documentación de Olist. No implica aprobación ya otorgada por los compañeros.
