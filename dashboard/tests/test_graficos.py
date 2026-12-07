"""Lo que los gráficos dibujan, no cómo se ven - issue #8.

`charts.py` no calcula: recibe lo que agregó `metrics.py` y devuelve figuras.
Aquí se comprueba lo único que puede fallar en ese paso y cambiar lo que
alguien entiende: que el top diez sean los diez primeros de la tabla completa,
y que las marcas de cobertura incompleta lleguen a la figura.

Si estas marcas no se dibujaran, el gráfico seguiría saliendo —con un importe
parcial presentado como si fuese completo—, que es la clase de error que una
revisión a ojo no detecta.
"""

from __future__ import annotations

import pandas as pd

import charts
import config
import metrics

PALETA = charts.paleta_de("claro")


def articulos_de(vendedores: dict) -> pd.DataFrame:
    """Una tabla de artículos con un vendedor y un precio por fila."""
    filas = [{"pedido": "O{}".format(numero), "articulo": 1,
              "producto": "PR{}".format(numero), "vendedor": vendedor,
              "categoria_original": "livros",
              "categoria_traducida": "books",
              "precio": precio, "flete": 1.0}
             for numero, (vendedor, precio) in enumerate(vendedores.items(),
                                                         start=1)]
    return pd.DataFrame(filas)


def test_el_top_diez_son_los_diez_primeros_de_la_tabla_completa():
    """Mismo criterio y mismo orden: el gráfico es un recorte, no otra cosa."""
    doce = {"S{:02d}".format(numero): float(100 - numero)
            for numero in range(1, 13)}
    ranking = metrics.importe_productos_por(articulos_de(doce), "vendedores")

    assert len(ranking) == 12
    figura = charts.grafico_top_importe(ranking, PALETA)

    # Plotly dibuja la primera fila abajo, así que la figura va al revés.
    dibujados = list(figura.data[0].y)[::-1]
    assert dibujados == list(ranking["etiqueta"].head(10))
    assert len(dibujados) == 10
    # Y los dos que se quedan fuera no están en la figura.
    assert "S11" not in dibujados and "S12" not in dibujados


def test_un_estado_con_cobertura_incompleta_se_dibuja_marcado():
    datos = pd.DataFrame({
        "estado_cliente": ["SP", "RJ"],
        "importe": [500.0, 300.0],
        "pedidos": [4, 2],
        "pedidos_con_pago": [3, 2],
        "parcial": [True, False],
    })

    figura = charts.grafico_pagos_estado(datos, PALETA)
    barra = figura.data[0]

    # La figura va al revés: el último dibujado es el primero de la tabla.
    nombres = list(barra.y)[::-1]
    patrones = list(barra.marker.pattern.shape)[::-1]
    notas = list(barra.customdata)[::-1]

    assert nombres[0].endswith(" *")            # SP, con cobertura incompleta
    assert not nombres[1].endswith(" *")        # RJ, completa
    assert patrones == ["/", ""]
    assert "cobertura incompleta" in notas[0]
    assert notas[1] == ""


def test_un_mes_a_medias_se_dibuja_con_el_punto_hueco():
    datos = pd.DataFrame({
        "mes": pd.to_datetime(["2018-07-01", "2018-08-01"]),
        "pedidos": [120, 40],
        "dias_cubiertos": [31, 12],
        "parcial": [False, True],
    })

    figura = charts.grafico_pedidos_mes(datos, PALETA)
    marcadores = list(figura.data[0].marker.color)

    assert marcadores[0] == PALETA["serie_1"]       # mes completo, relleno
    assert marcadores[1] == PALETA["superficie"]    # mes a medias, hueco
    assert "12 día(s)" in list(figura.data[0].customdata)[1]


def test_sin_datos_el_hueco_se_explica_en_vez_de_quedar_vacio():
    """Un gráfico vacío parece roto; un texto dice lo que pasa."""
    vacio = pd.DataFrame({"estado_cliente": [], "importe": [], "pedidos": [],
                          "pedidos_con_pago": [], "parcial": []})

    figura = charts.grafico_pagos_estado(vacio, PALETA)

    assert not figura.data
    assert "Sin datos" in figura.layout.annotations[0].text


def test_la_categoria_ausente_se_dibuja_con_su_etiqueta():
    """Lo que se agrupa es la categoría original; lo que se lee, la etiqueta."""
    articulos = pd.DataFrame({
        "pedido": ["O1", "O2"], "articulo": [1, 1],
        "producto": ["PR1", "PR2"], "vendedor": ["S1", "S2"],
        "categoria_original": ["livros", ""],
        "categoria_traducida": ["books", ""],
        "precio": [50.0, 30.0], "flete": [1.0, 1.0],
    })
    ranking = metrics.importe_productos_por(articulos, "categorias")

    figura = charts.grafico_top_importe(ranking, PALETA)
    dibujados = list(figura.data[0].y)

    assert config.ETIQUETA_SIN_CATEGORIA in dibujados
    assert "books" in dibujados
