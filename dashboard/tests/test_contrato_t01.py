"""Los cinco indicadores contra los ejemplos de aceptación de T01 - #8.

Las pruebas de `test_metrics.py` comprueban cada regla por separado con las
fixtures del dashboard. Estas comprueban otra cosa: que los cinco indicadores
y los importes de productos dan **exactamente** las cifras que T01 calculó a
mano para sus siete casos, con sus filtros.

Es la referencia independiente que pide la issue: los valores esperados están
escritos en `docs/verification/t01_examples.json`, los calculó David al
especificar el contrato y no salen de este código. Si el dashboard y esa
especificación discrepan, hay que investigarlo antes de publicar una cifra.

Los ejemplos se escriben como los tres CSV del contrato y se leen por el mismo
camino que una salida del ETL, así que la comprobación cubre la lectura, los
filtros y los indicadores juntos.
"""

from __future__ import annotations

import tempfile
from decimal import Decimal

import ayudas
import config
import metrics
import tablas


def medir(salida: dict, caso: dict) -> dict:
    """Aplica los filtros del caso y devuelve lo mismo que muestra la pantalla.

    Las claves son las de T01, para poder comparar los dos diccionarios de una
    vez y que el fallo diga qué indicador se ha movido.
    """
    pedidos = metrics.filtrar_pedidos(salida["tablas"]["pedidos"],
                                      caso["start"], caso["end"],
                                      caso["states"])
    articulos = metrics.restringir_por_pedidos(salida["tablas"]["articulos"],
                                               pedidos)
    pagos = metrics.restringir_por_pedidos(salida["tablas"]["pagos"], pedidos)

    tardias, excluidas = metrics.pct_entregas_tardias(pedidos)
    repiten = metrics.pct_repiten(pedidos)
    importe = metrics.importe_pagos(pagos)
    _, sin_pago = metrics.cobertura_de_pagos(pedidos, pagos)

    productos = metrics.importe_productos_por(articulos, "vendedores")
    return {
        "orders": metrics.n_pedidos(pedidos),
        "people": metrics.n_personas(pedidos),
        "repeat_percent": None if repiten is None else str(repiten),
        "payments": None if importe is None else str(importe),
        "missing_payment_orders": sin_pago,
        "late_percent": None if tardias is None else str(tardias),
        "excluded_dates": excluidas,
        # El importe de productos no es un indicador: es la base del cuarto
        # gráfico. Se compara porque T01 también lo dio por bueno, y porque es
        # lo que distingue sumar `price` de sumar el pago completo.
        "products": (None if productos.empty
                     else str(metrics.suma_exacta(productos["importe"]))),
    }


def esperado_de(caso: dict) -> dict:
    """Lo que dice T01, sin el flete: el dashboard no lo muestra."""
    return {clave: valor for clave, valor in caso["expected"].items()
            if clave != "freight"}


def test_los_siete_casos_de_aceptacion_de_t01_dan_sus_cifras():
    datos = ayudas.ejemplos_t01()

    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.escribir_ejemplos_t01(temporal)
        salida = tablas.leer_salida(carpeta, "sueltos")

    assert len(salida["tablas"]["pedidos"]) == 6
    assert len(salida["tablas"]["articulos"]) == 7
    assert len(salida["tablas"]["pagos"]) == 7

    for caso in datos["cases"]:
        assert medir(salida, caso) == esperado_de(caso), caso["name"]


def test_los_ejemplos_de_t01_se_publican_y_se_leen_igual():
    """Lo mismo, pero leído como una generación publicada.

    Si el manifiesto y los CSV se comprobasen mal, las cifras no llegarían a
    calcularse. Que los siete casos sigan dando lo mismo confirma que las
    comprobaciones de integridad no alteran lo que se lee.
    """
    datos = ayudas.ejemplos_t01()

    with tempfile.TemporaryDirectory() as temporal:
        raiz = ayudas.Path(temporal) / "output"
        carpeta = ayudas.escribir_ejemplos_t01(
            raiz / config.DIRECTORIO_GENERACIONES / "ejemplos-t01")
        ayudas.escribir_manifiesto(
            carpeta, **ayudas.manifiesto_de(carpeta, "ejemplos-t01"))
        ayudas.activar_generacion(raiz, "ejemplos-t01")

        salida = tablas.leer_salida(carpeta, "generacion")

        for caso in datos["cases"]:
            assert medir(salida, caso) == esperado_de(caso), caso["name"]


def test_el_caso_de_la_union_directa_sigue_dando_el_doble():
    """El contraejemplo de T01, con los datos de T01.

    El pedido O1 tiene dos artículos y dos pagos. Lo correcto son 33,00 BRL.
    Uniendo artículos y pagos por pedido saldrían 66,00: cuatro combinaciones
    en vez de dos registros. Es la trampa del grano, y la razón de que el
    dashboard restrinja cada tabla por separado.
    """
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.escribir_ejemplos_t01(temporal)
        salida = tablas.leer_salida(carpeta, "sueltos")

    pedidos = salida["tablas"]["pedidos"]
    o1 = pedidos[pedidos["pedido"] == "O1"]
    articulos = metrics.restringir_por_pedidos(salida["tablas"]["articulos"],
                                               o1)
    pagos = metrics.restringir_por_pedidos(salida["tablas"]["pagos"], o1)

    assert metrics.importe_pagos(pagos) == Decimal("33.00")

    union = articulos.merge(pagos, on="pedido")
    assert metrics.suma_exacta(union["importe"]) == Decimal("66.00")
