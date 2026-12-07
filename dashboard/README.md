# Dashboard

Interfaz en Streamlit de las issues [#7](../../issues/7) (T07) y
[#8](../../issues/8) (T08). Lee la generación de CSV que publica el ETL y
muestra cinco indicadores, cuatro gráficos y dos filtros.

La instalación del proyecto completo está en el README de la raíz. Esta guía
cubre solo el dashboard.

## Qué lee, y qué no

El dashboard **no se conecta a MySQL**. Lee `pedidos.csv`, `articulos.csv` y
`pagos.csv`, y nada más. No hay driver de base de datos ni en el código ni en
la imagen, así que no es una promesa que haya que revisar: no puede
conectarse.

Una **generación** es el conjunto de tres CSV preparado y validado en una
misma ejecución del ETL. El acuerdo físico con T06 está en
[`docs/development.md`](../docs/development.md#publicacion-csv) y la carpeta de
publicación tiene esta forma:

```text
output/
├── actual.json              {"generacion": "<id>"}
└── generaciones/
    └── <id>/
        ├── pedidos.csv
        ├── articulos.csv
        ├── pagos.csv
        └── _manifiesto.json
```

La carpeta raíz es la que indique `DASHBOARD_DATA_DIR`, y si no está,
`output/`. A partir de ahí:

1. **Con selector**, se lee la generación que nombre `actual.json`, y esa
   generación queda **fijada para la sesión**. Streamlit vuelve a ejecutar la
   página entera en cada cambio de filtro, así que sin fijarla, mover una
   fecha podría cambiar además los datos de base. Si el ETL activa otra, la
   pantalla lo dice y ofrece un botón para pasar a ella: nadie cambia de datos
   sin pedirlo. Si la fijada desaparece, se pasa a la activa.
2. **Sin selector pero con tres CSV sueltos** en la raíz, se leen avisando de
   que no son una generación publicada: sin manifiesto no hay con qué
   comprobar los archivos. Sirve para revisar la interfaz, no para dar una
   cifra por buena.
3. **Sin nada**, se usan `dashboard/fixtures/` y el aviso empieza diciendo
   «No hay datos válidos disponibles», con el literal acordado, para que
   nadie tome esas cifras por Olist. Si la carpeta la fijó alguien con la
   variable de entorno, no se pasa a la demostración: se da el error, porque
   quien la configuró espera datos reales.

Antes de calcular nada se comprueba que lo leído es lo que el ETL validó:

| Comprobación | Qué evita |
| :--- | :--- |
| El selector es un archivo normal, con una sola clave, y su identificador cumple el patrón acordado | Que un selector con `../..` lea archivos de fuera, o que un enlace roto pase por «todavía no hay datos» |
| El manifiesto es de esa generación y de la versión que este lector entiende | Interpretar campos que pueden significar otra cosa |
| El manifiesto trae **todas** sus evidencias y bien tipadas: hash, bytes y filas de cada archivo, los tres totales y las advertencias | Que una evidencia ausente se salte su comprobación en silencio, que es lo contrario de validar |
| El SHA-256 y el tamaño de cada CSV coinciden con el manifiesto | Mostrar una generación a medio escribir, una mezcla de dos o un archivo tocado a mano |
| Las filas leídas y los importes sumados coinciden con los del manifiesto | Que una lectura que se deja filas por el camino pase callada |
| Las reglas del contrato de datos: claves, tipos, población, referencias | Cifras falsas con una salida válida solo de aspecto |

Nunca se lee una salida parcial, y con selector no se buscan CSV sueltos como
sustituto: si la generación activa no se puede usar, se dice cuál es el
problema. Si ya había una generación **publicada** leída y válida, se sigue
mostrando identificada como **anterior**, en vez de dejar la página en blanco.
Lo que nunca se conserva así son las fixtures: no son una generación, y
presentarlas como la anterior borraría el aviso de que son ficticias.

Los importes del manifiesto los concilió el ETL contra consultas
independientes del origen dentro de la misma instantánea, así que cuadrar con
ellos es cuadrar con MySQL para la selección completa. La trazabilidad de la
generación —ejecución, fecha, versión del contrato, revisión del código,
hashes, recuentos del origen— se despliega en la cabecera.

## Cómo ejecutarlo

Con Docker, desde la raíz del repositorio:

```bash
docker compose --profile dashboard up dashboard
```

> El servicio `dashboard` de `compose.yaml` es de la issue
> [#3](../../issues/3) y ya está en `main`. Monta `./output` en
> `/app/output` **en solo lectura**: el dashboard consume la publicación del
> ETL, no la produce.

Sin Docker:

```bash
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

Se abre en <http://localhost:8501>. Con datos reales se apunta a la **raíz de
publicación**, la que contiene `actual.json` y `generaciones/`, no a una
carpeta de CSV:

```bash
DASHBOARD_DATA_DIR=output streamlit run dashboard/app.py
```

## Qué muestra

Población: pedidos con estado `delivered`. Fecha de referencia: la de compra.

Importes en **BRL**, el real brasileño: Olist es un marketplace de Brasil y el
dataset registra el dinero en esa moneda. No se convierte a euros, porque
haría falta un tipo de cambio y una fecha que el dataset no trae, y el
contrato de T01 pide el importe en BRL. Los importes llevan siempre dos
decimales, como pide el contrato, para que la cifra concilie con la de T01.

**Filtros** (barra lateral, afectan a todo):

| Filtro | Detalle |
| :--- | :--- |
| Periodo de compra | Ambos extremos incluidos. Por fecha de compra, no de entrega. Las fechas se escriben en día/mes/año |
| Estado del cliente | El de la persona que compra, nunca el del vendedor. Son estados de Brasil: se muestran como `SP — São Paulo` |

**Indicadores:**

| # | Indicador | Cómo se calcula |
| ---: | :--- | :--- |
| 1 | Pedidos entregados | Pedidos distintos en la selección |
| 2 | Personas compradoras | Distintas por `customer_unique_id`, no por pedido |
| 3 | Repiten compra | % con dos o más pedidos **dentro de la selección** |
| 4 | Importe registrado en pagos | Suma de la tabla de pagos de esos pedidos |
| 5 | Entregas tardías | % entregadas después del día estimado |

**Gráficos**, uno por eje del análisis:

| Eje | Gráfico | Lo que señala |
| :--- | :--- | :--- |
| Clientes | Personas con una compra frente a repetidoras | El reparto, con su porcentaje escrito |
| Geografía | Importe de pagos por estado del cliente | Un `*` y la barra rayada marcan los estados con pedidos sin registro de pago; los que no tienen ningún pago se nombran aparte, porque su importe es «No disponible» y no cero |
| Tiempo | Pedidos por mes de compra | Los meses sin pedidos salen a cero; el punto hueco marca los meses que la selección o los datos no cubren enteros |
| Vendedores | Importe de productos, con selector vendedores/categorías | Los diez primeros, identificados como parciales; la tabla completa va debajo con el mismo criterio |

## Decisiones que se notan al usarlo

**El indicador 4 no es facturación.** Es lo que registran los pagos de esos
pedidos. No es beneficio, ni ingresos de Olist, ni una cifra contable, y la
interfaz lo dice con esas palabras.

**Hay tres huecos distintos, y no significan lo mismo.** Sin selección, las
medidas monetarias y los porcentajes dicen «Sin datos». Si hay pedidos pero
ninguno tiene registro de pago, el importe dice «No disponible»: no se conoce,
y no es cero. Si hay registros y suman cero, entonces sí se muestra 0,00 BRL.
Junto al indicador aparece siempre sobre cuántos de los pedidos seleccionados
hay registro de pago, porque un importe sin su cobertura se lee como la
totalidad cobrada.

**Los porcentajes redondean la mitad hacia arriba**, calculados con `Decimal`
desde los recuentos enteros. Python redondea al par por defecto: 0,125 % daría
0,12 % en vez de 0,13 %, y no coincidiría con las cifras de T01.

**Las categorías se agrupan por su nombre original en portugués**, no por la
traducción. Agrupar por la etiqueta juntaría en un mismo montón todas las
categorías sin traducir y los productos sin categoría. La etiqueta es la
traducción cuando existe, el portugués cuando no, y «Sin categoría» cuando no
hay categoría original.

**Repetir se mide dentro de la selección.** Quien compró en enero y en junio,
con el filtro puesto en enero, no es repetidora. Es lo que pide el contrato,
y cambia el resultado respecto a mirar el historial completo.

**Entregar el día estimado no es retraso.** Se comparan días naturales, así
que una entrega a las 23:50 del día previsto llega a tiempo. Salen del cálculo
los pedidos sin alguna de las dos fechas y los incoherentes, que el contrato
define de dos formas: entrega real anterior a la compra comparando fecha y
hora, y día estimado anterior al día de compra. Los excluidos se cuentan
aparte, a la vista.

**Artículos y pagos no se unen entre sí.** Los filtros se aplican a los
pedidos y las otras dos tablas se restringen por esos pedidos. Unirlas
multiplicaría las filas: con las fixtures el importe pasaría de 1.463,00 a
1.628,00. Es la trampa del grano del enunciado, que en Olist real ronda el
26 %. Hay un test que fija ese número.

**El ranking usa el precio del producto**, sin flete y sin el importe pagado.
Un pedido con artículos de dos vendedores reparte el importe de cada uno: nadie
recibe el pago completo del pedido. El gráfico enseña diez y lo dice; el total
del marketplace no es eso, y la tabla completa está debajo con el mismo orden.

**Un mes a medias no es una caída de ventas.** El último mes de una salida de
Olist está cortado, y su bajada en la línea se lee como un desplome cuando lo
único que pasa es que faltan días. El punto hueco y el globo de datos dicen
cuántos días se están contando. Lo mismo con el periodo elegido: empezar el
día 10 deja ese mes incompleto.

**Un periodo al revés es un error, no cero pedidos.** Si el inicio fuese
posterior al fin, devolver cero se leería como «no hubo ventas en esas
fechas», que es una afirmación sobre los datos y no sobre los filtros.

**Los nombres de los estados son solo presentación.** El dato sigue siendo el
código de dos letras —`SP`, `RJ`, `MG`— en los CSV, en los filtros y en todos
los cálculos. La tabla de los 27 nombres está en `config.py` y se aplica al
escribir en pantalla. Un código que no esté en la tabla se muestra tal cual,
para que un valor inesperado se vea en vez de desaparecer. Los nombres van en
portugués, que es como se llaman.

## Archivos

| Archivo | Qué hace |
| :--- | :--- |
| `app.py` | La página: filtros, indicadores, gráficos y tabla |
| `config.py` | Rutas y nombres de columna. **Lo único que cambia si el contrato cambia** |
| `tablas.py` | Elige la generación, lee los CSV y los comprueba contra el manifiesto y el contrato. Solo pandas, así que se puede probar |
| `data_loader.py` | Lo único que depende de Streamlit: la caché |
| `metrics.py` | Los cinco indicadores y los cuatro agregados. Funciones puras |
| `charts.py` | Los cuatro gráficos |
| `fixtures/` | Datos ficticios y sus totales calculados a mano |
| `tests/test_metrics.py` | Cálculos, filtros, cobertura y etiquetas |
| `tests/test_salida.py` | Lectura y bloqueos del contrato de datos |
| `tests/test_generacion.py` | Selector, manifiesto, integridad y lectura durante una actualización |
| `tests/test_contrato_t01.py` | Los cinco indicadores contra los siete casos de aceptación de T01 |
| `tests/test_publicacion_t06.py` | Una generación publicada por el módulo real de T06, leída por el dashboard |
| `tests/test_graficos.py` | Lo que dibujan los gráficos: el top diez, las marcas de cobertura y los huecos |
| `tests/test_pantalla.py` | La página entera con el arnés de Streamlit, sin navegador |
| `tests/test_revision_t08.py` | Un caso por punto de la revisión de jcxk sobre T08, para que ninguno vuelva |

Los cálculos están separados de la interfaz a propósito: `metrics.py` recibe
DataFrames y devuelve números, sin importar Streamlit. Por eso las pruebas se
ejecutan sin levantar el dashboard.

## Pruebas

```bash
pytest dashboard/tests -v
```

O dentro del contenedor, montando el repositorio encima, que es como se
verifican sin instalar nada en la máquina:

```bash
docker run --rm -v "$PWD:/app:ro" -w /app dashboard-olist \
  sh -c "pip install -q --user pytest && python -m pytest dashboard/tests -q -p no:cacheprovider"
```

Se monta el repositorio entero, y no solo `dashboard/`: las pruebas del
contrato leen los ejemplos de T01 de `docs/verification/` y la de publicación
importa `etl/publication/store.py`. Montando solo la carpeta del dashboard, las
primeras fallaban y la última se saltaba sin decir nada. Lo señaló jcxk al
revisar T08.

La imagen no lleva las pruebas: una imagen de ejecución no tiene por qué. Y
corre como usuario `panel`, no como root, así que `-p no:cacheprovider` evita
que pytest intente escribir su caché en `/app`.

131 pruebas. Sin MySQL y sin Olist real: los datos son las fixtures y los
ejemplos ficticios de T01. Los valores esperados están calculados a mano en
[`fixtures/README.md`](fixtures/README.md) y en
[`docs/verification/t01_examples.json`](../docs/verification/t01_examples.json):
ninguno lo produce la función que se está probando.

Los archivos que necesitan Streamlit —`test_pantalla.py`, `test_graficos.py`
y `test_revision_t08.py`— se saltan solos si no está, porque el perfil de EDA
de T02 no lo instala. `test_publicacion_t06.py` **no** se salta: importa el
publicador de T06 con un import normal, de modo que si cambia de sitio la
prueba falle en vez de desaparecer.

Las evidencias de la verificación —versiones, comandos y resultados reales,
incluidos los que quedan pendientes— están en
[`docs/verification/T07.md`](../docs/verification/T07.md) y
[`docs/verification/T08.md`](../docs/verification/T08.md).

## Lo que queda por comprobar

El contrato de datos ([#1](../../issues/1), T01) y el acuerdo de publicación
([#6](../../issues/6), T06) **están acordados y en `main`**, y este bloque los
sigue: los nombres de columna de `config.py` son los del contrato, la lectura
usa el selector y el manifiesto de T06, y las comprobaciones de integridad se
ejecutan antes de calcular.

Lo que todavía no se ha hecho es el recorrido con **Olist real**: publicar una
generación desde MySQL con los nueve CSV originales y contrastar las cifras del
dashboard con consultas SQL independientes. Hace falta Docker, el dataset
descargado y las consultas de T04. Va en [#9](../../issues/9) (Windows) y
[#10](../../issues/10) (Mac), y mientras no se haga, las cifras probadas son
las de datos ficticios.

En las rutas ya no queda nada provisional: `output/` es la raíz de publicación
del acuerdo de T06, y `dashboard/tests/` es lo que ejecuta el runner común de
T02 (`tools/python_checks.py`). Lo que queda pendiente es el recorrido con
Olist real de los dos párrafos de arriba.

---

Autoría de este bloque: Carolay ([@carovasq](https://github.com/carovasq)),
con asistencia de Claude (Claude Code). Declararlo es lo que pide la issue
[#10](../../issues/10): atribuciones precisas, y asistencia de IA sin
atribuir comprensión no evaluada.
