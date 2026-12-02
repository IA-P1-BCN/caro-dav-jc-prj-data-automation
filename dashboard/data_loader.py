"""Caché, manifiesto y resolución de rutas - issue #7 (T07).

La lectura de los CSV está en `tablas.py`, que no depende de Streamlit. Aquí
queda lo que sí depende: de dónde se lee, cómo se identifica una generación y
cuándo se invalida la caché.

El dashboard no se conecta a MySQL. Su criterio de aceptación dice "el
dashboard no necesita credenciales MySQL", y al no haber aquí ni driver ni
conexión eso no es una promesa: es un hecho.

PROVISIONAL, marcado en cada sitio:

  - La ruta de los CSV la cierra T02 (#2).
  - La identidad de la generación la cierra T06 (#6), que hoy dice
    "manifiesto/puntero" sin decidir cuál. Está aislada en `leer_manifiesto()`
    e `identidad_salida()`: cuando se acuerde, se cambian esas dos funciones
    y el resto del dashboard no se entera.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

import config
import tablas
from tablas import SalidaNoDisponible

__all__ = ["Salida", "SalidaNoDisponible", "cargar_salida",
           "directorio_datos", "identidad_salida", "leer_manifiesto"]


@dataclass(frozen=True, eq=False)
class Salida:
    """Una generación de CSV, ya con los nombres internos del contrato."""

    pedidos: pd.DataFrame
    articulos: pd.DataFrame
    pagos: pd.DataFrame
    directorio: str
    identidad: str
    fecha_datos: str | None
    advertencias: dict
    es_demo: bool


# ---------------------------------------------------------------------------
# De dónde se leen los datos
# ---------------------------------------------------------------------------

def directorio_datos() -> tuple[Path, bool]:
    """Decide qué carpeta leer. Devuelve (directorio, es_demo).

    Orden: la variable de entorno manda; si no está, la salida real del ETL;
    y si tampoco existe, las fixtures en modo demostración.

    Si la variable de entorno apunta a una carpeta incompleta se avisa, en vez
    de caer en las fixtures sin decir nada: una configuración explícita que
    está mal tiene que dar la cara.
    """
    ruta_configurada = os.environ.get(config.VARIABLE_ENTORNO_DATOS)
    if ruta_configurada:
        return Path(ruta_configurada), False
    if tablas.salida_completa(config.DIRECTORIO_SALIDA):
        return config.DIRECTORIO_SALIDA, False
    return config.DIRECTORIO_FIXTURES, True


# ---------------------------------------------------------------------------
# Identidad de la generación: de aquí salen la caché y la fecha de los datos
# ---------------------------------------------------------------------------

def leer_manifiesto(directorio: Path) -> dict | None:
    """Lee el archivo que marca una generación completa, si existe.

    PROVISIONAL. T06 (#6) dice literalmente "por ejemplo generación
    identificada con manifiesto/puntero activado al final, coordinada con
    T07/T08": ni el mecanismo ni los campos están acordados. Esta función
    supone un JSON con `id_ejecucion`, `fecha` y `advertencias`. Es una
    propuesta, no un acuerdo.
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
    """Huella de la generación actual. Si cambia, Streamlit rehace la caché.

    Con manifiesto, es su id de ejecución. Sin manifiesto, el apaño de hoy:
    tamaño y fecha de modificación de los tres CSV.

    El apaño sirve para desarrollar, pero NO garantiza que los tres archivos
    vengan de la misma ejecución: si el ETL está a medio escribir se pueden
    leer dos generaciones mezcladas. Resolver eso es lo que tiene encomendado
    T06, y la razón de que exista el manifiesto.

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


# ---------------------------------------------------------------------------
# Carga con caché
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Leyendo la salida del ETL...")
def cargar_salida(directorio: str, identidad: str, es_demo: bool) -> Salida:
    """Lee las tres tablas y las deja listas para los indicadores.

    `identidad` no se usa para leer: está en la firma para formar parte de la
    clave de caché. Cuando el ETL publica una generación nueva la identidad
    cambia, Streamlit descarta lo guardado y vuelve a leer. Sin ese argumento
    el dashboard seguiría mostrando las cifras de antes.
    """
    carpeta = Path(directorio)
    if not identidad:
        raise SalidaNoDisponible(
            "Todavía no hay una salida completa en {}.\n"
            "Hacen falta estos tres archivos: {}.".format(
                carpeta, ", ".join(config.ARCHIVOS.values())))

    tres = tablas.leer_todas(carpeta)
    avisos = tablas.revisar_claves(tres)

    manifiesto = leer_manifiesto(carpeta) or {}
    advertencias_etl = manifiesto.get("advertencias")
    if isinstance(advertencias_etl, dict):
        avisos.update(advertencias_etl)

    fecha = manifiesto.get("fecha")
    if fecha is None:
        # Sin manifiesto: la fecha del archivo de pedidos, como aproximación.
        marca = (carpeta / config.ARCHIVOS["pedidos"]).stat().st_mtime
        fecha = pd.Timestamp(marca, unit="s").strftime("%Y-%m-%d %H:%M")

    return Salida(
        pedidos=tres["pedidos"],
        articulos=tres["articulos"],
        pagos=tres["pagos"],
        directorio=directorio,
        identidad=identidad,
        fecha_datos=fecha,
        advertencias=avisos,
        es_demo=es_demo,
    )
