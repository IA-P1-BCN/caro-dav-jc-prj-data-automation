"""Dashboard Olist - issues #7 y #8 (T07/T08).

Se ejecuta con:

    streamlit run dashboard/app.py

Lee la generación de CSV que el ETL (issue #6) tenga activada en
`output/actual.json`. Si todavía no hay ninguna, usa las fixtures de
`dashboard/fixtures/` y lo dice en pantalla.

Los cálculos están en `metrics.py`, los gráficos en `charts.py` y la lectura
de la generación en `tablas.py`. Este archivo solo coloca las cosas en la
página.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

import charts
import config
import metrics
import tablas
from data_loader import SalidaNoDisponible, cargar_salida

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
    if marca.tzinfo is not None:
        # T06 escribe la fecha en UTC (`datetime.now(timezone.utc)`). Decirlo
        # importa: con una publicación de madrugada, la hora local de quien
        # mira puede caer en otro día, y la frescura del dato se lee mal.
        return "{} UTC".format(marca.tz_convert("UTC")
                               .strftime(config.FORMATO_FECHA_HORA_PY))
    # Sin zona: no viene del manifiesto, sino de la fecha del archivo, que es
    # hora local de la máquina. No se etiqueta como UTC lo que no lo es.
    return marca.strftime(config.FORMATO_FECHA_HORA_PY)


def _texto_llano(valor) -> str:
    """Un valor del manifiesto en una línea legible.

    T06 guarda la instantánea del origen como varios campos (protocolo,
    versión de MySQL, motor). Se escriben uno tras otro en vez de volcar el
    diccionario tal cual, que se lee peor y no añade nada.
    """
    if isinstance(valor, dict):
        return " · ".join("{}: {}".format(clave, dato)
                          for clave, dato in sorted(valor.items()))
    return str(valor)


def nombre_generacion(identidad: str | None) -> str:
    """El identificador de la generación, sacado de la identidad de la carga.

    La identidad es lo que distingue una generación de otra para la caché:
    `generacion:<id>` cuando viene del ETL, y `demo:` o `sueltos:` con un
    hash cuando no. Solo la primera tiene nombre que enseñar.
    """
    identidad = identidad or ""
    return identidad.split(":", 1)[1] \
        if identidad.startswith("generacion:") else ""


def trazabilidad(manifiesto: dict) -> list[tuple[str, str]]:
    """Lo que identifica esta generación, en pares etiqueta/valor.

    El contrato pide poder identificar «versión de contrato, código, hashes de
    datos, ejecución, recuentos y advertencias sin secretos». Son los campos
    del manifiesto de T06, sin inventar ninguno: si uno falta, no se muestra.
    """
    contrato = manifiesto.get("contrato") or {}
    codigo = manifiesto.get("codigo") or {}
    origen = manifiesto.get("origen") or {}
    filas = {nombre: datos.get("filas")
             for nombre, datos in (manifiesto.get("archivos") or {}).items()
             if isinstance(datos, dict)}
    hashes = {nombre: str(datos.get("sha256"))[:12]
              for nombre, datos in (manifiesto.get("archivos") or {}).items()
              if isinstance(datos, dict)}

    pares = [("Ejecución", "`{}`".format(manifiesto.get("id_ejecucion", "?"))),
             ("Publicada", formato_fecha_datos(manifiesto.get("fecha")))]
    if contrato:
        pares.append(("Contrato de datos (T01)", "versión {} · `{}…`".format(
            contrato.get("version", "?"), str(contrato.get("sha256"))[:12])))
    if codigo:
        # La revisión puede faltar legítimamente: el ETL en un contenedor sin
        # `.git` publica `revision: null` y sí deja los hashes de su código.
        # Antes desaparecía toda la fila, y con ella la única pista de qué
        # código generó los datos.
        revision = codigo.get("revision")
        detalle = ["`{}…`".format(str(revision)[:12]) if revision
                   else "sin revisión de Git en esa ejecución"]
        cambios = codigo.get("cambios_locales")
        if cambios:
            detalle.append("con cambios locales sin publicar")
        elif cambios is None:
            detalle.append("cambios locales desconocidos")
        archivos = codigo.get("archivos_sha256")
        if isinstance(archivos, dict) and archivos:
            detalle.append("{} archivo(s) con hash".format(len(archivos)))
        pares.append(("Código del ETL", " · ".join(detalle)))
    if filas:
        pares.append(("Filas por archivo", " · ".join(
            "{}: {}".format(nombre, formato_entero(cuantas))
            for nombre, cuantas in sorted(filas.items())
            if isinstance(cuantas, int))))
    if hashes:
        pares.append(("Hashes de los datos", " · ".join(
            "{}: `{}…`".format(nombre, resumen)
            for nombre, resumen in sorted(hashes.items()))))
    if origen.get("tipo"):
        pares.append(("Origen de los datos", "`{}`".format(origen["tipo"])))
    if origen.get("recuentos"):
        pares.append(("Recuentos del origen", " · ".join(
            "{}: {}".format(nombre, formato_entero(cuantos))
            for nombre, cuantos in sorted(origen["recuentos"].items())
            if isinstance(cuantos, int))))
    if origen.get("snapshot"):
        pares.append(("Lectura del origen", _texto_llano(origen["snapshot"])))
    if origen.get("referencias_rotas") is not None:
        pares.append(("Referencias rotas en el origen",
                      formato_entero(int(origen["referencias_rotas"]))))
    return pares


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------

RECUERDO = "ultima_generacion_valida"
# La generación que esta sesión fijó al empezar. Streamlit vuelve a ejecutar
# la página entera en cada cambio de filtro, así que sin esto una publicación
# nueva del ETL cambiaría los datos a mitad de una consulta: se movería una
# fecha y cambiarían además las cifras de base, sin que nadie lo pidiera.
FIJADA = "generacion_fijada"


def cargar_con_respaldo():
    """Lee la generación de esta sesión; si no se puede, conserva la anterior.

    Devuelve `(salida, aviso, problema)`. El `aviso` es lo que hay que decir
    sobre este origen: vacío con una generación publicada, y un texto cuando
    son CSV sueltos o datos de demostración. `problema` es el error de la
    generación nueva cuando se está mostrando la anterior, y `None` cuando lo
    que se ve es la activa.

    Lo pide el acuerdo con T06: «Puede conservar una generación anterior ya
    cargada y válida, identificándola como anterior». Vaciar la pantalla
    porque una publicación nueva salió mal sería peor que seguir mostrando
    cifras ciertas, mientras se diga de cuándo son.
    """
    fijada = st.session_state.get(FIJADA)
    try:
        origen = tablas.seleccionar_origen(fijada=fijada)
        salida = cargar_salida(str(origen.directorio), origen.identidad,
                               origen.modo)
    except SalidaNoDisponible as error:
        # La generación que esta sesión tenía fijada ya no sirve: puede que el
        # ETL la haya retirado, o que sus archivos ya no cuadren con el
        # manifiesto. Se suelta la fijación y se prueba con la activa antes de
        # dar por perdida la pantalla.
        if fijada:
            st.session_state.pop(FIJADA, None)
            try:
                return cargar_con_respaldo()
            except SalidaNoDisponible:
                pass
        recordada = st.session_state.get(RECUERDO)
        if recordada:
            try:
                return cargar_salida(*recordada), "", error, ""
            except SalidaNoDisponible:
                pass          # la anterior tampoco se puede leer ya
        raise
    if origen.es_publicada:
        # Solo se recuerda y se fija una generación publicada. Lo señaló jcxk
        # al revisar T08: recordando también las fixtures, una generación que
        # fallara después volvía a ellas con el cartel de «generación
        # anterior» y sin el aviso de datos ficticios.
        st.session_state[FIJADA] = origen.generacion
        st.session_state[RECUERDO] = (str(origen.directorio),
                                      origen.identidad, origen.modo)
    return salida, origen.aviso, None, origen.nueva_disponible


try:
    salida, aviso, problema, nueva_generacion = cargar_con_respaldo()
except SalidaNoDisponible as error:
    st.title("Olist · pedidos entregados")
    st.error("**No hay datos que mostrar.**\n\n{}".format(error))
    st.info(
        "El dashboard no se conecta a MySQL: lee la generación de CSV que "
        "publica el ETL (issue #6).\n\n"
        "- Para datos reales, ejecuta el ETL y comprueba que dejó "
        "`{selector}` en su carpeta de publicación.\n"
        "- Para ver la interfaz con datos de prueba, borra la variable "
        "`{variable}` y ejecuta de nuevo.".format(
            selector=config.ARCHIVO_SELECTOR,
            variable=config.VARIABLE_ENTORNO_DATOS)
    )
    st.stop()

paleta = charts.paleta_de(modo_color())


# ---------------------------------------------------------------------------
# Cabecera: alcance, unidades y frescura, antes de cualquier cifra
# ---------------------------------------------------------------------------

generacion = nombre_generacion(salida.identidad)

st.title("Olist · pedidos entregados")
st.caption(
    "Población: pedidos con estado **{poblacion}** · importes en **{moneda}**, "
    "reales brasileños · fecha de referencia: **fecha de compra** · "
    "datos generados: **{fecha}**{generacion}"
    .format(poblacion=config.POBLACION, moneda=config.MONEDA,
            fecha=formato_fecha_datos(salida.fecha_datos),
            generacion=(" · generación: **{}**".format(generacion)
                        if generacion else ""))
)

if problema is not None:
    # El acuerdo con T06: una generación nueva que falla no borra la anterior,
    # pero hay que decir que lo que se ve no es la activa.
    st.warning(
        "**Se está mostrando una generación anterior.** La que el ETL tiene "
        "activada ahora no se puede usar:\n\n{}\n\nLas cifras de debajo son "
        "las de la generación `{}`, del {}.".format(
            problema, generacion or "anterior",
            formato_fecha_datos(salida.fecha_datos)),
        icon="⚠️",
    )

if aviso:
    # Lo escribe `tablas.seleccionar_origen`, que es donde se sabe por qué se
    # está leyendo esta carpeta y no otra.
    st.warning(aviso, icon="⚠️")

if nueva_generacion:
    # No se cambia de generación por nuestra cuenta: las cifras de la pantalla
    # dejarían de ser las que se estaban mirando. Se dice y se ofrece.
    st.info(
        "**El ETL ha activado otra generación:** `{nueva}`. Esta sesión sigue "
        "con `{actual}` para que las cifras no cambien a mitad de una "
        "consulta. La nueva no se ha leído todavía, así que de momento no se "
        "sabe si se puede usar.".format(nueva=nueva_generacion,
                                        actual=generacion or "la anterior"),
        icon="ℹ️",
    )
    if st.button("Pasar a la generación `{}`".format(nueva_generacion)):
        st.session_state.pop(FIJADA, None)
        st.rerun()

if salida.advertencias:
    with st.expander("Advertencias de calidad de la salida ({})"
                     .format(len(salida.advertencias))):
        for nombre, cuantos in sorted(salida.advertencias.items()):
            st.write("- {}: **{}**".format(
                config.ETIQUETAS_ADVERTENCIAS.get(nombre, "`" + nombre + "`"),
                formato_entero(cuantos) if isinstance(cuantos, int)
                else cuantos))
        st.caption(
            "El dashboard avisa pero no corrige. Bloquear una salida "
            "inconsistente es tarea del ETL (issue #6). Ninguna de estas "
            "advertencias descarta pedidos, artículos ni pagos válidos."
        )

if salida.manifiesto:
    with st.expander("Trazabilidad de la generación"):
        for etiqueta, valor in trazabilidad(salida.manifiesto):
            st.write("- {}: {}".format(etiqueta, valor))
        st.caption(
            "Sale del manifiesto que escribe el ETL al publicar. El "
            "dashboard comprueba los hashes antes de calcular, y compara sus "
            "sumas con los importes que el ETL concilió contra MySQL: si no "
            "cuadraran, no mostraría cifras."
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
if salida.es_publicada:
    st.sidebar.caption(
        "Esta generación queda fijada mientras dure la sesión, para que "
        "mover un filtro no cambie además los datos de base. Si el ETL activa "
        "otra, se avisa arriba con un botón para pasar a ella."
    )


# ---------------------------------------------------------------------------
# Selección: se filtran los pedidos y se restringe el resto por ellos
# ---------------------------------------------------------------------------

try:
    pedidos_sel = metrics.filtrar_pedidos(salida.pedidos, desde, hasta, estados)
except metrics.PeriodoInvalido as error:
    # El contrato: «Inicio posterior a fin SHALL mostrar error comprensible,
    # sin ejecutar un cálculo ambiguo».
    st.error("**El periodo no es válido.**\n\n{}".format(error))
    st.stop()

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
    por_estado = metrics.pagos_por_estado(pedidos_sel, pagos_sel)
    st.caption(
        "Importe registrado en pagos por estado del cliente, en {}.".format(
            config.MONEDA)
        + (" Un estado marcado con `*` tiene pedidos sin registro de pago: su "
           "barra es lo que se conoce, no todo lo que se pagó allí."
           if not por_estado.empty and por_estado["parcial"].any() else ""))
    st.plotly_chart(
        charts.grafico_pagos_estado(por_estado, paleta),
        use_container_width=True, key="g_geografia")
    sin_importe = metrics.estados_sin_importe(pedidos_sel, pagos_sel)
    if sin_importe:
        # Una barra a cero afirmaría que no se pagó nada. No se sabe.
        st.caption(
            "ⓘ Sin ningún registro de pago, así que su importe es "
            "«{}» y no aparece en el gráfico: {}."
            .format(config.ETIQUETA_NO_DISPONIBLE,
                    ", ".join(config.nombre_estado(codigo)
                              for codigo in sin_importe)))

izquierda, derecha = st.columns(2)

with izquierda:
    st.subheader("Tiempo")
    por_mes = metrics.pedidos_por_mes(pedidos_sel, desde, hasta,
                                      dia_min, dia_max)
    parciales = por_mes["parcial"].sum() if not por_mes.empty else 0
    st.caption(
        "Pedidos por mes de compra. Los meses sin pedidos aparecen como cero, "
        "no se omiten." + (
            " El punto hueco marca {}: la selección o los propios datos no "
            "cubren el mes entero, así que su bajada no es una caída de "
            "pedidos.".format(
                "**1** mes a medias" if parciales == 1
                else "**{}** meses a medias".format(
                    formato_entero(int(parciales))))
            if parciales else ""))
    st.plotly_chart(
        charts.grafico_pedidos_mes(por_mes, paleta),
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
        # El importe se escribe con dos decimales, en la pantalla y en el CSV.
        # Lo senalo jcxk al revisar T08: la suma era exacta, pero se mostraba
        # el float tal cual, y un 150.0 donde el contrato pide 150.00 es un
        # importe mal escrito. Se guarda como texto para que el CSV
        # descargado lleve la misma cifra que se ve.
        descarga = tabla.copy()
        descarga[columna_importe] = [
            "{:.2f}".format(valor) for valor in descarga[columna_importe]]
        st.dataframe(descarga, use_container_width=True, hide_index=True)
        st.download_button(
            "Descargar en CSV",
            data=descarga.to_csv(index=False).encode("utf-8"),
            file_name="ranking_{}.csv".format(dimension),
            mime="text/csv",
        )

st.divider()
st.caption(
    "Datos: Brazilian E-Commerce Public Dataset by Olist, licencia "
    "CC BY-NC-SA 4.0 (uso no comercial, con atribución a Olist)."
)
