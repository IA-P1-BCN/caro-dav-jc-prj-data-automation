# T05 · Contenedor y extracción aislada

David Lafuente (@davidlafuentem), con asistencia de OpenCode.

## Motivo
Preparar #5 sin mezclar implementación de consultas T04 ni publicación/validación T06.
T02 (#16), T04 (#15) y T11 (#17) ya están integrados desde main. La preparación inicial
se autorizó en paralelo; ahora se verifica sobre esa base y sus cambios locales T05.

## Alcance
Contenedor Python 3.12, configuración por entorno, SQL externo de confianza, extracción en
memoria con tipos nativos y transacción de lectura, diagnóstico sin datos personales y pruebas
ficticias. Contrato de datos: [T01](../define-initial-data-contract/specs/olist-data/spec.md).

No modifica Compose, MySQL, dashboard, SQL del equipo ni producción de CSV. El soporte real de
`queries/` en el servicio Compose queda pendiente de coordinar con Juan Carlos. El conector
usa exclusivamente el lock ETL dentro de Docker; no hace falta instalarlo en dev/EDA.
Se amplía el recorrido de pruebas/lint común de T02 sin mantener otra versión del conector.

## Verificación y límites
[Manual T05](../../../docs/verification/T05.md). Las pruebas del adaptador simulan resultados,
no demuestran filtros SQL ni funcionamiento contra Olist. La integración con MySQL ficticio
prueba las consultas exactas de T04. CI ampliada preparada localmente, sin publicación
autorizada todavía; automatización Project no activada. Sin despliegue ni publicación CSV.
