"""El dashboard leyendo una generación del publicador de verdad - #8.

El resto de las pruebas escriben el manifiesto con una ayuda propia, copiada
del formato de T06. Esta no: publica con `etl/publication/store.py`, el módulo
que usa el ETL, y después lee esa carpeta con el dashboard. Es lo que descarta
que las dos mitades del acuerdo coincidan solo en lo que yo supuse.

No necesita MySQL ni Olist: los datos son los ejemplos ficticios de
aceptación de T01, y el publicador recibe una referencia de origen sintética.
Tampoco modifica nada de T06 — solo lo importa y lo ejecuta en una carpeta
temporal.

Si T06 cambia el manifiesto o la disposición de las carpetas, esta prueba
falla, y eso es justamente para lo que está: el aviso llega aquí y no en la
pantalla de alguien.
"""

from __future__ import annotations

import hashlib
import pathlib
import tempfile
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import ayudas
import config
import tablas
from test_contrato_t01 import esperado_de, medir

# Import normal, no `importorskip`. Lo señaló jcxk al revisar T08: `etl/` está
# siempre en este repositorio, así que si el módulo cambia de sitio o de
# nombre, esta prueba tiene que fallar y no saltarse en silencio, que es
# precisamente lo que venía a evitar.
from etl.publication import contract as contrato
from etl.publication import quality as calidad
from etl.publication import store as publicacion


@dataclass
class Tabla:
    """Lo que el publicador espera: columnas y filas nativas, sin convertir."""

    columns: tuple
    rows: list


def fecha(texto):
    return datetime.fromisoformat(texto) if texto else None


def tablas_de_los_ejemplos(datos: dict) -> dict:
    """Los ejemplos de T01 como tablas nativas, en el orden del contrato."""
    esquemas = contrato.load_contract().schemas
    filas = {
        "pedidos": [[fila["id"], fila["person"], fila["state"],
                     config.POBLACION, fecha(fila["purchase"]),
                     fecha(fila["actual"]), fecha(fila["estimated"])]
                    for fila in datos["orders"]],
        "articulos": [[fila["order"], fila["item"], fila["product"],
                       fila["seller"], fila["category"], fila["english"],
                       Decimal(fila["price"]), Decimal(fila["freight"])]
                      for fila in datos["items"]],
        "pagos": [[fila["order"], fila["sequence"], "credit_card",
                   fila["installments"], Decimal(fila["value"])]
                  for fila in datos["payments"]],
    }
    return {nombre: Tabla(esquema.columns, filas[nombre])
            for nombre, esquema in esquemas.items()}


def referencia_de_los_ejemplos(datos: dict):
    """La referencia independiente: las cifras que T01 dio por buenas.

    No se calculan sumando las filas: se leen del caso «all» de los ejemplos,
    que es donde están escritas a mano. Si el publicador y esas cifras no
    coincidieran, bloquearía la publicación, que es lo que tiene que hacer.
    """
    todos = next(caso for caso in datos["cases"] if caso["name"] == "all")
    esperado = todos["expected"]
    return calidad.SourceReference(
        {"pedidos": esperado["orders"], "articulos": len(datos["items"]),
         "pagos": len(datos["payments"])},
        {"articulos.price": Decimal(esperado["products"]),
         "articulos.freight_value": Decimal(esperado["freight"]),
         "pagos.payment_value": Decimal(esperado["payments"])},
        0,
        {"t01_examples.json": hashlib.sha256(
            ayudas.RUTA_EJEMPLOS_T01.read_bytes()).hexdigest()},
        "synthetic")


def publicar(raiz: pathlib.Path, identificador: str) -> dict:
    datos = ayudas.ejemplos_t01()

    def productor():
        return tablas_de_los_ejemplos(datos), referencia_de_los_ejemplos(datos)

    return publicacion.publish(raiz, productor, generation=identificador)


def test_el_dashboard_lee_una_generacion_publicada_por_t06(monkeypatch):
    """Y da las cifras de T01 para los siete casos."""
    datos = ayudas.ejemplos_t01()

    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal)
        manifiesto = publicar(raiz, "ejecucion-t06-001")

        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)

        origen = tablas.seleccionar_origen()
        salida = tablas.leer_salida(origen.directorio, origen.modo)

        assert origen.es_publicada
        assert origen.generacion == "ejecucion-t06-001"
        assert origen.aviso == ""

        # El manifiesto que escribió el publicador es el que el lector usa.
        assert salida["manifiesto"]["id_ejecucion"] == manifiesto["id_ejecucion"]
        assert salida["fecha_datos"] == manifiesto["fecha"]
        assert salida["manifiesto"]["contrato"]["version"] == \
            manifiesto["contrato"]["version"]

        for caso in datos["cases"]:
            assert medir(salida, caso) == esperado_de(caso), caso["name"]


def test_las_advertencias_del_publicador_llegan_a_la_pantalla(monkeypatch):
    """T06 cuenta las advertencias del contrato; el dashboard las enseña.

    Con los ejemplos de T01 hay pedidos sin pago, pedidos excluidos del
    cálculo de retrasos, artículos sin categoría o sin traducción y un pago de
    cero. Cada una tiene su frase en `config.ETIQUETAS_ADVERTENCIAS`: si T06
    añadiera una clave nueva, se vería tal cual en vez de desaparecer, y esta
    prueba lo recuerda.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal)
        manifiesto = publicar(raiz, "ejecucion-t06-002")

        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)
        origen = tablas.seleccionar_origen()
        salida = tablas.leer_salida(origen.directorio, origen.modo)

    assert manifiesto["advertencias"]
    for nombre, cuantos in manifiesto["advertencias"].items():
        assert salida["advertencias"][nombre] == cuantos
        assert nombre in config.ETIQUETAS_ADVERTENCIAS, (
            "advertencia nueva de T06 sin frase que mostrar: " + nombre)


def test_una_generacion_nueva_de_t06_sustituye_a_la_anterior(monkeypatch):
    """Publicar otra vez cambia la identidad, y con ella lo que se lee.

    El contenido de negocio es el mismo —mismo origen—, así que las cifras no
    cambian; lo que cambia es el identificador, que es lo que descarta la
    caché. Las dos carpetas siguen ahí: T06 no borra generaciones.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal)
        publicar(raiz, "ejecucion-t06-001")
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)
        primera = tablas.seleccionar_origen()

        publicar(raiz, "ejecucion-t06-002")
        segunda = tablas.seleccionar_origen()

        assert primera.identidad != segunda.identidad
        assert segunda.generacion == "ejecucion-t06-002"
        # La anterior sigue siendo legible: un lector puede estar usándola.
        assert primera.directorio.is_dir()
        assert tablas.leer_salida(primera.directorio, primera.modo)
