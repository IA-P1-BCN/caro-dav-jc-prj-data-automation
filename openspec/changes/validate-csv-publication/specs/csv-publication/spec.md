# Publicación física T06

## ADDED Requirements

### Requirement: Publication authority
La publicación SHALL seguir T01 para reglas de datos y calidad y
`docs/development.md#publicacion-csv` para el acuerdo físico de rutas.
Autor: David Lafuente (@davidlafuentem), con asistencia de OpenCode.

#### Scenario: Another document duplicates business rules
- **WHEN** la implementación encuentra definiciones distintas de datos o calidad
- **THEN** consulta T01 y registra la contradicción sin sustituir esa fuente

### Requirement: Exclusive preparation and activation
El publicador SHALL excluir otro publicador desde antes de invocar la extracción hasta
terminar la activación. SHALL validar el conjunto según T01 antes de activar el selector.

#### Scenario: Another publisher holds the lock
- **WHEN** existe el bloqueo de publicación
- **THEN** el nuevo publicador falla sin invocar su productor ni modificar el selector

### Requirement: Preserve the previous selected generation
Una generación SHALL prepararse por separado y SHALL activarse únicamente reemplazando el
selector completo al final. No SHALL sobrescribirse una generación existente ni eliminarse
automáticamente generaciones anteriores.

#### Scenario: Preparation or selector replacement fails
- **WHEN** falla validación, escritura o reemplazo antes de activar el selector nuevo
- **THEN** el selector anterior y sus archivos permanecen utilizables
- **AND** una preparación abandonada no se considera salida activa

### Requirement: Pin one generation per read
El ayudante de lectura SHALL comprobar el identificador, manifiesto y archivos de la generación
seleccionada una sola vez. No SHALL buscar CSV sueltos como sustitución silenciosa.

#### Scenario: Selector changes while a reader uses an older generation
- **WHEN** se activa otra generación tras la selección del lector
- **THEN** el lector conserva el conjunto completo que seleccionó previamente

### Requirement: Explicit integration limitations
Las verificaciones ficticias SHALL distinguirse de conciliación MySQL real, integración del
dashboard y comprobación del almacenamiento de cada plataforma.

#### Scenario: Synthetic evidence passes without a MySQL adapter
- **WHEN** el núcleo supera pruebas ficticias pero T05 aún no está integrada
- **THEN** se registra entrega parcial y no se declara completada la issue #6

### Requirement: Reconciliation in the extraction snapshot
El adaptador MySQL SHALL ejecutar la extracción, las comprobaciones T04 y las huellas del origen
en una misma transacción consistente de lectura, antes de cerrarla. SHALL comprobar motores
transaccionales y comparar tablas nativas con las referencias independientes de T04, sin volver
a implementar sus fórmulas. Credenciales y detalles arbitrarios del driver no SHALL publicarse.

#### Scenario: Another transaction commits a payment change
- **WHEN** cambia un pago tras la extracción pero antes de consultar su referencia
- **THEN** la referencia y la huella leídas en la instantánea original conservan la versión original
- **AND** una transacción nueva puede observar la modificación confirmada

#### Scenario: An extraction query silently omits legitimate payments
- **WHEN** su resultado difiere de la referencia independiente dentro de esa instantánea
- **THEN** se bloquea la activación del conjunto y se conserva la generación anterior

### Requirement: Controlled operational diagnostics
El CLI SHALL explicar la causa controlada de un bloqueo de calidad, contrato, publicación o
exclusión, sin mostrar valores individuales, secretos o detalles arbitrarios del driver/sistema.

#### Scenario: Source quality fails within the extraction callback
- **WHEN** la conciliación T04 detecta una diferencia dentro de la instantánea T05
- **THEN** se cierra la transacción y el CLI devuelve salida fallida con el motivo controlado
- **AND** se conserva la generación previa sin publicar detalles del driver

#### Scenario: An arbitrary system error contains sensitive details
- **WHEN** falla una operación con una excepción no controlada
- **THEN** el CLI muestra un mensaje genérico sin valores del error ni traceback
