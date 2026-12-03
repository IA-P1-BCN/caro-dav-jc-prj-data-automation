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
