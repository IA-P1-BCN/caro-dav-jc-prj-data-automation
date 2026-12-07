"""Los cuatro gráficos - issues #7 y #8 (T07/T08).

Reciben los DataFrames que ya agregó `metrics.py` y devuelven figuras de
Plotly. Aquí no se calcula nada: si un número está mal, está mal en
`metrics.py`, no en este archivo.

Los cuatro cubren a propósito los cuatro ejes que pide el enunciado:

  1. clientes      - una compra frente a repetidoras
  2. geografía     - importe de pagos por estado del cliente
  3. tiempo        - pedidos por mes de compra
  4. vendedores    - importe de productos, con selector vendedores/categorías

Sobre la paleta: los dos colores de serie están validados para visión normal
y para las tres formas de daltonismo, en modo claro y oscuro (separación CVD
ΔE 26,6 y 27,5; el mínimo exigido es 8). El naranja en modo claro queda por
debajo de 3:1 de contraste contra el blanco, así que ese gráfico lleva las
cifras escritas encima: la identidad nunca depende solo del color.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

import config
from metrics import porcentaje

TIPOGRAFIA = ('"Source Sans 3", "Source Sans Pro", -apple-system, '
              '"Segoe UI", Roboto, sans-serif')

# Plotly escribe los meses en inglés y no hay forma fiable de cambiarle el
# idioma desde Streamlit, así que las etiquetas se construyen aquí.
MESES_ES = ("ene", "feb", "mar", "abr", "may", "jun",
            "jul", "ago", "sep", "oct", "nov", "dic")


def _etiqueta_mes(marca) -> str:
    return "{}<br>{}".format(MESES_ES[marca.month - 1], marca.year)


def _texto_porcentaje(valor) -> str:
    """Dos decimales y coma, igual que en los indicadores de arriba."""
    return "{} %".format(valor).replace(".", ",")

PALETAS = {
    "claro": {
        "superficie": "#ffffff",
        "tinta": "#191919",
        "tinta_suave": "#666666",
        "rejilla": "#e7e7e7",
        "eje": "#c2c2c2",
        "serie_1": "#257de0",
        "serie_2": "#f47230",
    },
    "oscuro": {
        "superficie": "#191919",
        "tinta": "#efefef",
        "tinta_suave": "#9c9c9c",
        "rejilla": "#303030",
        "eje": "#474747",
        "serie_1": "#338ced",
        "serie_2": "#e76624",
    },
}


def paleta_de(modo: str) -> dict:
    return PALETAS.get(modo, PALETAS["claro"])


# ---------------------------------------------------------------------------
# Andamiaje común
# ---------------------------------------------------------------------------

def _figura_base(paleta: dict, altura: int) -> go.Figure:
    figura = go.Figure()
    figura.update_layout(
        height=altura,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor=paleta["superficie"],
        plot_bgcolor=paleta["superficie"],
        font=dict(family=TIPOGRAFIA, size=13, color=paleta["tinta"]),
        hoverlabel=dict(font_family=TIPOGRAFIA, font_size=13),
        showlegend=False,
        bargap=0.4,
    )
    figura.update_xaxes(
        showgrid=False, zeroline=False,
        linecolor=paleta["eje"], tickcolor=paleta["eje"],
        tickfont=dict(color=paleta["tinta_suave"]),
    )
    figura.update_yaxes(
        gridcolor=paleta["rejilla"], griddash="solid", gridwidth=1,
        zeroline=False, showline=False, ticks="",
        tickfont=dict(color=paleta["tinta_suave"]),
    )
    return figura


def _sin_datos(paleta: dict, altura: int,
               mensaje: str = "Sin datos en la selección") -> go.Figure:
    """Un hueco honesto. Mejor que un gráfico vacío que parece roto."""
    figura = _figura_base(paleta, altura)
    figura.update_xaxes(visible=False)
    figura.update_yaxes(visible=False, showgrid=False)
    figura.add_annotation(
        text=mensaje, showarrow=False,
        xref="paper", yref="paper", x=0.5, y=0.5,
        font=dict(color=paleta["tinta_suave"], size=14),
    )
    return figura


def _barras_rankeadas(datos: pd.DataFrame, columna_nombre: str,
                      columna_valor: str, paleta: dict, altura: int,
                      formato_etiqueta, sufijo_hover: str,
                      formato_nombre=None, parciales=None,
                      nota_parcial: str = "") -> go.Figure:
    """Barras horizontales, un solo tono, mayor arriba.

    Un solo tono porque el color aquí no identifica nada: la magnitud ya la
    da la longitud y el nombre está en el eje. Pintar cada barra de un color
    distinto haría que el color siguiera al puesto en la clasificación, y el
    puesto cambia al mover un filtro.

    `parciales` marca las barras cuyo importe no cubre todos sus pedidos. Se
    dibujan rayadas y con un asterisco en el nombre: rayado solo no bastaría
    para quien no distinga la textura a ese tamaño.
    """
    if datos.empty:
        return _sin_datos(paleta, altura)

    # Plotly dibuja la primera fila abajo: se invierte para que la mayor
    # quede arriba.
    datos = datos.iloc[::-1]
    etiquetas = [formato_etiqueta(valor) for valor in datos[columna_valor]]

    # El nombre del eje puede escribirse de otra forma que el dato: los
    # estados se guardan como "SP" y se leen mejor como "São Paulo".
    nombres = datos[columna_nombre].astype(str)
    if formato_nombre is not None:
        nombres = nombres.map(formato_nombre)

    marcas = ([bool(valor) for valor in datos[parciales]]
              if parciales is not None and parciales in datos else
              [False] * len(datos))
    nombres = [nombre + " *" if marca else nombre
               for nombre, marca in zip(nombres, marcas)]
    notas = [("<br>" + nota_parcial) if marca else "" for marca in marcas]

    figura = _figura_base(paleta, altura)
    figura.add_trace(go.Bar(
        x=datos[columna_valor], y=nombres,
        orientation="h",
        marker=dict(color=paleta["serie_1"], cornerradius=4,
                    pattern=dict(
                        shape=["/" if marca else "" for marca in marcas],
                        fgcolor=paleta["superficie"], size=5, solidity=0.25)),
        width=0.62,
        text=etiquetas, textposition="outside",
        textfont=dict(color=paleta["tinta_suave"], size=12),
        cliponaxis=False,
        customdata=notas,
        hovertemplate="%{y}<br>%{text}" + sufijo_hover
                      + "%{customdata}<extra></extra>",
    ))
    figura.update_xaxes(visible=False)
    figura.update_yaxes(showgrid=False, tickfont=dict(color=paleta["tinta"]))
    # Aire a la derecha para que la etiqueta exterior no se corte.
    figura.update_xaxes(range=[0, float(datos[columna_valor].max()) * 1.18])
    return figura


# ---------------------------------------------------------------------------
# 1. Clientes: una compra frente a repetidoras
# ---------------------------------------------------------------------------

def grafico_clientes(datos: pd.DataFrame, paleta: dict,
                     altura: int = 300) -> go.Figure:
    """Una barra segmentada: un todo repartido en dos partes.

    No es un gráfico de tarta a propósito. Dos porciones en un círculo se
    comparan peor que dos bloques apilados, y con dos categorías la tarta no
    aporta nada que no diga el porcentaje escrito.
    """
    if datos.empty or datos["personas"].sum() == 0:
        return _sin_datos(paleta, altura)

    total = int(datos["personas"].sum())
    colores = {config.GRUPO_UNA_COMPRA: paleta["serie_1"],
               config.GRUPO_REPITEN: paleta["serie_2"]}

    figura = _figura_base(paleta, altura)
    for _, fila in datos.iterrows():
        personas = int(fila["personas"])
        # El mismo cálculo exacto que los indicadores, para que la cifra de
        # la barra no pueda discrepar de la de arriba.
        cuota = porcentaje(personas, total)
        figura.add_trace(go.Bar(
            x=["Personas"], y=[personas],
            name=str(fila["grupo"]),
            marker=dict(color=colores.get(str(fila["grupo"]),
                                          paleta["serie_1"]),
                        cornerradius=4,
                        line=dict(color=paleta["superficie"], width=2)),
            width=0.26,
            # La cifra escrita encima es lo que hace que el gráfico no
            # dependa del color para leerse.
            text=[_texto_porcentaje(cuota) if cuota >= 8 else ""],
            textposition="inside", insidetextanchor="middle",
            textfont=dict(color="#ffffff", size=13),
            hovertemplate=("{}<br>%{{y:,}} personas<br>{}"
                           "<extra></extra>").format(
                               fila["grupo"], _texto_porcentaje(cuota)),
        ))

    figura.update_layout(
        barmode="stack",
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.0,
                    xanchor="left", x=0,
                    font=dict(color=paleta["tinta_suave"], size=12)),
    )
    figura.update_xaxes(visible=False)
    figura.update_yaxes(title=None, rangemode="tozero")
    return figura


# ---------------------------------------------------------------------------
# 2. Geografía: importe de pagos por estado del cliente
# ---------------------------------------------------------------------------

def grafico_pagos_estado(datos: pd.DataFrame, paleta: dict,
                         altura: int = 300) -> go.Figure:
    """Importe por estado del cliente, con la cobertura incompleta señalada.

    Un estado marcado con `*` tiene pedidos sin registro de pago: su barra es
    la suma de lo que se conoce, no todo lo que se pagó allí.
    """
    return _barras_rankeadas(
        datos, "estado_cliente", "importe", paleta, altura,
        formato_etiqueta=lambda v: "{:,.0f}".format(v).replace(",", "."),
        sufijo_hover=" BRL en pagos",
        formato_nombre=config.nombre_estado_corto,
        parciales="parcial",
        nota_parcial="cobertura incompleta: hay pedidos sin registro de pago",
    )


# ---------------------------------------------------------------------------
# 3. Tiempo: pedidos por mes de compra
# ---------------------------------------------------------------------------

def grafico_pedidos_mes(datos: pd.DataFrame, paleta: dict,
                        altura: int = 300) -> go.Figure:
    """Pedidos por mes, con los meses a medias marcados.

    Un mes parcial se dibuja con el punto hueco. Importa: el último mes de la
    salida de Olist está cortado, y su bajada parece una caída de ventas
    cuando lo único que pasa es que faltan días. El globo de datos dice
    cuántos días se cuentan.
    """
    if datos.empty:
        return _sin_datos(paleta, altura)

    parciales = ([bool(valor) for valor in datos["parcial"]]
                 if "parcial" in datos else [False] * len(datos))
    cubiertos = (list(datos["dias_cubiertos"]) if "dias_cubiertos" in datos
                 else [None] * len(datos))
    # El punto hueco es el mes a medias: relleno del fondo y borde de color.
    relleno = [paleta["superficie"] if parcial else paleta["serie_1"]
               for parcial in parciales]
    notas = [("<br>mes incompleto: {} día(s) en la selección".format(dias)
              if parcial else "")
             for parcial, dias in zip(parciales, cubiertos)]

    figura = _figura_base(paleta, altura)
    figura.add_trace(go.Scatter(
        x=datos["mes"], y=datos["pedidos"],
        mode="lines+markers",
        line=dict(color=paleta["serie_1"], width=2, shape="linear"),
        marker=dict(color=relleno, size=8,
                    line=dict(color=paleta["serie_1"], width=2)),
        customdata=notas,
        hovertemplate="%{x|%b %Y}<br>%{y:,} pedidos%{customdata}"
                      "<extra></extra>",
    ))
    # Una etiqueta cada varios meses, para que no se solapen: con dos años
    # de datos salen veinticinco y no caben todas.
    paso = max(1, -(-len(datos) // 8))
    posiciones = datos["mes"].iloc[::paso]

    figura.update_layout(hovermode="x unified")
    figura.update_xaxes(
        showgrid=False,
        tickmode="array",
        tickvals=posiciones,
        ticktext=[_etiqueta_mes(marca) for marca in posiciones],
        # En el globo de datos, mes/año en cifras: no depende del idioma.
        hoverformat="%m/%Y",
    )
    figura.update_yaxes(rangemode="tozero", title=None)
    return figura


# ---------------------------------------------------------------------------
# 4. Vendedores / categorías: importe de productos
# ---------------------------------------------------------------------------

def grafico_top_importe(datos: pd.DataFrame, paleta: dict,
                        altura: int = 300) -> go.Figure:
    """Los diez primeros por importe de productos. La tabla completa va aparte.

    Se dibuja la columna `etiqueta`, que ya trae la traducción cuando existe
    y el portugués cuando no. La agrupación la hizo `metrics` por la
    categoría original, que no es lo mismo.
    """
    if datos.empty:
        return _sin_datos(paleta, altura)

    return _barras_rankeadas(
        datos.head(10), "etiqueta", "importe", paleta, altura,
        formato_etiqueta=lambda v: "{:,.0f}".format(v).replace(",", "."),
        sufijo_hover=" BRL en productos",
    )
