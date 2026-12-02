"""Pruebas de lectura y validación de una generación - issue #7 (T07).

Lo que se comprueba aquí es cuándo el dashboard puede usar una salida y
cuándo no, y cómo se identifica una generación para que la caché no
perpetúe cifras anteriores.

Solo pandas y las fixtures. Nada de Streamlit ni de MySQL.
"""

from __future__ import annotations

import tempfile

import ayudas
import config
import tablas


# ---------------------------------------------------------------------------
# Bloqueos: la salida existe, pero sus cifras serían falsas
# ---------------------------------------------------------------------------

def test_una_clave_duplicada_bloquea_en_vez_de_reventar():
    """Antes avisaba y después moría al pintar el gráfico de geografía.

    `pagos_por_estado` une pagos con pedidos con `validate="m:1"`, que con un
    `order_id` repetido lanza `MergeError`: la pantalla mostraba un aviso
    amable y acto seguido un traceback. El criterio de aceptación de T07
    prohíbe las dos cosas, métricas falsas y traceback como única
    explicación, así que la salida se bloquea antes de calcular nada.
    """
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ayudas.duplicar_primera_fila(carpeta / config.ARCHIVOS["pedidos"])

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")

    assert "claves_duplicadas_pedidos" in mensaje
    assert "no se puede usar" in mensaje


def test_un_pago_sin_pedido_bloquea():
    """Sumaría un importe que no pertenece a la selección."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        # Se queda el pago de O10 y desaparece su pedido.
        ayudas.quitar_filas(carpeta / config.ARCHIVOS["pedidos"], ["O10"])
        ayudas.quitar_filas(carpeta / config.ARCHIVOS["articulos"], ["O10"])

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            assert "pagos_sin_pedido" in str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")


def test_una_fecha_de_compra_ilegible_bloquea():
    """Sin fecha de compra el pedido se cae de todos los filtros, callado."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pedidos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8")
            .replace("2017-01-10 09:15:00", "no es una fecha"),
            encoding="utf-8")

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            assert "pedidos_sin_fecha_compra" in str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")


def test_un_bloqueo_nombra_todos_los_problemas():
    """El mensaje lista cada problema con su recuento, no solo el primero."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ayudas.duplicar_primera_fila(carpeta / config.ARCHIVOS["pedidos"])
        ayudas.duplicar_primera_fila(carpeta / config.ARCHIVOS["pagos"])

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")

    assert "claves_duplicadas_pedidos: 1" in mensaje
    assert "claves_duplicadas_pagos: 1" in mensaje


def test_las_fixtures_se_leen_sin_bloqueos_ni_advertencias():
    salida = tablas.leer_salida(config.DIRECTORIO_FIXTURES)

    assert salida["advertencias"] == {}
    assert len(salida["tablas"]["pedidos"]) == 10
    assert salida["fecha_datos"]


def test_una_advertencia_no_bloquea():
    """Un estado distinto de `delivered` se cuenta y se enseña, no bloquea."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pedidos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8")
            .replace("O01,P1,SP,delivered", "O01,P1,SP,shipped"),
            encoding="utf-8")

        salida = tablas.leer_salida(carpeta)

    assert salida["advertencias"] == {"pedidos_fuera_de_delivered": 1}
    assert len(salida["tablas"]["pedidos"]) == 10
