# Consultas SQL (T04)

Las tres consultas que la ETL (T05/T06) ejecuta contra MySQL para generar `pedidos.csv`,
`articulos.csv` y `pagos.csv`. Las columnas, claves y reglas salen de la
[especificación de T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md);
aquí no se redefinen.

| Fichero | Salida | Una fila por | Filas con `data-v1` |
|---|---|---|---|
| [pedidos.sql](pedidos.sql) | `pedidos.csv` | `order_id` | 96.478 |
| [articulos.sql](articulos.sql) | `articulos.csv` | `(order_id, order_item_id)` | 110.197 |
| [pagos.sql](pagos.sql) | `pagos.csv` | `(order_id, payment_sequential)` | 100.756 |

## Cómo usarlas
- **La ETL lee estos ficheros tal cual**, sin copiarlos: un único `SELECT` por fichero, con `;` final
  y sin `;` en los comentarios. **Nada después del `;` final**, ni siquiera un comentario: el script
  y la ETL quitan ese `;` para meter la consulta dentro de otra. No modifican nada en MySQL.
- `queries/checks/blocking.sql` y `reconcile.sql` también los ejecuta la ETL (T06) antes de
  publicar: sus nombres de columna y los ocho conceptos de conciliación son una interfaz.
  Cambiarlos rompe la publicación.
- Devuelven **tipos nativos** de MySQL: `CHAR` para los ID, `DATETIME`, `DECIMAL(10,2)` para el
  dinero y `SMALLINT` para los enteros. La ETL los escribe en el formato CSV de T01 (fechas
  `YYYY-MM-DD HH:MM:SS`, dos decimales, nulo como campo vacío). El importe no debe pasar por `float`.
- Salen ordenadas por su clave, así que repetir la consulta da el mismo contenido.

## Reglas que aplican
- **Población:** solo pedidos `delivered`. El resto de estados sigue en MySQL.
- **Grano:** artículos y pagos no se unen entre sí. Cada consulta solo une con tablas por su
  clave primaria (`orders`, `customers`, `products`, `categoria_traduccion`), así que ninguna
  unión multiplica filas.
- **Nada se oculta:** no hay `DISTINCT` ni filtros de limpieza.
  - Los clientes y los productos se unen con `LEFT JOIN`. Una referencia rota a cliente, producto
    o vendedor aparece como nulo o huérfano y `task queries:check` la **bloquea**.
  - La categoría o la traducción ausente queda como nulo y solo genera un **aviso**: el artículo
    se conserva con su importe.

## Comprobaciones
```bash
task queries:show Q=pedidos N=5   # cabecera, primeras filas y recuento
task queries:check                # bloqueos + conciliación (falla si algo no es 0), avisos y ejemplos
```
Están en [checks/](checks/) y prueban **exactamente** estas consultas: el script sustituye
`__PEDIDOS__`, `__ARTICULOS__` y `__PAGOS__` por el texto de cada fichero.

| Fichero | Qué comprueba | ¿Bloquea? |
|---|---|---|
| `blocking.sql` | Claves repetidas, obligatorios vacíos, estado, UF, rangos, huérfanos, pedido sin artículos y referencias rotas | Sí, si algo no es 0 |
| `reconcile.sql` | Recuentos e importes de cada salida frente a consultas de referencia independientes sobre las tablas originales, con la misma población y `DECIMAL` exacto sin tolerancia | Sí, si hay alguna diferencia |
| `diagnostics.sql` | Avisos del origen que T01 conserva: sin pago, fechas, categorías, traducciones sin uso, cuotas 0, pago 0, tipo no reconocido, pagos ≠ productos + flete | No |
| `examples.sql` | Pedidos reales con varios artículos y varios pagos, y lo que daría la unión prohibida | No |

Resultados reales: [docs/verification/T04.md](../docs/verification/T04.md).
