"""Pegamento de Streamlit - issue #7 (T07).

Todo lo que se puede probar sin levantar la interfaz vive en `tablas.py`:
leer los CSV, comprobarlos, el manifiesto y la huella de la generación. Aquí
queda solo lo que de verdad depende de Streamlit: la caché.

Esa separación es deliberada: mientras el manifiesto y la huella estaban en
este módulo no se podían probar, porque importar Streamlit no es posible en
cualquier entorno. Las pruebas están en `tests/test_salida.py` y solo
necesitan pandas.

El dashboard no se conecta a MySQL. Al no haber aquí ni driver ni conexión,
eso no es una promesa: es un hecho.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

import tablas
from tablas import SalidaNoDisponible

__all__ = ["Salida", "SalidaNoDisponible", "cargar_salida"]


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
