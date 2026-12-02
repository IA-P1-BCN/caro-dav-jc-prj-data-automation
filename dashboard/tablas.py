"""Lectura y comprobación de los tres CSV - issue #7 (T07).

Solo pandas. Sin Streamlit a propósito: así los tests de `metrics.py` se
ejecutan sin instalar la interfaz, y la lectura se puede probar por separado
de la caché y del manifiesto, que viven en `data_loader.py`.
"""

from __future__ import annotations

import json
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


# ---------------------------------------------------------------------------
# Identidad de la generación: de aquí salen la caché y la fecha de los datos
# ---------------------------------------------------------------------------

def leer_manifiesto(directorio: Path) -> dict | None:
    """Lee el archivo que marca una generación completa, si existe.

    PROVISIONAL. T06 dice «por ejemplo generación identificada con
    manifiesto/puntero activado al final, coordinada con T07/T08»: ni el
    mecanismo ni los campos están acordados. Esta función supone un JSON con
    `id_ejecucion`, `fecha` y `advertencias`. Es una propuesta.
    """
    ruta = Path(directorio) / config.ARCHIVO_MANIFIESTO
    if not ruta.is_file():
        return None
    try:
        contenido = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return None
    return contenido if isinstance(contenido, dict) else None


def identidad_salida(directorio: Path) -> str:
    """Huella de la generación actual. Si cambia, hay que releer.

    Con manifiesto, es su id de ejecución. Sin manifiesto, el apaño de hoy:
    tamaño y fecha de modificación de los tres CSV. El apaño sirve para
    desarrollar, pero NO detecta una generación a medio escribir; resolverlo
    es lo que tiene encomendado T06.

    Devuelve cadena vacía si falta algún archivo.
    """
    carpeta = Path(directorio)
    manifiesto = leer_manifiesto(carpeta)
    if manifiesto and manifiesto.get("id_ejecucion"):
        return "manifiesto:{}".format(manifiesto["id_ejecucion"])

    partes = []
    for nombre in config.ARCHIVOS.values():
        ruta = carpeta / nombre
        if not ruta.is_file():
            return ""
        estado = ruta.stat()
        partes.append("{}:{}:{}".format(nombre, estado.st_size,
                                        int(estado.st_mtime)))
    return "mtime:" + "|".join(partes)


def fecha_de_la_salida(directorio: Path, manifiesto: dict | None) -> str:
    """Cuándo se generó la salida que se está leyendo.

    La del manifiesto si la trae; si no, la fecha del archivo de pedidos
    como aproximación.
    """
    if manifiesto and manifiesto.get("fecha"):
        return str(manifiesto["fecha"])
    marca = (Path(directorio) / config.ARCHIVOS["pedidos"]).stat().st_mtime
    return pd.Timestamp(marca, unit="s").strftime("%Y-%m-%d %H:%M")


def leer_salida(directorio: Path) -> dict:
    """Lee y comprueba una generación completa. Solo pandas.

    Devuelve las tres tablas, la fecha de los datos y las advertencias, o
    lanza `SalidaNoDisponible` si no hay nada legible.
    """
    carpeta = Path(directorio)
    if not identidad_salida(carpeta):
        raise SalidaNoDisponible(
            "Todavía no hay una salida completa en {}.\n"
            "Hacen falta estos tres archivos: {}.".format(
                carpeta, ", ".join(config.ARCHIVOS.values())))

    tres = leer_todas(carpeta)
    avisos = revisar_claves(tres)

    manifiesto = leer_manifiesto(carpeta) or {}
    advertencias_etl = manifiesto.get("advertencias")
    if isinstance(advertencias_etl, dict):
        avisos.update(advertencias_etl)

    return {
        "tablas": tres,
        "fecha_datos": fecha_de_la_salida(carpeta, manifiesto),
        "advertencias": avisos,
    }
