# Shared project foundation

## ADDED Requirements

### Requirement: Worktree-local environments
El proyecto SHALL usar Python 3.12 y entornos `.venv` independientes por carpeta de trabajo,
con dependencias fijadas por perfil y sin paquetes globales. La preparación SHALL rechazar
un entorno compartido/enlazado o de versión incompatible sin borrarlo automáticamente.

#### Scenario: EDA setup
- **WHEN** se prepara un entorno EDA nuevo con el lock autorizado
- **THEN** incluye pandas, Matplotlib, ipykernel, nbclient y nbformat y sus dependencias
- **AND** no instala Plotly o Streamlit salvo que se elija explícitamente el perfil de desarrollo

### Requirement: Safe notebook execution
`task eda:run` SHALL verificar entradas locales y ejecutar el notebook de T11 desde cero con
el intérprete de la sesión, sin descargar datos, arrancar MySQL o sobrescribir el fuente.
SHALL detenerse ante errores o timeout y producir solo una copia ejecutada en salida ignorada.

#### Scenario: Technical success
- **WHEN** un notebook de confianza termina sin errores, con fuente/entradas/código estables
- **THEN** se guarda una copia ejecutada con PNG y registro de ejecución
- **AND** el éxito técnico no se presenta como aprobación de cifras o conclusiones

#### Scenario: Failure or invalid inputs
- **WHEN** faltan entradas, difieren hashes o falla una celda
- **THEN** no se presenta un notebook completo exitoso ni se sobrescriben fuente o resultados previos
- **AND** un fallo de celda registra estado fallido sin copiar mensajes potencialmente privados

### Requirement: Complete output delivery
El runner SHALL rechazar una ejecución si caduca la recepción de salidas, aunque la celda termine.

#### Scenario: Output channel does not finish
- **WHEN** la celda termina pero caduca la espera del canal de salidas
- **THEN** se registra ejecución fallida sin publicar una copia parcial como exitosa

### Requirement: Execution provenance
Cada ejecución SHALL registrar revisión y estado local del código, hash de trabajo, versión/hash
del contrato, hashes de datos y notebook, versiones del entorno y resultado. No SHALL almacenar
secretos ni rutas personales en el registro. Las salidas SHALL permanecer ignoradas hasta revisión.

#### Scenario: Uncommitted source changes
- **WHEN** hay cambios locales que aún no tienen commit
- **THEN** se identifica el estado sucio y la huella de trabajo, no solo el SHA base

### Requirement: Shared checks and CI boundaries
Los controles comunes SHALL incluir pruebas aisladas de notebooks, T01 y dashboard, más lint
del tooling y validación OpenSpec fijada. La CI preparada SHALL usar permisos mínimos, sin Olist
real, tokens de Project, despliegues o merges automáticos.

#### Scenario: CI prepared but not published
- **WHEN** solo se ejecutan comprobaciones locales
- **THEN** se informa que el workflow no está verificado en GitHub ni sus checks son obligatorios

### Requirement: Ownership and lifecycle readiness
La documentación SHALL mantener una fuente por responsabilidad y separar T02 de los entregables
T11, SQL, ETL y dashboard. La automatización de tarjetas SHALL auditarse y proponerse sin cambios
remotos implícitos; permisos, opciones o credenciales ausentes se declaran como pendientes.

#### Scenario: Project missing review status
- **WHEN** falta el estado de revisión o un workflow/credencial necesario
- **THEN** no se afirma que la automatización funciona y se solicita autorización para remediarlo

Preparado por David Lafuente (@davidlafuentem), con asistencia de OpenCode.
