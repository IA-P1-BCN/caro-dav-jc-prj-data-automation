"""Lectura y comprobación de los tres CSV - issue #7 (T07).

Solo pandas. Sin Streamlit a propósito: así los tests de `metrics.py` se
ejecutan sin instalar la interfaz, y la lectura se puede probar por separado
de la caché y del manifiesto, que viven en `data_loader.py`.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

import config


class SalidaNoDisponible(Exception):
    """No hay una generación de CSV que se pueda leer con el contrato actual."""


MAPAS = {
    "pedidos": config.PEDIDOS,
    "articulos": config.ARTICULOS,
    "pagos": config.PAGOS,
}


def salida_completa(directorio: Path) -> bool:
    return all((directorio / nombre).is_file()
               for nombre in config.ARCHIVOS.values())


def leer_tabla(directorio: Path, clave: str) -> pd.DataFrame:
    """Lee un CSV, comprueba las columnas del contrato y las renombra.

    Renombrar aquí es lo que permite que el resto del dashboard use nombres
    estables: si el ETL cambia una columna, se toca `config.py` y nada más.
    """
    mapa = MAPAS[clave]
    ruta = Path(directorio) / config.ARCHIVOS[clave]

    if not ruta.is_file():
        raise SalidaNoDisponible("Falta {} en {}.".format(ruta.name,
                                                          directorio))
    try:
        bruto = pd.read_csv(ruta)
    except Exception as error:  # vacío, corrupto, codificación inesperada
        raise SalidaNoDisponible(
            "No se pudo leer {}: {}".format(ruta.name, error)) from error

    ausentes = [externo for externo in mapa.values()
                if externo not in bruto.columns]
    if ausentes:
        raise SalidaNoDisponible(
            "{}: faltan las columnas {}.\n"
            "El archivo trae: {}.\n"
            "Si el ETL las llama de otra forma, se ajusta la correspondencia "
            "en dashboard/config.py y no hace falta tocar nada más."
            .format(ruta.name, ausentes, list(bruto.columns)))

    inverso = {externo: interno for interno, externo in mapa.items()}
    tabla = bruto.rename(columns=inverso)[list(mapa.keys())]

    for columna in config.FECHAS[clave]:
        tabla[columna] = pd.to_datetime(tabla[columna], errors="coerce")

    return tabla


def leer_todas(directorio: Path) -> dict[str, pd.DataFrame]:
    return {clave: leer_tabla(directorio, clave) for clave in config.ARCHIVOS}


def revisar_claves(tablas: dict[str, pd.DataFrame]) -> dict:
    """Cuenta claves duplicadas, pedidos huérfanos y fechas ilegibles.

    No corrige nada. Bloquear una salida inconsistente es tarea del ETL
    (issue #6); el dashboard solo tiene que avisar, porque mostrar cifras
    calladamente sobre datos duplicados sería peor que enseñar el aviso.
    """
    avisos: dict[str, int] = {}

    for clave, tabla in tablas.items():
        duplicadas = int(tabla.duplicated(subset=config.CLAVES[clave]).sum())
        if duplicadas:
            avisos["claves_duplicadas_" + clave] = duplicadas

    pedidos = set(tablas["pedidos"]["pedido"])
    for clave in ("articulos", "pagos"):
        huerfanos = int((~tablas[clave]["pedido"].isin(pedidos)).sum())
        if huerfanos:
            avisos[clave + "_sin_pedido"] = huerfanos

    ilegibles = int(tablas["pedidos"]["fecha_compra"].isna().sum())
    if ilegibles:
        avisos["pedidos_sin_fecha_compra"] = ilegibles

    # El contrato fija la población en `delivered` y hace de `order_status`
    # una columna obligatoria. Comprobarla es barato, y evita que la pantalla
    # afirme una población que los datos no respetan.
    fuera = int((tablas["pedidos"]["estado_pedido"] != config.POBLACION).sum())
    if fuera:
        avisos["pedidos_fuera_de_" + config.POBLACION] = fuera

    # «payment_installments … Mayor o igual que cero; cero se advierte».
    cuotas_cero = int((tablas["pagos"]["cuotas"] == 0).sum())
    if cuotas_cero:
        avisos["pagos_con_cuotas_cero"] = cuotas_cero

    # «Cada pedido entregado SHALL tener al menos un artículo». Bloquear eso
    # es del ETL; aquí solo se cuenta, para que no pase inadvertido si llega.
    con_articulos = set(tablas["articulos"]["pedido"])
    sin_articulos = sum(1 for pedido in pedidos if pedido not in con_articulos)
    if sin_articulos:
        avisos["pedidos_sin_articulos"] = sin_articulos

    return avisos
