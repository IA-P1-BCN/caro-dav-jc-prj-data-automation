# Procedencia del dataset

| Campo | Valor |
|---|---|
| Dataset | Brazilian E-Commerce Public Dataset by Olist |
| Origen | https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce |
| Autoría | Olist |
| Licencia | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): uso no comercial, con atribución y misma licencia |
| Copia del equipo | Release `data-v1` de este repo (`brazilian-ecommerce.zip`, **sin modificar**) |
| Descarga desde Kaggle | 2026-12-02 |
| Hashes esperados | [`data/SHA256SUMS`](../data/SHA256SUMS) (zip + 9 CSV); versión en [`data/DATASET`](../data/DATASET) |

## Contraste de autoría y licencia en origen · 2026-12-07

La [página oficial del dataset en Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
se consultó en lectura durante T10. Su bloque estructurado `application/ld+json`, de tipo
`Dataset`, identifica `creator.name` como **Olist** y `license.name` como **CC BY-NC-SA 4.0**,
con enlace a `https://creativecommons.org/licenses/by-nc-sa/4.0/`. Es una comprobación de la
declaración publicada por la fuente, no solo una repetición del texto de nuestro README.

El [resumen oficial de Creative Commons](https://creativecommons.org/licenses/by-nc-sa/4.0/)
requiere atribución y enlace, indicar modificaciones, uso no comercial y compartir las
adaptaciones bajo la misma licencia, sin restricciones adicionales incompatibles. El propio
resumen remite al [texto legal](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en)
y no garantiza otros derechos, por ejemplo privacidad. No es asesoramiento jurídico ni una
licencia automáticamente aplicable al código de todos los colaboradores.

Esta licencia se refiere al dataset y sus adaptaciones. La integridad de la copia **data-v1**
se comprueba por los hashes versionados, no por el número de versión que muestre hoy la web.
Los originales se conservan; los tres CSV de salida son una extracción/transformación según T01,
no originales de Kaggle. No se publica una nueva copia o release como parte de esta revisión.

Procedencia original documentada por Juan Carlos (@jcxk), preservada. Contraste de licencia y
esta actualización: David Lafuente (@davidlafuentem), con asistencia de OpenCode. Datos: Olist.

Los CSV no se guardan en Git (`data/raw/` está en `.gitignore`). `task data:fetch` descarga la release
y la verifica contra los hashes **versionados**, así que detecta un asset sustituido.

> **Acuerdo del equipo (2026-12-02):** Juan Carlos, Carolay y David acordaron publicar el zip sin
> modificar como release pública, que la licencia permite con atribución. Sustituye la línea "sin
> publicar originales" del enunciado de T03, que había sugerido la herramienta de planificación.

## Ficheros → tablas y recuentos reales
Las filas se cuentan como registros CSV, no como líneas, porque algunas reseñas contienen saltos de
línea dentro de comillas.

| Archivo | Tabla | Filas CSV | Filas MySQL | Enunciado |
|---|---|---:|---:|---:|
| olist_customers_dataset.csv | customers | 99.441 | 99.441 | 99.441 |
| olist_orders_dataset.csv | orders | 99.441 | 99.441 | 99.441 |
| olist_order_items_dataset.csv | order_items | 112.650 | 112.650 | 112.650 |
| olist_order_payments_dataset.csv | order_payments | 103.886 | 103.886 | 103.886 |
| olist_order_reviews_dataset.csv | order_reviews | 99.224 | 99.224 | 99.224 |
| olist_products_dataset.csv | products | 32.951 | 32.951 | 32.951 |
| olist_sellers_dataset.csv | sellers | 3.095 | 3.095 | 3.095 |
| olist_geolocation_dataset.csv | geolocation | 1.000.163 | 1.000.163 | 1.000.163 |
| product_category_name_translation.csv | categoria_traduccion | 71 | 71 | 71 |

Todos los recuentos coinciden con el enunciado, así que no hay diferencias que investigar.

## Particularidades del origen (se conservan; no se corrigen)
- **`order_reviews`:**
  - `review_id` se repite en 814 filas, porque una reseña puede cubrir varios pedidos. La clave
    única es `(review_id, order_id)`.
  - El fichero usa finales de línea CRLF, también dentro de los comentarios multilínea.
- **`categoria_traduccion`:** usa CRLF y lleva BOM UTF-8 en la cabecera.
- **`geolocation`:** tiene muchos puntos por prefijo postal y filas exactamente duplicadas (131.544 combinaciones repetidas). No lleva clave y no
  se deduplica.
- **`products`:**
  - 610 productos no tienen categoría y 2 no tienen medidas; se guardan como `NULL`.
  - Las columnas `*_lenght` mantienen la errata del origen.
- **Categorías sin traducción:** 2 categorías de `products` (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`) no aparecen en `categoria_traduccion`.
  MySQL las conserva tal cual; la regla de salida (etiqueta en portugués) está en la
  [especificación T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md).
- **`orders`:**
  - Tiene 8 estados, y se conservan todos.
  - Fechas `NULL`: 160 en `order_approved_at`, 1.783 en `order_delivered_carrier_date` y 2.965 en
    `order_delivered_customer_date`.

## Tipos
Las definiciones están en [`db/schema/`](../db/schema).
- **Identificadores:** `CHAR(32)`.
- **Prefijos postales:** `CHAR(5)`, para conservar los ceros iniciales.
- **Fechas:** `DATETIME`.
- **Importes:** `DECIMAL(10,2)`. La suma de pagos coincide exactamente con el CSV:
  16.008.872,12 BRL.
- **Coordenadas:** `DOUBLE`.
- **Valores vacíos:** el CSV vacío pasa a `NULL` solo en columnas que pueden ser nulas. Cualquier otro
  problema de conversión detiene la importación.

## Publicar una versión nueva (mantenedores)
1. Ejecutad `task data:publish:dry TAG=data-vN`. Descarga de Kaggle, muestra el cambio de hashes y
   reescribe `data/SHA256SUMS` y `data/DATASET` sin publicar nada.
2. Con el acuerdo del equipo, ejecutad `task data:publish TAG=data-vN`. Pide confirmación y se niega
   si el tag ya existe: nunca se sobrescribe una versión publicada.
3. Haced commit de `data/SHA256SUMS` y `data/DATASET` en una PR y actualizad esta página.
