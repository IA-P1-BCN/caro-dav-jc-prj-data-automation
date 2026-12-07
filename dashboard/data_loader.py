"""Pegamento de Streamlit - issues #7 y #8 (T07/T08).

Todo lo que se puede probar sin levantar la interfaz vive en `tablas.py`:
elegir la generación, leer los CSV, comprobarlos contra el manifiesto y
conciliar las cifras. Aquí queda solo lo que de verdad depende de Streamlit:
la caché.

Esa separación es deliberada: mientras el manifiesto y la selección estaban en
este módulo no se podían probar, porque importar Streamlit no es posible en
cualquier entorno. Las pruebas están en `tests/test_salida.py` y
`tests/test_generacion.py`, y solo necesitan pandas.

El dashboard no se conecta a MySQL. Al no haber aquí ni driver ni conexión,
eso no es una promesa: es un hecho.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import streamlit as st

import tablas
from tablas import SalidaInvalida, SalidaNoDisponible

__all__ = ["Salida", "SalidaInvalida", "SalidaNoDisponible", "cargar_salida"]


@dataclass(frozen=True, eq=False)
class Salida:
    """Una generación de CSV, ya con los nombres internos del contrato."""

    pedidos: pd.DataFrame
    articulos: pd.DataFrame
    pagos: pd.DataFrame
    directorio: str
    identidad: str
    modo: str
    fecha_datos: str | None
    advertencias: dict
    manifiesto: dict = field(default_factory=dict)

    @property
    def es_demo(self) -> bool:
        return self.modo == "demo"

    @property
    def es_publicada(self) -> bool:
        return self.modo == "generacion"


@st.cache_data(show_spinner="Leyendo la salida del ETL...")
def cargar_salida(directorio: str, identidad: str, modo: str) -> Salida:
    """Lee una generación y la deja lista para los indicadores.

    `identidad` no se usa para leer: está en la firma para formar parte de la
    clave de caché. Cuando el ETL activa una generación nueva la identidad
    cambia, Streamlit descarta lo guardado y vuelve a leer. Sin ese argumento
    el dashboard seguiría mostrando las cifras de antes.

    Que la clave incluya la identidad es además lo que permite conservar una
    generación anterior ya leída: su entrada de caché sigue ahí aunque el
    selector señale otra, que es justo lo que pide el acuerdo con T06.
    """
    leida = tablas.leer_salida(Path(directorio), modo)
    return Salida(
        pedidos=leida["tablas"]["pedidos"],
        articulos=leida["tablas"]["articulos"],
        pagos=leida["tablas"]["pagos"],
        directorio=directorio,
        identidad=identidad,
        modo=modo,
        fecha_datos=leida["fecha_datos"],
        advertencias=leida["advertencias"],
        manifiesto=leida["manifiesto"],
    )
