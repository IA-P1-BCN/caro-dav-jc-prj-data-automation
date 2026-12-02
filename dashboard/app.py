"""Dashboard Olist - issues #7 y #8 (T07/T08).

Se ejecuta con:

    streamlit run dashboard/app.py

Lee los tres CSV que publica el ETL. Si no hay ninguna salida, usa las
fixtures de `dashboard/fixtures/` y lo dice en pantalla.

Los cálculos están en `metrics.py` y los gráficos en `charts.py`. Este archivo
solo coloca las cosas en la página.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

import charts
import config
import metrics
from data_loader import SalidaNoDisponible, cargar_salida
from tablas import directorio_datos, identidad_salida

st.set_page_config(page_title="Olist · pedidos entregados",
                   page_icon="📦", layout="wide")


# ---------------------------------------------------------------------------
# Utilidades de presentación
# ---------------------------------------------------------------------------

def modo_color() -> str:
    """Claro u oscuro, según el tema de Streamlit.

    El modo oscuro tiene sus propios tonos validados contra el fondo oscuro:
    no es el claro invertido.
    """
    try:
        tipo = st.context.theme.type  # Streamlit reciente
        if tipo:
            return "oscuro" if tipo == "dark" else "claro"
    except Exception:
        pass
    try:
        return "oscuro" if st.get_option("theme.base") == "dark" else "claro"
    except Exception:
        return "claro"


def formato_importe(valor) -> str:
    """1463.0 -> '1.463,00'.

    Separador de miles punto y decimales coma, como se escribe en España.

    Dos decimales siempre: el contrato dice que el dinero es «decimal exacto
    en BRL con dos decimales», y la cifra tiene que poder conciliarse con la
    de T01. El `,00` que chirriaba solo sale con las fixtures, porque son
    cifras redondas; con datos reales el importe trae centavos.
    """
    return ("{:,.2f}".format(valor)
            .replace(",", "\x00").replace(".", ",").replace("\x00", "."))


def formato_porcentaje(valor: float | None) -> str:
    """Sin denominador se muestra «Sin datos», que es el literal del contrato.

    Nunca 0 %: un 0 % afirma que se midió y salió cero.
    """
    if valor is None:
        return config.ETIQUETA_SIN_DATOS
    # `valor` llega ya como Decimal redondeado por `metrics.porcentaje`, con
    # la mitad hacia arriba. Aquí no se vuelve a redondear.
    return "{} %".format(valor).replace(".", ",")


def formato_entero(valor: int) -> str:
    return "{:,}".format(valor).replace(",", ".")


def formato_fecha_datos(texto: str | None) -> str:
    """Pasa la fecha de la salida a día/mes/año, como se escribe en España.

    Si el manifiesto trae un formato que no se sabe interpretar, se muestra
    tal cual en vez de inventarse una fecha.
    """
    if not texto:
        return "desconocida"
    marca = pd.to_datetime(texto, errors="coerce")
    if pd.isna(marca):
        return str(texto)
    return marca.strftime(config.FORMATO_FECHA_HORA_PY)


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------

carpeta, es_demo = directorio_datos()
identidad = identidad_salida(carpeta)

try:
    salida = cargar_salida(str(carpeta), identidad, es_demo)
except SalidaNoDisponible as error:
    st.title("Olist · pedidos entregados")
    st.error("**No hay datos que mostrar.**\n\n{}".format(error))
    st.info(
        "El dashboard no se conecta a MySQL: lee los CSV que publica el ETL.\n\n"
        "- Para ver la interfaz con datos de prueba, borra la variable "
        "`{}` y ejecuta de nuevo.\n"
        "- Para datos reales, ejecuta primero el ETL y apunta esa variable a "
        "su carpeta de salida.".format(config.VARIABLE_ENTORNO_DATOS)
    )
    st.stop()

paleta = charts.paleta_de(modo_color())


# ---------------------------------------------------------------------------
# Cabecera: alcance, unidades y frescura, antes de cualquier cifra
# ---------------------------------------------------------------------------

st.title("Olist · pedidos entregados")
st.caption(
    "Población: pedidos con estado **{poblacion}** · importes en **{moneda}**, "
    "reales brasileños · fecha de referencia: **fecha de compra** · "
    "datos generados: **{fecha}**"
    .format(poblacion=config.POBLACION, moneda=config.MONEDA,
            fecha=formato_fecha_datos(salida.fecha_datos))
)

if salida.es_demo:
    st.warning(
        "**Datos de demostración.** Son fixtures ficticias de "
        "`dashboard/fixtures/`, no Olist. Sirven para revisar la interfaz "
        "mientras el ETL no publica su primera salida.",
        icon="⚠️",
    )

if salida.advertencias:
    with st.expander("Advertencias de calidad de la salida ({})"
                     .format(len(salida.advertencias))):
        for nombre, cuantos in salida.advertencias.items():
            st.write("- `{}`: {}".format(nombre, cuantos))
        st.caption(
            "El dashboard avisa pero no corrige. Bloquear una salida "
            "inconsistente es tarea del ETL (issue #6)."
        )


# ---------------------------------------------------------------------------
# Los dos filtros
# ---------------------------------------------------------------------------

dia_min = salida.pedidos["fecha_compra"].min()
dia_max = salida.pedidos["fecha_compra"].max()

st.sidebar.header("Filtros")

if pd.isna(dia_min) or pd.isna(dia_max):
    st.sidebar.error("Ningún pedido tiene fecha de compra legible.")
    st.stop()

rango = st.sidebar.date_input(
    "Periodo de compra",
    value=(dia_min.date(), dia_max.date()),
    min_value=dia_min.date(), max_value=dia_max.date(),
    format=config.FORMATO_FECHA,
    help="Ambos extremos incluidos. Filtra por fecha de compra, no de entrega.",
)
# Mientras se elige la segunda fecha, date_input devuelve un solo valor.
if isinstance(rango, (tuple, list)):
    desde = rango[0]
    hasta = rango[1] if len(rango) > 1 else rango[0]
else:
    desde = hasta = rango

estados_posibles = sorted(salida.pedidos["estado_cliente"].dropna().unique())
estados = st.sidebar.multiselect(
    "Estado del cliente",
    options=estados_posibles, default=estados_posibles,
    format_func=config.nombre_estado,
    help="Estado de la persona que compra, no del vendedor. Son los estados "
         "de Brasil: el dato es el código de dos letras y el nombre se añade "
         "solo para leerlo.",
)

st.sidebar.divider()
st.sidebar.caption(
    "Generación leída:\n\n`{}`".format(salida.identidad or "ninguna"))
st.sidebar.caption("Carpeta: `{}`".format(Path(salida.directorio).as_posix()))


# ---------------------------------------------------------------------------
# Selección: se filtran los pedidos y se restringe el resto por ellos
# ---------------------------------------------------------------------------

pedidos_sel = metrics.filtrar_pedidos(salida.pedidos, desde, hasta, estados)
articulos_sel = metrics.restringir_por_pedidos(salida.articulos, pedidos_sel)
pagos_sel = metrics.restringir_por_pedidos(salida.pagos, pedidos_sel)

if pedidos_sel.empty:
    st.info(
        "Ningún pedido entra en la selección. Los indicadores que son "
        "porcentajes aparecen sin valor en vez de como 0 %.",
        icon="ℹ️",
    )


# ---------------------------------------------------------------------------
# Los cinco indicadores
# ---------------------------------------------------------------------------

pct_tardias, excluidas = metrics.pct_entregas_tardias(pedidos_sel)
importe = metrics.importe_pagos(pagos_sel)
con_pago, sin_pago = metrics.cobertura_de_pagos(pedidos_sel, pagos_sel)

# Tres situaciones distintas que un 0 confundiría, según el contrato.
if pedidos_sel.empty:
    texto_importe = config.ETIQUETA_SIN_DATOS
    ayuda_importe = "No hay pedidos en la selección."
elif importe is None:
    texto_importe = config.ETIQUETA_NO_DISPONIBLE
    ayuda_importe = (
        "Ninguno de los {} pedidos seleccionados tiene registro de pago, así "
        "que el importe no se conoce. No es cero."
        .format(formato_entero(len(pedidos_sel))))
else:
    texto_importe = formato_importe(importe)
    ayuda_importe = (
        "Suma de la tabla de pagos de los pedidos seleccionados, en reales "
        "brasileños. Son los registros disponibles, no la totalidad cobrada: "
        "no es beneficio, ni ingresos de Olist, ni facturación contable.")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Pedidos entregados",
          formato_entero(metrics.n_pedidos(pedidos_sel)),
          help="Pedidos distintos con estado {}.".format(config.POBLACION))
c2.metric("Personas compradoras",
          formato_entero(metrics.n_personas(pedidos_sel)),
          help="Personas distintas por customer_unique_id, no por pedido.")
c3.metric("Repiten compra",
          formato_porcentaje(metrics.pct_repiten(pedidos_sel)),
          help="Personas con dos o más pedidos dentro de la selección. "
               "No cuenta su historial completo.")
c4.metric("{} ({})".format(config.ETIQUETA_IMPORTE, config.MONEDA),
          # Con los dos decimales del contrato, para que la cifra concilie
          # con la de T01 sin abrir el globo de ayuda.
          texto_importe, help=ayuda_importe)
c5.metric("Entregas tardías",
          formato_porcentaje(pct_tardias),
          help="Pedidos entregados después del día estimado. Se comparan "
               "días naturales: entregar el día estimado no es retraso.")

if not pedidos_sel.empty:
    # El contrato pide la cobertura a la vista, no solo cuando falta algo:
    # un importe sin cobertura se lee como la totalidad cobrada.
    partes = ["importe sobre **{}** de **{}** pedidos con registro de pago"
              .format(formato_entero(con_pago),
                      formato_entero(len(pedidos_sel)))]
    if excluidas:
        partes.append("**{}** fuera del cálculo de retraso por fechas "
                      "ausentes o incoherentes"
                      .format(formato_entero(excluidas)))
    st.caption("ⓘ Cobertura: " + " · ".join(partes) + ".")

st.divider()


# ---------------------------------------------------------------------------
# Los cuatro gráficos
# ---------------------------------------------------------------------------

izquierda, derecha = st.columns(2)

with izquierda:
    st.subheader("Clientes")
    st.caption("Personas con una sola compra frente a las que repiten")
    st.plotly_chart(
        charts.grafico_clientes(
            metrics.clientes_una_vs_repetidores(pedidos_sel), paleta),
        use_container_width=True, key="g_clientes")

with derecha:
    st.subheader("Geografía")
    st.caption("Importe registrado en pagos por estado del cliente, en {}"
               .format(config.MONEDA))
    st.plotly_chart(
        charts.grafico_pagos_estado(
            metrics.pagos_por_estado(pedidos_sel, pagos_sel), paleta),
        use_container_width=True, key="g_geografia")

izquierda, derecha = st.columns(2)

with izquierda:
    st.subheader("Tiempo")
    st.caption("Pedidos por mes de compra. Los meses sin pedidos aparecen "
               "como cero, no se omiten")
    st.plotly_chart(
        charts.grafico_pedidos_mes(metrics.pedidos_por_mes(pedidos_sel),
                                   paleta),
        use_container_width=True, key="g_tiempo")

with derecha:
    st.subheader("Vendedores y categorías")
    dimension = st.radio(
        "Clasificar por", options=["vendedores", "categorias"],
        format_func=lambda v: "Vendedores" if v == "vendedores"
        else "Categorías",
        horizontal=True, label_visibility="collapsed", key="dimension",
    )
    st.caption("Importe de **productos** ({}), sin flete y sin el importe "
               "pagado. Solo los diez primeros: no es el total del "
               "marketplace. La tabla completa está debajo"
               .format(config.MONEDA))
    ranking = metrics.importe_productos_por(articulos_sel, dimension)
    st.plotly_chart(
        charts.grafico_top_importe(ranking, paleta),
        use_container_width=True, key="g_ranking")


# ---------------------------------------------------------------------------
# Tabla completa
# ---------------------------------------------------------------------------

with st.expander("Tabla completa · {} fila(s)".format(len(ranking))):
    if ranking.empty:
        st.write("Sin datos en la selección.")
    else:
        columna_importe = "Importe de productos ({})".format(config.MONEDA)
        if dimension == "vendedores":
            tabla = (ranking[["etiqueta", "importe"]]
                     .rename(columns={"etiqueta": "Vendedor",
                                      "importe": columna_importe}))
        else:
            # Las dos columnas: la etiqueta es lo que se lee, y la categoría
            # original es la clave por la que se agrupó. Mostrar solo la
            # etiqueta haría imposible conciliar con el origen.
            tabla = (ranking[["etiqueta", "grupo", "importe"]]
                     .rename(columns={"etiqueta": "Categoría",
                                      "grupo": "Categoría original",
                                      "importe": columna_importe}))
        st.dataframe(tabla, use_container_width=True, hide_index=True)
        st.download_button(
            "Descargar en CSV",
            data=tabla.to_csv(index=False).encode("utf-8"),
            file_name="ranking_{}.csv".format(dimension),
            mime="text/csv",
        )

st.divider()
st.caption(
    "Datos: Brazilian E-Commerce Public Dataset by Olist, licencia "
    "CC BY-NC-SA 4.0 (uso no comercial, con atribución a Olist)."
)
