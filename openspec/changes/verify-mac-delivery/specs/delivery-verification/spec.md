# Verificación integrada T10

## ADDED Requirements

### Requirement: Reuse publication and reader contracts
Compose SHALL ejecutar el publicador T06 y servir su generación al lector T08 sin duplicar
esquemas, reglas o consultas T01/T04. Autor: David Lafuente (@davidlafuentem), con asistencia de OpenCode.

#### Scenario: An explicit local run is repeated
- **WHEN** se repite el recorrido con el mismo origen verificado
- **THEN** los CSV conservan contenido de negocio sin acumular filas y la generación previa no se borra

### Requirement: Least privilege and bounded preparation
El publicador SHALL usar una cuenta SELECT-only distinta del importador. El dashboard SHALL recibir
solo lectura sobre salida y ninguna credencial MySQL. La preparación de permisos SHALL limitarse a
una raíz vacía y no SHALL reparar automáticamente cuentas o permisos de datos existentes.

#### Scenario: An existing account has broader privileges
- **WHEN** la identidad lectora tiene roles o privilegios distintos de los esperados
- **THEN** la preparación falla sin cambiar su contraseña o permisos

#### Scenario: Existing output has different ownership
- **WHEN** la raíz no está vacía y necesita cambiar propietario o modo
- **THEN** la preparación falla sin cambios recursivos

#### Scenario: Existing output is writable despite different ownership
- **WHEN** el UID/GID 10001 puede crear, escribir, renombrar y retirar temporales en la salida existente
- **THEN** se reutiliza sin cambiar propietarios, modos o contenido publicado

#### Scenario: An older environment lacks reader credentials
- **WHEN** se inspecciona o detiene Compose sin MYSQL_ETL_PASSWORD
- **THEN** la interpolación no bloquea esas operaciones y la publicación sigue exigiendo credenciales válidas

#### Scenario: Task selects a different private environment
- **WHEN** se elige OLIST_ENV_FILE por argumento o variable exportada
- **THEN** interpolación Compose y env_file de los servicios usan el mismo archivo seleccionado

#### Scenario: First demo creates an example environment
- **WHEN** el archivo conserva contraseñas de ejemplo
- **THEN** se detiene antes de invocar Docker y pide editar las tres contraseñas

### Requirement: Isolated and honest review evidence
Las pruebas SHALL identificar revisión, fuentes y datos, usar recursos locales exclusivos y separar
evidencia ficticia, real, automática, visual y Windows. La referencia SQL de revisión SHALL quedar
identificada como oráculo independiente de pruebas, no como una segunda implementación productiva.

#### Scenario: A synthetic source error blocks publication
- **WHEN** se provoca un importe inválido únicamente en una base ficticia de revisión
- **THEN** se comprueba el motivo específico del fallo y la generación previa sigue disponible

#### Scenario: Mac automation passes without a human browser review
- **WHEN** la página genera indicadores y gráficos mediante el arnés de Streamlit
- **THEN** se registra ese alcance sin afirmar inspección visual o recorrido Windows
