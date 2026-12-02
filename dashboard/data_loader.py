"""Pegamento de Streamlit - issue #7 (T07).

Todo lo que se puede probar sin levantar la interfaz vive en `tablas.py`:
leer los CSV, comprobarlos, el manifiesto y la huella de la generación. Aquí
queda solo lo que de verdad depende de Streamlit —la caché— y la resolución
de la carpeta de datos.

Esa separación es deliberada: mientras el manifiesto y la huella estaban en
este módulo no se podían probar, porque importar Streamlit no es posible en
cualquier entorno. Las pruebas están en `tests/test_salida.py` y solo
necesitan pandas.

El dashboard no se conecta a MySQL. Al no haber aquí ni driver ni conexión,
eso no es una promesa: es un hecho.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

import config
import tablas
from tablas import SalidaNoDisponible

__all__ = ["Salida", "SalidaNoDisponible", "cargar_salida",
           "directorio_datos"]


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


@st.cache_data(show_spinner="Leyendo la salida del ETL...")
def cargar_salida(directorio: str, identidad: str, es_demo: bool) -> Salida:
    """Lee una generación y la deja lista para los indicadores.

    `identidad` no se usa para leer: está en la firma para formar parte de la
    clave de caché. Cuando el ETL publica una generación nueva la identidad
    cambia, Streamlit descarta lo guardado y vuelve a leer. Sin ese argumento
    el dashboard seguiría mostrando las cifras de antes.
    """
    leida = tablas.leer_salida(Path(directorio))
    return Salida(
        pedidos=leida["tablas"]["pedidos"],
        articulos=leida["tablas"]["articulos"],
        pagos=leida["tablas"]["pagos"],
        directorio=directorio,
        identidad=identidad,
        fecha_datos=leida["fecha_datos"],
        advertencias=leida["advertencias"],
        es_demo=es_demo,
    )
