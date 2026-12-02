# Contrato inicial Olist

## ADDED Requirements

### Requirement: Contract authority
Este documento SHALL ser la fuente autorizada de requisitos T01, versión **1**. Ejemplos y
perfilado son evidencia subordinada. Autoría: David Lafuente (@davidlafuentem), con asistencia
de OpenCode; datos originales de Olist.

#### Scenario: Consumers find contradictory definitions
- **WHEN** un consumidor o ejemplo difiere de este contrato
- **THEN** se investiga y revisa el cambio sin sobrescribir silenciosamente esta fuente

### Requirement: Population and source preservation
El sistema SHALL conservar en el origen MySQL las nueve tablas y todos los estados importados.
La población inicial de las tres salidas SHALL contener exclusivamente pedidos `delivered`.
Cancelaciones y pedidos en curso quedan fuera de esta versión, sin borrarse del origen.
Un cambio de población SHALL identificarse y revisarse, no alterar silenciosamente indicadores.

#### Scenario: Delivered order without payment
- **WHEN** un pedido entregado tiene artículos pero no registros de pago
- **THEN** permanece en pedidos y artículos, no se inventa una fila de pago y se muestra su ausencia
- **AND** se incluye en pedidos/clientes y en retrasos si sus fechas son válidas

#### Scenario: Non-delivered order
- **WHEN** el origen contiene un pedido cancelado o en curso
- **THEN** se conserva en MySQL pero no aparece en ninguna de las tres salidas iniciales

### Requirement: CSV physical format and types
Las tres salidas SHALL llamarse `pedidos.csv`, `articulos.csv` y `pagos.csv`, con cabecera única
y columnas en el orden de las tablas siguientes, sin índice añadido ni columnas no acordadas.

#### Scenario: Consumers exchange the agreed files
- **WHEN** se escribe o lee cualquiera de las tres salidas
- **THEN** se aplica el formato y representación siguiente:

SHALL usar UTF-8 sin BOM, coma, punto decimal y comillas dobles con escape CSV estándar cuando
sea necesario. Los lectores SHALL procesar registros CSV, no contar líneas físicas.
Los nulos SHALL representarse como campo vacío, no `0`, `None`, `nan` o una fecha inventada.
Identificadores SHALL conservarse como texto (los originales son hashes de 32 caracteres;
los ejemplos ficticios pueden ser cortos). Fechas SHALL tener formato `YYYY-MM-DD HH:MM:SS`,
sin inventar zona horaria. Dinero SHALL ser decimal exacto en BRL con dos decimales y sin miles.
Enteros SHALL escribirse sin parte decimal. Campos obligatorios vacíos SHALL bloquear salida.

#### Scenario: Preserve representation
- **WHEN** se exporta una fecha ausente o un identificador de origen
- **THEN** el nulo queda vacío y el identificador conserva su texto sin conversión numérica

### Requirement: Order dataset contract
`pedidos.csv` SHALL tener una fila por `order_id` con el esquema obligatorio siguiente.

#### Scenario: Validate the order schema
- **WHEN** se genera pedidos.csv
- **THEN** se comprueban estas columnas, tipos y restricciones:

| Columna | Tipo lógico | ¿Nulo? | Regla |
|---|---|---|---|
| order_id | texto | No | Clave única |
| customer_unique_id | texto | No | Persona; puede repetirse entre pedidos |
| customer_state | texto | No | Una de las 27 siglas UF brasileñas |
| order_status | texto | No | Exactamente `delivered` |
| order_purchase_timestamp | fecha-hora | No | Referencia de filtros y meses |
| order_delivered_customer_date | fecha-hora | Sí | Ausente/incoherente: advertencia y exclusión de retrasos |
| order_estimated_delivery_date | fecha-hora | Sí | Ausente/incoherente: advertencia y exclusión de retrasos |

Las siglas UF admitidas son AC, AL, AP, AM, BA, CE, DF, ES, GO, MA, MT, MS, MG, PA, PB, PR, PE,
PI, RJ, RN, RS, RO, RR, SC, SP, SE y TO. Una fecha no vacía pero imposible de interpretar SHALL
bloquear publicación; una fecha interpretable pero anterior a la compra según las reglas de
retrasos SHALL producir advertencia, sin eliminar el pedido.

#### Scenario: Same person buys twice
- **WHEN** dos pedidos distintos tienen el mismo customer_unique_id
- **THEN** son dos pedidos y una persona, no un duplicado de pedidos

### Requirement: Item dataset contract
`articulos.csv` SHALL tener una fila por `(order_id, order_item_id)` con el esquema obligatorio siguiente.

#### Scenario: Validate the item schema
- **WHEN** se genera articulos.csv
- **THEN** se comprueban estas columnas, tipos y restricciones:

| Columna | Tipo lógico | ¿Nulo? | Regla |
|---|---|---|---|
| order_id | texto | No | Referencia a pedidos.csv |
| order_item_id | entero | No | Mayor que cero; distingue registros dentro del pedido |
| product_id | texto | No | Producto de origen; puede repetirse |
| seller_id | texto | No | Vendedor de origen |
| product_category_name | texto | Sí | Categoría original en portugués |
| product_category_name_english | texto | Sí | Traducción disponible |
| price | decimal BRL | No | Mayor que cero en este contrato inicial |
| freight_value | decimal BRL | No | Mayor o igual que cero |

La clave compuesta SHALL ser única y sin nulos. No se deduplica por producto, precio o vendedor.
No se exige que el número de artículo represente cronología de incorporación al carrito.
La falta de categoría SHALL mostrar «Sin categoría». Si existe categoría original sin traducción,
SHALL conservarse y usarse el portugués como etiqueta; no descartar el artículo ni su importe.
La agrupación SHALL usar categoría original, no solo etiqueta traducida; sin categoría es un
grupo separado. Una traducción sin categoría original SHALL investigarse como inconsistencia.

#### Scenario: Two units of the same product
- **WHEN** un pedido tiene dos registros del mismo producto con order_item_id 1 y 2
- **THEN** ambos se conservan y suman sus respectivos importes

#### Scenario: Missing translation
- **WHEN** una categoría original no tiene traducción
- **THEN** el artículo permanece con inglés vacío y etiqueta portuguesa, sin cambiar su importe

### Requirement: Payment dataset contract
`pagos.csv` SHALL tener una fila por `(order_id, payment_sequential)` con el esquema obligatorio siguiente.

#### Scenario: Validate the payment schema
- **WHEN** se genera pagos.csv
- **THEN** se comprueban estas columnas, tipos y restricciones:

| Columna | Tipo lógico | ¿Nulo? | Regla |
|---|---|---|---|
| order_id | texto | No | Referencia a pedidos.csv |
| payment_sequential | entero | No | Mayor que cero |
| payment_type | texto | No | Código original conservado |
| payment_installments | entero | No | Mayor o igual que cero; cero se advierte |
| payment_value | decimal BRL | No | Mayor o igual que cero |

La clave compuesta SHALL ser única y sin nulos. payment_value SHALL contarse una sola vez por
registro y NO multiplicarse por payment_installments. Los cinco códigos observados de medio de
pago son `credit_card`, `boleto`, `voucher`, `debit_card` y `not_defined`. SHALL conservarse sin
sustitución; `not_defined` y cualquier código nuevo no vacío generan advertencia para revisión.
Los otros cuatro códigos conocidos no generan esa advertencia. Un código vacío sigue siendo
un error bloqueante por incumplir el campo obligatorio.
Un registro de pago cero SHALL conservarse. Su presencia no significa ausencia de registro.
Importes negativos, no finitos o con precisión distinta de la acordada SHALL bloquear salida
y requerir investigación, no borrado o redondeo correctivo automático.

#### Scenario: Installments do not multiply payment
- **WHEN** un registro tiene payment_value 120.00 y payment_installments 3
- **THEN** aporta 120.00 BRL al indicador, no 360.00 BRL

#### Scenario: Zero payment record
- **WHEN** hay un registro con payment_value 0.00
- **THEN** se conserva y cuenta para cobertura de registros, sin asumir pago ausente

#### Scenario: Undefined or new payment type
- **WHEN** un registro contiene `not_defined` o un código nuevo no vacío
- **THEN** se conserva el código original y se genera advertencia, sin eliminar su importe
- **AND** un payment_type vacío bloquea publicación por campo obligatorio ausente

### Requirement: Referential integrity and safe joins
Cada artículo y pago exportado SHALL tener order_id en pedidos.csv. Cada pedido entregado SHALL
tener al menos un artículo; su ausencia bloquea publicación en esta versión.

#### Scenario: Reconcile relationships and preserve missing information
- **WHEN** se relacionan los tres conjuntos de registros
- **THEN** se aplican estas reglas:

La ausencia de
pagos SHALL generar advertencia y cobertura explícita, no exclusión automática del pedido.
Las referencias de origen a cliente/producto/vendedor SHALL existir. Falta de traducción no es
referencia rota obligatoria. Las consultas SHALL preservar registros sin categoría/traducción.

La implementación SHALL filtrar pedidos primero y restringir artículos/pagos a sus IDs para
sumar cada tabla por separado. Si se necesita una tabla por pedido, SHALL agregar artículos
y pagos independientemente a una fila por pedido antes de LEFT JOIN desde pedidos.
Unir artículos y pagos directamente por pedido y sumar importes SHALL estar prohibido.

#### Scenario: Two items and two payments
- **WHEN** un pedido tiene productos 10.00 + 20.00, flete 1.00 + 2.00 y pagos 13.00 + 20.00
- **THEN** productos son 30.00, flete 3.00 y pagos 33.00 BRL
- **AND** no se presentan 66.00 BRL de pagos por las cuatro combinaciones de una unión directa

### Requirement: Shared filters
Todos los indicadores y gráficos SHALL usar los mismos pedidos seleccionados por fecha de
compra y estado del cliente.

#### Scenario: Apply a shared selection
- **WHEN** se configuran fechas y estados
- **THEN** se aplica la selección siguiente a todas las vistas:

El intervalo SHALL incluir ambos días completos: desde las
00:00:00 del inicio hasta antes de las 00:00:00 del día posterior al fin. Inicio posterior a fin
SHALL mostrar error comprensible, sin ejecutar un cálculo ambiguo. Sin restricción geográfica
SHALL significar todos los estados; selección explícita sin coincidencias da conjunto vacío.
Una lista explícitamente vacía SHALL significar ningún estado (cero pedidos), no todos.
La interfaz SHALL comenzar con todos los estados seleccionados; desmarcarlos todos deja cero
pedidos. En los ejemplos, `states: null` significa sin restricción y `states: []` ninguno.
Los estados elegibles SHALL derivarse de los pedidos de la generación completa; no desaparecer
por aplicar otro filtro. Fecha inicial/final predeterminadas SHALL cubrir esa generación.

#### Scenario: Inclusive end date
- **WHEN** se selecciona hasta 2017-01-31 y hay compra a las 23:59:59 de ese día
- **THEN** se incluye; una compra el 2017-02-01 a las 00:00:00 se excluye

#### Scenario: Explicitly empty state selection
- **WHEN** se desmarcan todos los estados o se proporciona una lista de estados vacía
- **THEN** la selección no contiene pedidos y se aplica la presentación de conjunto vacío
- **AND** quitar la restricción geográfica es una operación distinta, que incluye todos los estados

### Requirement: KPI definitions
Sobre los pedidos seleccionados S, el dashboard SHALL mostrar cinco indicadores según las
fórmulas siguientes, con cobertura visible y sin imputar información desconocida.

#### Scenario: Calculate the five indicators
- **WHEN** existe una selección de pedidos S
- **THEN** se aplican las fórmulas, denominadores y reglas siguientes:

| Indicador | Definición |
|---|---|
| Pedidos entregados | Número de order_id distintos en S |
| Clientes compradores | Número de customer_unique_id distintos en S |
| Clientes con compra repetida (%) | 100 × personas con al menos dos pedidos en S / personas distintas en S |
| Importe registrado en pagos (BRL) | Suma exacta de payment_value de registros cuyo order_id pertenece a S |
| Entregas con retraso (%) | 100 × pedidos tardíos válidos en S / pedidos con fechas válidas para retrasos en S |

Para retrasos, ambas fechas de entrega SHALL existir y ser interpretables. Entrega real anterior
a compra (comparación fecha-hora) o día estimado anterior al día de compra SHALL excluir el
pedido solo de este cálculo y generar advertencia. Retraso SHALL significar día real posterior
al día estimado; entregar durante el día estimado no cuenta como retraso.

Porcentajes SHALL calcularse sin redondeo intermedio y mostrarse a dos decimales con mitad
hacia arriba. Denominador cero SHALL mostrar «Sin datos», nunca dividir por cero o fingir 0 %.
Selección vacía SHALL mostrar pedidos/clientes 0 y medidas monetarias/porcentajes «Sin datos».
Si hay pedidos pero ningún registro de pago, el importe SHALL mostrarse «No disponible», no 0.
Si hay registros cuya suma conocida es cero, SHALL mostrarse 0.00 BRL.

Junto al indicador monetario SHALL mostrarse pedidos con/sin registro de pago de S. Los importes
conocidos pueden mostrarse con cobertura parcial, identificados como registros disponibles,
no como totalidad cobrada. Junto a retrasos SHALL mostrarse pedidos excluidos por fechas.
No se infiere beneficio, comisión, liquidación bancaria o cobro efectivo de cada cuota.

#### Scenario: Repeat buyer depends on selection
- **WHEN** una persona tiene dos pedidos, pero solo uno entra en las fechas seleccionadas
- **THEN** no cuenta como repetidora dentro de esa selección

#### Scenario: Missing dates and no payment
- **WHEN** falta fecha real o falta registro de pago en un pedido entregado
- **THEN** se conservan los recuentos de pedidos/clientes y cada indicador muestra su cobertura

### Requirement: Charts and interpretation
El dashboard SHALL mostrar cuatro gráficos bajo los filtros compartidos, con agrupaciones y
orden explícitos que no atribuyan a vendedores importes ajenos.

#### Scenario: Render the four analysis axes
- **WHEN** se visualiza la selección común
- **THEN** se muestran estos gráficos y reglas de interpretación:

1. Personas con exactamente una compra frente a personas con dos o más en S.
2. Importe registrado en pagos por estado del cliente; señalar estados con cobertura incompleta.
3. Número de pedidos por mes de compra, orden cronológico; mostrar meses sin pedidos como cero
   dentro del intervalo seleccionado e identificar meses/años con cobertura parcial.
4. Clasificación por importe de productos, selector vendedores/categorías, hasta diez primeros
   y tabla completa. Sumar price, no payment_value ni freight_value.

La clasificación SHALL ordenar importe descendente y desempatar por seller_id o categoría
original ascendente; categoría ausente al final de empates. No agrupar por etiqueta traducida.
El gráfico top diez SHALL identificarse como parcial; no presentarse como total del marketplace.
El filtro geográfico SHALL referirse al cliente, también al clasificar vendedores.

#### Scenario: Seller ranking
- **WHEN** un pedido contiene artículos de dos vendedores
- **THEN** cada vendedor recibe solo el importe de sus artículos, nunca el pago completo del pedido

### Requirement: Blocking errors and source warnings
La publicación SHALL bloquearse por esquema/tipos inválidos, claves obligatorias ausentes o
repetidas, relaciones obligatorias rotas, importes inválidos, pedido sin artículos y diferencias
de recuentos/importes entre salida y registros seleccionados de origen para el mismo concepto.

#### Scenario: Distinguish invalid transformations from source limitations
- **WHEN** se ejecutan las comprobaciones de calidad
- **THEN** se aplican las reglas de bloqueo anteriores y las excepciones documentadas siguientes:

Ninguna fila SHALL borrarse automáticamente por repetir clave; conservar original, localizar
origen/importación/consulta y resolver con evidencia. Una depuración requiere regla aprobada.

SHALL advertirse, sin descartar pedidos/artículos/pagos válidos, sobre ausencia de pagos,
fechas de entrega ausentes/incoherentes, categoría/traducción ausente, cuotas cero y códigos de
pago no definidos. Pagos frente a productos más flete SHALL ser un diagnóstico registrado,
no una igualdad universal: el origen ya tiene diferencias. Aumento/cambio de incidencias frente
a una copia identificada SHALL investigarse, sin asumir que todos los datos futuros son válidos.

#### Scenario: Conflicting item key
- **WHEN** aparece dos veces la misma combinación order_id y order_item_id
- **THEN** se bloquea la publicación y se informa, sin eliminar la última fila arbitrariamente

#### Scenario: Source discrepancy versus transformation error
- **WHEN** pagos y productos más flete difieren ya en el origen
- **THEN** se conserva cada importe y se registra el diagnóstico
- **AND** una diferencia entre CSV de pagos y esos mismos pagos de origen sí bloquea publicación

### Requirement: Consistent publication and traceability
Las tres salidas SHALL pertenecer a una misma generación validada. Error en cualquier salida
SHALL impedir activar el conjunto nuevo; conservar última generación válida e indicar su fecha.

#### Scenario: Activate and identify a complete generation
- **WHEN** una ejecución prepara una salida nueva
- **THEN** se aplican estas reglas de consistencia y trazabilidad:

Sin generación previa SHALL mostrarse que no hay datos válidos disponibles. Lectura durante
actualización y ejecuciones concurrentes SHALL no exponer mezclas. Repetir con igual origen
SHALL conservar contenido de negocio; ID/fecha de ejecución pueden cambiar.
SHALL identificarse versión de contrato, código, hashes de datos, ejecución, recuentos y
advertencias sin secretos. Son requisitos futuros, no capacidades implementadas ni comprobadas
por T01: [T06 / #6](https://github.com/IA-P1-BCN/caro-dav-jc-prj-data-automation/issues/6)
implementará la publicación; [T07 / #7](https://github.com/IA-P1-BCN/caro-dav-jc-prj-data-automation/issues/7)
y [T08 / #8](https://github.com/IA-P1-BCN/caro-dav-jc-prj-data-automation/issues/8) coordinarán
el protocolo físico y la lectura del dashboard con T06.

#### Scenario: Failure during generation
- **WHEN** falla un archivo mientras existe una salida anterior válida
- **THEN** ningún consumidor ve un conjunto parcial y se conserva la salida anterior identificada
