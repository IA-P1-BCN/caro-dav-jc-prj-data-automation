# Dashboard

Interfaz en Streamlit de la issue [#7](../../issues/7) (T07). Lee los tres CSV
que publica el ETL y muestra cinco indicadores, cuatro gráficos y dos filtros.

La instalación del proyecto completo está en el README de la raíz. Esta guía
cubre solo el dashboard.

## Qué lee, y qué no

El dashboard **no se conecta a MySQL**. Lee `pedidos.csv`, `articulos.csv` y
`pagos.csv`, y nada más. No hay driver de base de datos ni en el código ni en
la imagen, así que no es una promesa que haya que revisar: no puede
conectarse.

Busca los datos en este orden:

1. La carpeta que indique la variable `DASHBOARD_DATA_DIR`.
2. `output/`, si están los tres archivos.
3. `output/`, si está **alguno** de los tres: una generación a medio escribir
   no se trata como «no hay datos», y da un error que nombra lo que falta.
4. `dashboard/fixtures/`, y entonces avisa en pantalla de que son datos de
   demostración.

Nunca se lee una salida parcial, porque mezclaría dos ejecuciones. Y si
`DASHBOARD_DATA_DIR` apunta a una carpeta incompleta, da error en vez de caer
en las fixtures sin decirlo.

## Cómo ejecutarlo

Con Docker, desde la raíz del repositorio:

```bash
docker compose --profile dashboard up dashboard
```

> El servicio `dashboard` de `compose.yaml` es de la issue
> [#3](../../issues/3). Mientras no exista, se ejecuta a mano.

Sin Docker:

```bash
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

Se abre en <http://localhost:8501>. Con datos reales:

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

| Eje | Gráfico |
| :--- | :--- |
| Clientes | Personas con una compra frente a repetidoras |
| Geografía | Importe de pagos por estado del cliente |
| Tiempo | Pedidos por mes de compra |
| Vendedores | Importe de productos, con selector vendedores/categorías |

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
| `tablas.py` | Lee los CSV, los comprueba, el manifiesto y la huella de la generación. Solo pandas, así que se puede probar |
| `data_loader.py` | Lo único que depende de Streamlit: la caché |
| `metrics.py` | Los cinco indicadores y los cuatro agregados. Funciones puras |
| `charts.py` | Los cuatro gráficos |
| `fixtures/` | Datos ficticios y sus totales calculados a mano |
| `tests/test_metrics.py` | Cálculos, filtros y etiquetas |
| `tests/test_salida.py` | Lectura, bloqueos, manifiesto y segunda generación |

Los cálculos están separados de la interfaz a propósito: `metrics.py` recibe
DataFrames y devuelve números, sin importar Streamlit. Por eso las pruebas se
ejecutan sin levantar el dashboard.

## Pruebas

```bash
pytest dashboard/tests -v
```

O dentro del contenedor, montando el código encima, que es como se verifican
sin instalar nada en la máquina:

```bash
docker run --rm -v "$PWD/dashboard:/app/dashboard:ro" -w /app dashboard-olist \
  sh -c "pip install -q --user pytest && python -m pytest dashboard/tests -q -p no:cacheprovider"
```

La imagen no lleva las pruebas: una imagen de ejecución no tiene por qué. Y
corre como usuario `panel`, no como root, así que `-p no:cacheprovider` evita
que pytest intente escribir su caché en `/app`.

67 pruebas, solo necesitan pandas y las fixtures. Los valores esperados están
calculados a mano en [`fixtures/README.md`](fixtures/README.md): ninguno lo
produce la función que se está probando.

Las evidencias de la verificación completa —versiones, comandos y resultados
reales, incluidos los que quedan pendientes— están en
[`docs/verification/T07.md`](../docs/verification/T07.md).

## Pendiente de acordar con el equipo

El contrato de datos ([#1](../../issues/1), T01) **ya está acordado y en
`main`**, y este bloque está alineado con él: los nombres de columna de
`config.py` son los suyos, se agrupa por la categoría original, el importe
distingue «No disponible» de cero, los retrasos aplican sus dos exclusiones y
los porcentajes redondean la mitad hacia arriba.

Quedan dos cosas provisionales, marcadas en el código:

| Qué | Quién lo cierra | Mientras tanto |
| :--- | :--- | :--- |
| Ruta de la salida y sitio de las pruebas | [#2](../../issues/2) T02 | `output/` y `dashboard/tests/` |
| Cómo se identifica una generación completa | [#6](../../issues/6) T06 | Tamaño y fecha de los CSV |

La segunda es la que más importa. Escribir tres archivos no es instantáneo: si
el dashboard lee mientras el ETL escribe, puede mezclar el `pedidos.csv` nuevo
con el `pagos.csv` anterior y mostrar cifras que no se corresponden, sin que
nada lo delate. T06 habla de un «manifiesto/puntero activado al final,
coordinada con T07/T08», pero el mecanismo todavía no está decidido.

`data_loader.leer_manifiesto()` supone, **como propuesta**, un JSON así:

```json
{
  "id_ejecucion": "20261202-1430",
  "fecha": "2026-12-02T14:30:00",
  "advertencias": {"pedidos_sin_fecha_entrega": 8}
}
```

De ahí saldrían tres cosas de la pantalla: la fecha de los datos en la
cabecera, los avisos de calidad, y la invalidación de la caché cuando el ETL
vuelve a publicar. Sin manifiesto, el apaño actual mira el tamaño y la fecha
de modificación de los tres archivos: sirve para desarrollar, pero no detecta
una generación a medio escribir.

Cuando se acuerde, se cambian `leer_manifiesto()` e `identidad_salida()`. El
resto del dashboard no se entera.

---

Autoría de este bloque: Carolay ([@carovasq](https://github.com/carovasq)),
con asistencia de Claude (Claude Code). Declararlo es lo que pide la issue
[#10](../../issues/10): atribuciones precisas, y asistencia de IA sin
atribuir comprensión no evaluada.
