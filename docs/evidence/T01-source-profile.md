# T01 · Evidencia inicial de Olist

Preparado por David Lafuente (@davidlafuentem), con asistencia de OpenCode. Fuente original y
documentación: [Olist en Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
[metadatos oficiales](https://www.kaggle.com/api/v1/datasets/view/olistbr/brazilian-ecommerce).
Licencia indicada por el proveedor: [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

## Qué se comprobó

El 2026-12-02 se descargó el ZIP oficial con `datasetVersionNumber=2` y se perfilaron los nueve
CSV completos, sin modificarlos ni importarlos en MySQL. La API muestra versión actual 2 y un
histórico con numeración antigua diferente; el identificador inequívoco de la copia son sus
hashes, no la interpretación de ese histórico.

- Descarga pública: https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce?datasetVersionNumber=2
- SHA-256 ZIP: `967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`.
- Snapshot de resultados y nueve hashes individuales: [olist-profile.json](olist-profile.json).
- Procedimiento reproducible: [manual T01](../verification/T01.md), paso 5.

El snapshot es evidencia de una copia concreta, no una regla que obligue a que todo dataset futuro
tenga sus mismos recuentos. No incluye filas de clientes ni comentarios. Los originales no se
incorporan a esta PR. Los hashes coinciden con `data/SHA256SUMS` observado en la PR #11, todavía
no integrada al preparar esta entrega.

## Veredicto y significado

La copia es adecuada para análisis educativo de pedidos, clientes, vendedores, categorías,
pagos y entregas de Olist en marketplaces brasileños. Datos reales anonimizados, no muestra
demostrada de todo el mercado, contabilidad auditada ni fuente de costes/beneficio.
La documentación advierte múltiples artículos y vendedores por pedido y anonimización de
referencias comerciales en comentarios. No demuestra el motivo de cada ausencia o discrepancia.

Los datos observados respaldan las claves de pedidos, artículos y pagos del contrato. No se
encontraron repeticiones ni nulos en esas claves. Las incidencias conocidas exigen cobertura y
advertencias, no borrado automático. Consultar números exactos en el snapshot, no mantener
otra tabla manual competidora de recuentos.

Hallazgos que motivan reglas del contrato:
- Un pedido entregado carece de pago registrado; todos los entregados tienen artículos.
- Ocho entregados carecen de fecha real; no cuentan en el denominador de retrasos.
- Hay pagos cero y cuotas cero: no inferir ausencia de registro por importe cero.
- Existen categorías ausentes y dos categorías sin traducción: conservar artículos/importes.
- `review_id` solo no es único; `(review_id, order_id)` sí en la copia. No se verificó la causa
  de esa repetición; no atribuirla automáticamente a una reseña compartida entre pedidos.
- Prefijo postal no es clave de geolocalización; múltiples puntos y filas idénticas. No se usa
  esa tabla en el MVP ni se impone una deduplicación a la importación de T03.
- Pagos frente a productos más flete difieren en parte del origen; causas aún no establecidas.
- Unir directamente artículos y pagos multiplica importes. La cifra inflada del snapshot es
  un contraejemplo diagnóstico, nunca un factor de corrección aplicable a los datos.

En los **96.478 pedidos entregados** de esta copia, sumar sus pagos tras unirlos directamente
con sus artículos por pedido da **19.776.160,44 BRL**, frente a **15.422.461,77 BRL** sumando cada
registro de pago una vez: `(19.776.160,44 / 15.422.461,77 - 1) × 100 = 28,23 %` de inflación
(redondeado a dos decimales). El ~26 % del enunciado no se reproduce con esta población y esta
unión; no se ha verificado qué población/unión se usó allí. No es una constante universal.

Los cinco códigos de medio de pago están respaldados por
`additional_checks.payment_type_counts` en el snapshot, no por una lista incrustada en el
perfilador. `not_defined` es un valor observado, aunque el contrato lo trata como advertencia.
En geolocalización, `key: []` y los dos recuentos de clave `null` significan **no aplicable**:
no se definió ni comprobó una clave. Cero, en tablas con clave, sí significa comprobado sin casos.

## Límites

El perfilado lee CSV con biblioteca estándar, cuenta registros completos (incluidos campos
multilínea), compara claves, relaciones, importes con Decimal y fechas de retrasos. No valida
el ETL futuro, el esquema de MySQL, los gráficos, el cobro bancario ni una precisión geográfica
operativa. La revisión de los compañeros y pruebas integradas Mac/Windows siguen pendientes.

Actualización de evidencia tras revisión de Carolay (2026-12-02): solo se añaden frecuencias de
medios de pago y se aclara la no aplicabilidad de clave geográfica. Hashes, filas e importes del
origen no cambian. Valores monetarios/cuotas vacíos o inválidos interrumpen el perfilado con
archivo, número de registro CSV y campo; no se emite un JSON parcial aparentemente completo.
