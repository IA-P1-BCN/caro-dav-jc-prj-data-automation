# T05 · Ejecución de extracción

## ADDED Requirements

### Requirement: Explicit configuration
La extracción SHALL usar Python 3.12 y configuración por entorno, con hostname interno
predeterminado `mysql`. SHALL fallar si falta configuración obligatoria sin mostrar secretos.

#### Scenario: Missing credentials
- **WHEN** falta una variable obligatoria
- **THEN** el comando termina sin éxito e identifica solo el nombre de la variable

### Requirement: External query ownership
La extracción SHALL cargar los tres SELECT desde los archivos autorizados de T04, sin mantener
una transformación equivalente en Python. Solo SHALL ejecutarse SQL de confianza revisado.

#### Scenario: Queries not integrated
- **WHEN** no se dispone de alguno de los archivos
- **THEN** falla antes de conectar y comunica la dependencia pendiente

### Requirement: Native consistent extraction
Las tres lecturas SHALL compartir una transacción de solo lectura y snapshot consistente.
Dinero, fechas, identificadores y nulos SHALL conservar los tipos recibidos del controlador.

#### Scenario: Connection lost during second query
- **WHEN** falla una lectura
- **THEN** no se devuelve un conjunto parcial, se cierran recursos y no se publican archivos

### Requirement: Distinguishable diagnostic evidence
El diagnóstico T05 SHALL mostrar solo recuentos, identificar que no valida negocio ni publica
CSV y separar pruebas ficticias de integración real contra MySQL/Olist.

#### Scenario: Successful diagnostic
- **WHEN** se completan las tres consultas
- **THEN** se informa extracción sin publicación ni afirmación de conciliación analítica
