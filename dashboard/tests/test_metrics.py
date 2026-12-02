"""Pruebas de los indicadores y los filtros - issues #7 y #8 (T07/T08).

Los valores esperados están calculados a mano a partir de las fixtures y
escritos en `dashboard/fixtures/README.md`. No los produce ninguna de las
funciones que se prueban aquí: si un test usa la función que evalúa para
obtener el resultado esperado, no prueba nada.

Solo hacen falta pandas y las fixtures. Nada de Streamlit ni de MySQL.
"""

from __future__ import annotations

import datetime as dt
import pathlib
import tempfile
from decimal import Decimal

import pandas as pd

import config
import metrics
import tablas


def cargar() -> dict:
    """Las tres tablas ficticias, con los nombres internos del contrato."""
    return tablas.leer_todas(config.DIRECTORIO_FIXTURES)


def seleccionar(desde=None, hasta=None, estados=None) -> tuple:
    """Aplica los filtros igual que la interfaz: primero pedidos, luego el resto."""
    tres = cargar()
    pedidos = metrics.filtrar_pedidos(tres["pedidos"], desde, hasta, estados)
    articulos = metrics.restringir_por_pedidos(tres["articulos"], pedidos)
    pagos = metrics.restringir_por_pedidos(tres["pagos"], pedidos)
    return pedidos, articulos, pagos


# ---------------------------------------------------------------------------
# Selección completa
# ---------------------------------------------------------------------------

def test_lectura_trae_las_filas_y_tipos_esperados():
    tres = cargar()
    assert len(tres["pedidos"]) == 10
    assert len(tres["articulos"]) == 11
    assert len(tres["pagos"]) == 11
    assert pd.api.types.is_datetime64_any_dtype(tres["pedidos"]["fecha_compra"])


def test_claves_del_contrato_son_unicas():
    tres = cargar()
    for clave, columnas in config.CLAVES.items():
        assert not tres[clave].duplicated(subset=columnas).any(), clave


# ---------------------------------------------------------------------------
# Columnas obligatorias del contrato y sus advertencias
# ---------------------------------------------------------------------------

def test_la_poblacion_de_las_fixtures_es_delivered():
    tres = cargar()
    assert set(tres["pedidos"]["estado_pedido"]) == {config.POBLACION}


def test_un_pedido_fuera_de_la_poblacion_bloquea():
    """El indicador se llama «Pedidos entregados».

    Con nueve entregados y uno enviado, contarlos todos daría «10 pedidos
    entregados»: la etiqueta sería falsa. Lo señaló David al revisar, y el
    contrato dice que las tres salidas contienen exclusivamente `delivered`.
    """
    tres = cargar()
    tres["pedidos"].loc[0, "estado_pedido"] = "shipped"

    assert tablas.revisar_salida(tres) == (
        {"pedidos_fuera_de_delivered": 1}, {})


def test_se_avisa_de_las_cuotas_cero():
    """El contrato: «payment_installments … cero se advierte»."""
    tres = cargar()
    tres["pagos"].loc[0, "cuotas"] = 0
    assert tablas.revisar_salida(tres) == ({}, {"pagos_con_cuotas_cero": 1})


def test_un_pedido_sin_articulos_bloquea():
    """El contrato: «su ausencia bloquea publicacion en esta version»."""
    tres = cargar()
    tres["articulos"] = tres["articulos"][tres["articulos"]["pedido"] != "O10"]
    assert tablas.revisar_salida(tres) == ({"pedidos_sin_articulos": 1}, {})


def test_el_importe_no_se_multiplica_por_las_cuotas():
    """Del contrato: 120,00 en 3 cuotas aporta 120,00 BRL, no 360,00."""
    tres = cargar()
    pedidos = metrics.filtrar_pedidos(tres["pedidos"])
    pagos = metrics.restringir_por_pedidos(tres["pagos"], pedidos)

    antes = metrics.importe_pagos(pagos)
    pagos["cuotas"] = 12
    assert metrics.importe_pagos(pagos) == antes == Decimal("1463.00")


def test_un_csv_con_otras_columnas_da_un_mensaje_util():
    """Sin columnas del contrato, el error dice qué falta y dónde se ajusta.

    El criterio de T07 pide que un archivo incompatible no se explique solo
    con un traceback.
    """
    with tempfile.TemporaryDirectory() as carpeta:
        destino = pathlib.Path(carpeta)
        for nombre in config.ARCHIVOS.values():
            (destino / nombre).write_text("una,otra\n1,2\n", encoding="utf-8")

        try:
            tablas.leer_tabla(destino, "pedidos")
        except tablas.SalidaNoDisponible as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber fallado")

    assert "pedidos.csv" in mensaje              # qué archivo
    assert config.PEDIDOS["pedido"] in mensaje   # qué columna falta
    assert "una" in mensaje                      # qué trae en su lugar
    assert "config.py" in mensaje                # dónde se arregla


def test_un_csv_de_cero_bytes_da_un_mensaje_util():
    """Un archivo truncado no se explica solo con un traceback de pandas."""
    with tempfile.TemporaryDirectory() as carpeta:
        destino = pathlib.Path(carpeta)
        for nombre in config.ARCHIVOS.values():
            (destino / nombre).write_text("", encoding="utf-8")

        try:
            tablas.leer_tabla(destino, "pedidos")
        except tablas.SalidaNoDisponible as error:
            assert "pedidos.csv" in str(error)
        else:
            raise AssertionError("tendría que haber fallado")


def test_una_salida_sin_filas_no_inventa_cifras():
    """CSV con cabecera y cero filas: es una salida válida, pero vacía.

    Tiene que leerse sin fallar y dar los mismos huecos que una selección
    vacía: ningún porcentaje y ningún importe inventado.
    """
    with tempfile.TemporaryDirectory() as carpeta:
        destino = pathlib.Path(carpeta)
        for clave, nombre in config.ARCHIVOS.items():
            columnas = {"pedidos": config.PEDIDOS,
                        "articulos": config.ARTICULOS,
                        "pagos": config.PAGOS}[clave]
            (destino / nombre).write_text(
                ",".join(columnas.values()) + "\n", encoding="utf-8")

        tres = tablas.leer_todas(destino)
        assert tablas.revisar_salida(tres) == ({}, {})

        # Con filtro de fechas, que es donde se usa el acceso .dt
        pedidos = metrics.filtrar_pedidos(tres["pedidos"],
                                          desde=dt.date(2017, 1, 1),
                                          hasta=dt.date(2018, 12, 31))
        pagos = metrics.restringir_por_pedidos(tres["pagos"], pedidos)

        assert metrics.n_pedidos(pedidos) == 0
        assert metrics.pct_repiten(pedidos) is None
        # Una salida sin filas no tiene registros de pago, así que el importe
        # no se conoce: no es cero.
        assert metrics.importe_pagos(pagos) is None
        assert metrics.pct_entregas_tardias(pedidos) == (None, 0)


def test_un_csv_que_no_existe_da_un_mensaje_util():
    with tempfile.TemporaryDirectory() as carpeta:
        destino = pathlib.Path(carpeta)
        assert not tablas.salida_completa(destino)

        try:
            tablas.leer_tabla(destino, "pagos")
        except tablas.SalidaNoDisponible as error:
            assert "pagos.csv" in str(error)
        else:
            raise AssertionError("tendría que haber fallado")


def test_las_fixtures_no_tienen_avisos_de_calidad():
    # Sin claves duplicadas, sin huérfanos y con todas las fechas de compra
    # legibles: los avisos que sí se esperan son los de retraso, aparte.
    assert tablas.revisar_salida(cargar()) == ({}, {})


def test_indicadores_de_la_seleccion_completa():
    pedidos, _, pagos = seleccionar()

    assert metrics.n_pedidos(pedidos) == 10
    assert metrics.n_personas(pedidos) == 8
    # 2 personas de 8 repiten: P1 (O01, O02) y P3 (O04, O05).
    assert metrics.pct_repiten(pedidos) == Decimal("25.00")
    # 1.330,00 de productos + 133,00 de flete = 1.463,00 pagados.
    assert metrics.importe_pagos(pagos) == Decimal("1463.00")

    porcentaje, excluidas = metrics.pct_entregas_tardias(pedidos)
    # Tardías O03, O05 y O09 sobre 9 comparables; O07 no tiene fecha.
    assert porcentaje == Decimal("33.33")
    assert excluidas == 1


# ---------------------------------------------------------------------------
# La trampa del grano
# ---------------------------------------------------------------------------

def test_el_importe_de_pagos_cuenta_cada_pago_una_vez():
    """O01 tiene 2 artículos y 2 pagos: su importe es 165,00, no 330,00."""
    _, _, pagos = seleccionar()
    de_o01 = pagos[pagos["pedido"] == "O01"]

    assert len(de_o01) == 2
    assert round(float(de_o01["importe"].sum()), 2) == 165.00


def test_unir_articulos_y_pagos_infla_el_importe():
    """Demuestra el error que el dashboard evita, con el número exacto.

    Si se unieran las dos tablas por `pedido`, O01 pasaría de 1 a 4 filas y su
    importe se contaría cuatro veces: el total subiría de 1.463,00 a 1.628,00,
    un 11,3 % inflado. Con Olist real el enunciado estima un 26 %.

    Este test no prueba código del dashboard: fija la cifra equivocada para
    que se note si alguna vez alguien hace ese JOIN.
    """
    _, articulos, pagos = seleccionar()

    correcto = metrics.importe_pagos(pagos)
    unido = articulos.merge(pagos, on="pedido", how="inner")
    inflado = metrics.suma_exacta(unido["importe"])

    assert correcto == Decimal("1463.00")
    assert inflado == Decimal("1628.00")
    assert inflado > correcto


def test_sin_registros_de_pago_el_importe_no_es_cero():
    """Contrato: «Si hay pedidos pero ningún registro de pago, el importe
    SHALL mostrarse «No disponible», no 0».

    En Olist real hay exactamente un pedido entregado sin pagos, así que
    basta con filtrar por su fecha y su estado para llegar aquí.
    """
    tres = cargar()
    pedidos = metrics.filtrar_pedidos(tres["pedidos"])
    sin_pagos = tres["pagos"].iloc[0:0]

    assert metrics.n_pedidos(pedidos) == 10
    assert metrics.importe_pagos(sin_pagos) is None
    assert metrics.cobertura_de_pagos(pedidos, sin_pagos) == (0, 10)


def test_registros_que_suman_cero_si_valen_cero():
    """Contrato: «Si hay registros cuya suma conocida es cero, SHALL
    mostrarse 0.00 BRL». Cero no es ausencia."""
    pedidos, _, pagos = seleccionar()
    pagos["importe"] = 0.00

    assert metrics.importe_pagos(pagos) == Decimal("0.00")
    assert metrics.cobertura_de_pagos(pedidos, pagos) == (10, 0)


def test_la_cobertura_cuenta_los_pedidos_con_y_sin_pago():
    pedidos, _, pagos = seleccionar()
    assert metrics.cobertura_de_pagos(pedidos, pagos) == (10, 0)

    # Se quitan los pagos de O10: un pedido queda sin registro, y el importe
    # baja, pero el pedido sigue contando como pedido y como persona.
    recortados = pagos[pagos["pedido"] != "O10"]
    assert metrics.cobertura_de_pagos(pedidos, recortados) == (9, 1)
    assert metrics.importe_pagos(recortados) == Decimal("1342.00")
    assert metrics.n_pedidos(pedidos) == 10


def test_importe_de_productos_excluye_flete_y_pagos():
    """El ranking usa `precio`: 1.330,00, no los 1.463,00 pagados."""
    _, articulos, _ = seleccionar()
    ranking = metrics.importe_productos_por(articulos, "categorias")

    assert round(float(ranking["importe"].sum()), 2) == 1330.00


# ---------------------------------------------------------------------------
# La repetición depende de la selección, no del historial
# ---------------------------------------------------------------------------

def test_quien_compro_fuera_del_periodo_no_es_repetidora():
    """P1 compró en enero y en junio. Filtrando enero, no repite."""
    pedidos, _, _ = seleccionar(desde=dt.date(2017, 1, 1),
                                hasta=dt.date(2017, 1, 31))

    assert metrics.n_pedidos(pedidos) == 2       # O01 y O03
    assert metrics.n_personas(pedidos) == 2      # P1 y P2
    # Hay personas y ninguna repite: 0 % es correcto aquí, no es un hueco.
    assert metrics.pct_repiten(pedidos) == Decimal("0.00")


def test_seleccion_filtrada_por_fecha_y_estado():
    """Primer trimestre de 2017, estados SP y RJ: O01, O03, O04 y O05."""
    pedidos, _, pagos = seleccionar(desde=dt.date(2017, 1, 1),
                                    hasta=dt.date(2017, 3, 31),
                                    estados=["SP", "RJ"])

    assert sorted(pedidos["pedido"]) == ["O01", "O03", "O04", "O05"]
    assert metrics.n_personas(pedidos) == 3                  # P1, P2, P3
    assert metrics.pct_repiten(pedidos) == Decimal("33.33")   # solo P3
    # 165,00 + 88,00 + 165,00 + 66,00
    assert metrics.importe_pagos(pagos) == Decimal("484.00")

    porcentaje, excluidas = metrics.pct_entregas_tardias(pedidos)
    assert porcentaje == Decimal("50.00")    # O03 y O05 de 4
    assert excluidas == 0


def test_los_limites_del_periodo_estan_incluidos():
    """O01 se compró el 10/01: con ese día como extremo, entra."""
    pedidos, _, _ = seleccionar(desde=dt.date(2017, 1, 10),
                                hasta=dt.date(2017, 1, 10))
    assert list(pedidos["pedido"]) == ["O01"]


def test_el_filtro_de_estado_es_el_del_cliente():
    pedidos, articulos, _ = seleccionar(estados=["MG"])

    assert sorted(pedidos["pedido"]) == ["O07", "O08"]
    # El ranking de vendedores se restringe por el estado del CLIENTE, aunque
    # los vendedores S04 y S05 estén en otra parte.
    ranking = metrics.importe_productos_por(articulos, "vendedores")
    assert sorted(ranking["grupo"]) == ["S04", "S05"]


# ---------------------------------------------------------------------------
# Fechas de entrega
# ---------------------------------------------------------------------------

def test_entregar_el_dia_estimado_no_es_retraso():
    """O08 se entregó el día estimado a las 23:50. Se comparan días naturales."""
    pedidos, _, _ = seleccionar(desde=dt.date(2017, 7, 1),
                                hasta=dt.date(2017, 7, 1))

    assert list(pedidos["pedido"]) == ["O08"]
    porcentaje, excluidas = metrics.pct_entregas_tardias(pedidos)
    assert porcentaje == Decimal("0.00")
    assert excluidas == 0


def test_se_excluye_si_el_dia_estimado_es_anterior_a_la_compra():
    """La segunda incoherencia del contrato, que faltaba.

    Una estimación anterior a la compra es imposible, aunque la entrega sí
    sea posterior a la compra.
    """
    tres = cargar()
    # O01 se compró el 10/01; se adelanta su estimación al 09/01.
    tres["pedidos"].loc[tres["pedidos"]["pedido"] == "O01",
                        "fecha_estimada"] = pd.Timestamp("2017-01-09")
    pedidos = metrics.filtrar_pedidos(tres["pedidos"])

    porcentaje, excluidas = metrics.pct_entregas_tardias(pedidos)
    assert excluidas == 2                      # O07 por fecha ausente, y O01
    assert porcentaje == Decimal("37.50")     # 3 tardíos de 8 comparables


def test_el_dia_estimado_igual_al_de_compra_sigue_siendo_comparable():
    """Excluye si es ANTERIOR al día de compra; el mismo día no."""
    tres = cargar()
    tres["pedidos"].loc[tres["pedidos"]["pedido"] == "O01",
                        "fecha_estimada"] = pd.Timestamp("2017-01-10")
    pedidos = metrics.filtrar_pedidos(tres["pedidos"])

    porcentaje, excluidas = metrics.pct_entregas_tardias(pedidos)
    assert excluidas == 1                      # solo O07, como en la base
    # O01 se entregó el 18/01 con estimación del 10/01: ahora es tardío.
    assert porcentaje == Decimal("44.44")     # 4 tardíos de 9


def test_pedido_sin_fecha_de_entrega_se_excluye_y_se_cuenta():
    """O07 no tiene fecha de entrega: el porcentaje no es calculable."""
    pedidos, _, _ = seleccionar(desde=dt.date(2018, 3, 12),
                                hasta=dt.date(2018, 3, 12))

    assert list(pedidos["pedido"]) == ["O07"]
    porcentaje, excluidas = metrics.pct_entregas_tardias(pedidos)
    assert porcentaje is None     # no 0 %: no se sabe
    assert excluidas == 1


# ---------------------------------------------------------------------------
# Selección vacía
# ---------------------------------------------------------------------------

def test_seleccion_vacia_no_inventa_porcentajes():
    pedidos, articulos, pagos = seleccionar(desde=dt.date(2019, 1, 1),
                                            hasta=dt.date(2019, 12, 31))

    assert pedidos.empty
    assert metrics.n_pedidos(pedidos) == 0
    assert metrics.n_personas(pedidos) == 0
    assert metrics.pct_repiten(pedidos) is None
    assert metrics.importe_pagos(pagos) is None
    assert metrics.cobertura_de_pagos(pedidos, pagos) == (0, 0)
    assert metrics.pct_entregas_tardias(pedidos) == (None, 0)
    assert metrics.clientes_una_vs_repetidores(pedidos).empty
    assert metrics.pagos_por_estado(pedidos, pagos).empty
    assert metrics.pedidos_por_mes(pedidos).empty
    assert metrics.importe_productos_por(articulos, "categorias").empty


def test_sin_estados_seleccionados_no_queda_nada():
    """Quitar todos los estados deja cero pedidos, no todos.

    Si el filtro vacío mostrara el total, la pantalla enseñaría cifras que
    nadie ha pedido y no habría forma de notarlo.
    """
    pedidos, _, pagos = seleccionar(estados=[])

    assert metrics.n_pedidos(pedidos) == 0
    assert metrics.pct_repiten(pedidos) is None
    assert metrics.importe_pagos(pagos) is None


def test_sin_filtro_de_estado_entran_todos():
    """`None` es distinto de lista vacía: significa que no hay filtro."""
    pedidos, _, _ = seleccionar(estados=None)
    assert metrics.n_pedidos(pedidos) == 10


# ---------------------------------------------------------------------------
# Datos de los cuatro gráficos
# ---------------------------------------------------------------------------

def test_clientes_una_compra_frente_a_repetidoras():
    pedidos, _, _ = seleccionar()
    datos = metrics.clientes_una_vs_repetidores(pedidos)

    assert list(datos["personas"]) == [6, 2]
    assert int(datos["personas"].sum()) == metrics.n_personas(pedidos)


def test_pagos_por_estado_suman_el_total_y_van_ordenados():
    pedidos, _, pagos = seleccionar()
    datos = metrics.pagos_por_estado(pedidos, pagos)

    assert list(datos["estado_cliente"]) == ["RJ", "SP", "MG"]
    assert list(datos["importe"]) == [682.00, 550.00, 231.00]
    # El desglose no puede sumar más que el indicador: si la unión con
    # pedidos multiplicara filas, este total se dispararía.
    assert metrics.suma_exacta(datos["importe"]) == metrics.importe_pagos(pagos)


def test_pedidos_por_mes_rellena_los_meses_sin_pedidos():
    pedidos, _, _ = seleccionar()
    datos = metrics.pedidos_por_mes(pedidos)

    # De 2017-01 a 2018-03 hay 15 meses; solo 7 tienen pedidos.
    assert len(datos) == 15
    assert int((datos["pedidos"] == 0).sum()) == 8
    assert int(datos["pedidos"].sum()) == metrics.n_pedidos(pedidos)


def test_ranking_de_vendedores_y_categorias():
    _, articulos, _ = seleccionar()

    vendedores = metrics.importe_productos_por(articulos, "vendedores")
    assert list(vendedores["grupo"]) == ["S04", "S02", "S03", "S05",
                                         "S01", "S06"]
    assert list(vendedores["etiqueta"]) == list(vendedores["grupo"])
    assert list(vendedores["importe"]) == [390.0, 280.0, 210.0, 190.0,
                                           150.0, 110.0]

    categorias = metrics.importe_productos_por(articulos, "categorias")
    assert list(categorias["etiqueta"]) == [
        "sports_leisure", "watches_gifts", "bed_bath_table",
        "computers_accessories", "pc_gamer", "health_beauty",
        config.ETIQUETA_SIN_CATEGORIA,
    ]
    assert list(categorias["importe"]) == [390.0, 280.0, 260.0, 150.0,
                                           120.0, 70.0, 60.0]


# ---------------------------------------------------------------------------
# Etiquetas de presentación: no deben tocar ningún cálculo
# ---------------------------------------------------------------------------

def test_la_suma_de_importes_es_exacta():
    """Se suma en céntimos enteros, así que no acumula error.

    La segunda comprobación es el problema que se evita: en coma flotante,
    0,10 + 0,20 no es 0,30.
    """
    assert metrics.suma_exacta([0.10, 0.20]) == Decimal("0.30")
    assert 0.10 + 0.20 != 0.30

    assert metrics.suma_exacta([]) == Decimal("0.00")
    assert metrics.suma_exacta([0.07] * 100) == Decimal("7.00")


def test_el_porcentaje_redondea_la_mitad_hacia_arriba():
    """El contrato pide «mitad hacia arriba»; Python redondea al par.

    1 de 800 es 0,125 %. Hacia arriba son 0,13 %; al par, 0,12 %. La segunda
    comprobación es lo que hacía el dashboard antes de este cambio.
    """
    assert metrics.porcentaje(1, 800) == Decimal("0.13")
    assert "{:.2f}".format(100 * 1 / 800) == "0.12"

    assert metrics.porcentaje(0, 10) == Decimal("0.00")
    assert metrics.porcentaje(3, 9) == Decimal("33.33")
    # Denominador cero: no hay nada que medir, y no es 0 %.
    assert metrics.porcentaje(5, 0) is None


def test_los_nombres_de_estado_solo_cambian_la_pantalla():
    assert config.nombre_estado("SP") == "SP — São Paulo"
    assert config.nombre_estado_corto("RJ") == "Rio de Janeiro"

    # Un código desconocido se muestra tal cual: si los datos reales traen
    # algo inesperado, se ve, en vez de desaparecer o fallar.
    assert config.nombre_estado("XX") == "XX"
    assert config.nombre_estado_corto("XX") == "XX"


def test_estan_las_veintisiete_unidades_de_brasil():
    assert len(config.ESTADOS_BRASIL) == 27
    # Brasil tiene 26 estados y un distrito federal.
    assert "DF" in config.ESTADOS_BRASIL


def test_los_estados_de_las_fixtures_tienen_nombre():
    tres = cargar()
    for codigo in tres["pedidos"]["estado_cliente"].unique():
        assert codigo in config.ESTADOS_BRASIL, codigo


def test_el_agregado_por_estado_sigue_devolviendo_codigos():
    """El nombre se añade al dibujar, no al calcular.

    Si `pagos_por_estado` devolviera nombres, el agregado dependeria de una
    tabla de traducción y un código sin nombre se perdería.
    """
    pedidos, _, pagos = seleccionar()
    datos = metrics.pagos_por_estado(pedidos, pagos)

    assert list(datos["estado_cliente"]) == ["RJ", "SP", "MG"]


def test_la_categoria_ausente_se_etiqueta_y_no_se_pierde():
    """O05 no trae categoría. Sus 60,00 siguen contando, con etiqueta."""
    _, articulos, _ = seleccionar()
    categorias = metrics.importe_productos_por(articulos, "categorias")

    sin_categoria = categorias[categorias["grupo"].isna()]
    assert len(sin_categoria) == 1
    assert sin_categoria["etiqueta"].iloc[0] == config.ETIQUETA_SIN_CATEGORIA
    assert float(sin_categoria["importe"].iloc[0]) == 60.00
    assert round(float(categorias["importe"].sum()), 2) == 1330.00


def test_la_categoria_sin_traduccion_se_etiqueta_en_portugues():
    """`pc_gamer` existe en Olist y no tiene traducción.

    El contrato: «Si existe categoría original sin traducción, SHALL
    conservarse y usarse el portugués como etiqueta».
    """
    _, articulos, _ = seleccionar()
    categorias = metrics.importe_productos_por(articulos, "categorias")

    fila = categorias[categorias["grupo"] == "pc_gamer"]
    assert len(fila) == 1
    assert fila["etiqueta"].iloc[0] == "pc_gamer"
    assert float(fila["importe"].iloc[0]) == 120.00


def test_no_se_funden_la_categoria_sin_traducir_y_la_ausente():
    """La regresión que corrige este bloque.

    Agrupando por la etiqueta traducida, `pc_gamer` (sin traducción) y el
    artículo sin categoría caían en el mismo grupo y sumaban 180,00, mezclando
    cosas distintas. Agrupando por la categoría original son dos grupos.
    """
    _, articulos, _ = seleccionar()
    categorias = metrics.importe_productos_por(articulos, "categorias")

    sin_traducir = categorias[categorias["grupo"] == "pc_gamer"]
    sin_categoria = categorias[categorias["grupo"].isna()]

    assert len(sin_traducir) == 1
    assert len(sin_categoria) == 1
    assert float(sin_traducir["importe"].iloc[0]) == 120.00
    assert float(sin_categoria["importe"].iloc[0]) == 60.00


def test_en_un_empate_la_categoria_ausente_va_despues():
    """Desempate del contrato: «categoría ausente al final de empates»."""
    _, articulos, _ = seleccionar()
    # Se igualan a 60,00 `beleza_saude` y el artículo sin categoría, para
    # provocar el empate que el contrato manda desempatar.
    articulos.loc[articulos["categoria_original"] == "beleza_saude",
                  "precio"] = 60.00
    categorias = metrics.importe_productos_por(articulos, "categorias")

    empate = categorias[categorias["importe"] == 60.00]
    assert list(empate["etiqueta"]) == ["health_beauty",
                                        config.ETIQUETA_SIN_CATEGORIA]
