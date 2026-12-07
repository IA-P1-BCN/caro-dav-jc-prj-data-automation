"""La página entera, ejecutada sin navegador - issue #8.

`AppTest` es el arnés de pruebas de Streamlit: ejecuta `app.py` en memoria y
deja consultar lo que habría salido en pantalla. No sustituye la revisión
visual —no dice si un gráfico se lee bien—, pero sí comprueba lo que una
revisión a ojo no garantiza: que la página no lanza ninguna excepción, que los
cinco indicadores muestran las cifras esperadas y que cada situación acordada
con T06 saca su aviso.

En T07 esto se comprobaba solo mirando la pantalla, así que un error al
colocar un elemento no lo detectaba ninguna prueba.

Sin MySQL y sin Olist: los datos son las fixtures ficticias.
"""

from __future__ import annotations

import pathlib
import tempfile

import pytest

import ayudas
import config

pantalla = pytest.importorskip(
    "streamlit.testing.v1",
    reason="hace falta streamlit para ejecutar la página")

APP = config.RAIZ_DASHBOARD / "app.py"

# Cifras de las fixtures, calculadas a mano en `fixtures/README.md`.
ESPERADAS = {
    "Pedidos entregados": "10",
    "Personas compradoras": "8",
    "Repiten compra": "25,00 %",
    "Importe registrado en pagos (BRL)": "1.463,00",
    "Entregas tardías": "33,33 %",
}


def abrir(carpeta, monkeypatch):
    """Ejecuta la página leyendo de esa carpeta de publicación."""
    monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(carpeta))
    prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
    return prueba.run()


def indicadores(prueba) -> dict:
    return {elemento.label: elemento.value for elemento in prueba.metric}


def textos(prueba) -> str:
    """Todo lo que se ha escrito, para buscar una frase concreta."""
    partes = [elemento.value for grupo in
              (prueba.caption, prueba.warning, prueba.error, prueba.info,
               prueba.markdown)
              for elemento in grupo]
    return "\n".join(str(parte) for parte in partes)


def test_la_pagina_muestra_los_cinco_indicadores_de_una_generacion(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")

        prueba = abrir(raiz, monkeypatch)

    assert not prueba.exception
    assert indicadores(prueba) == ESPERADAS
    escrito = textos(prueba)
    # Alcance, unidades, frescura e identidad, antes de cualquier cifra.
    assert config.POBLACION in escrito
    assert config.MONEDA in escrito
    assert "fecha de compra" in escrito
    assert "ejecucion-001" in escrito
    # Y la cobertura del importe, que impide leerlo como la totalidad cobrada.
    assert "con registro de pago" in escrito
    assert not prueba.warning          # una generación válida no avisa de nada


def test_la_pagina_no_presenta_el_importe_como_beneficio(monkeypatch):
    """El criterio de la issue: no es beneficio ni ingresos de Olist."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")

        prueba = abrir(raiz, monkeypatch)

    assert config.ETIQUETA_IMPORTE in " ".join(indicadores(prueba))
    for palabra in ("beneficio", "ingresos", "facturación", "ventas totales"):
        etiquetas = " ".join(indicadores(prueba)).lower()
        assert palabra not in etiquetas, palabra


def test_sin_generacion_la_pagina_lo_dice_y_ensena_la_demostracion(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA",
                            pathlib.Path(temporal) / "output")
        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60).run()

    assert not prueba.exception
    assert "No hay datos válidos disponibles" in textos(prueba)
    assert "fixtures ficticias" in textos(prueba)
    # La interfaz se puede revisar igual: los cinco indicadores están.
    assert len(prueba.metric) == 5


def test_una_generacion_nueva_que_falla_conserva_la_anterior(monkeypatch):
    """Lo acordado con T06: se identifica como anterior, no se vacía la página.

    Con la generación fijada por sesión, esto tiene dos pasos, y los dos
    importan:

      1. El ETL activa otra generación. La sesión sigue con la suya y lo dice,
         porque cambiar de datos a mitad de una consulta sería peor.
      2. Se pide la nueva, y resulta que no se puede usar. Entonces sí se
         enseña el motivo y se conservan las cifras de la anterior, nombrada.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")
        monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(raiz))

        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
        prueba.run()
        assert indicadores(prueba) == ESPERADAS

        # 1. El ETL activa una generación que no se puede usar.
        ayudas.activar_generacion(raiz, "ejecucion-002")
        prueba.run()

        assert not prueba.exception
        escrito = textos(prueba)
        assert "ha activado otra generación" in escrito
        assert "ejecucion-002" in escrito        # la que el ETL ha activado
        assert indicadores(prueba) == ESPERADAS  # las cifras no se han movido

        # 2. Se pide la nueva: no se puede leer, y se dice.
        prueba.button[0].click().run()

    assert not prueba.exception
    escrito = textos(prueba)
    assert "generación anterior" in escrito
    assert "ejecucion-002" in escrito          # la que ha fallado
    assert indicadores(prueba) == ESPERADAS    # y las cifras siguen siendo
    assert "ejecucion-001" in escrito          # las de la anterior


def test_sin_ningun_estado_seleccionado_no_se_inventan_porcentajes(monkeypatch):
    """Selección vacía: cero pedidos y «Sin datos» en vez de 0 %."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")

        prueba = abrir(raiz, monkeypatch)
        prueba.multiselect[0].set_value([]).run()

    assert not prueba.exception
    medidas = indicadores(prueba)
    assert medidas["Pedidos entregados"] == "0"
    assert medidas["Personas compradoras"] == "0"
    assert medidas["Repiten compra"] == config.ETIQUETA_SIN_DATOS
    assert medidas["Entregas tardías"] == config.ETIQUETA_SIN_DATOS
    assert medidas["Importe registrado en pagos (BRL)"] == \
        config.ETIQUETA_SIN_DATOS
    assert "Ningún pedido entra en la selección" in textos(prueba)
