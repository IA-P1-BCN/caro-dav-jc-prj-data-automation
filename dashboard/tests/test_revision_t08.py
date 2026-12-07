"""Lo que señaló jcxk al revisar T08, con una prueba por punto - #8.

Cada prueba de aquí falla sin su arreglo. Están juntas y no repartidas por los
otros archivos a propósito: así se ve de un tirón qué cubría la revisión, y la
siguiente persona que lea el informe puede comprobar punto por punto que lo
que dice está cerrado.

El orden es el del informe: primero lo importante, después lo menor.

Solo pandas y Streamlit en modo prueba. Nada de MySQL ni de Olist real.
"""

from __future__ import annotations

import json
import pathlib
import tempfile
from decimal import Decimal

import pandas as pd
import pytest

import ayudas
import config
import metrics
import tablas

pantalla = pytest.importorskip("streamlit.testing.v1",
                               reason="hace falta Streamlit para la pantalla")

APP = config.RAIZ_DASHBOARD / "app.py"


def publicada(raiz, identificador="ejecucion-001", **extra):
    """Publica una generación con los ejemplos de T01 y la activa."""
    return ayudas.publicar_generacion(raiz, identificador, **extra)


def origen_de(raiz, monkeypatch, fijada=None):
    monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
    monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)
    return tablas.seleccionar_origen(fijada=fijada)


def error_al_leer(raiz, monkeypatch, tipo=tablas.SalidaInvalida) -> str:
    monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
    monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)
    try:
        origen = tablas.seleccionar_origen()
        tablas.leer_salida(origen.directorio, origen.modo)
    except tipo as error:
        return str(error)
    raise AssertionError("tendría que haber fallado con " + tipo.__name__)


def textos(prueba) -> str:
    partes = []
    for bloque in (prueba.markdown, prueba.caption, prueba.warning,
                   prueba.error, prueba.info, prueba.success):
        partes.extend(elemento.value for elemento in bloque)
    return "\n".join(partes)


# ---------------------------------------------------------------------------
# 1. Las fixtures no se muestran como «generación anterior»
# ---------------------------------------------------------------------------

def test_las_fixtures_no_se_recuerdan_como_generacion_anterior(monkeypatch):
    """Antes, el respaldo volvía a las fixtures sin decir que eran ficticias.

    La secuencia que lo provocaba: primera carga sin selector —se ven las
    fixtures— y después el ETL activa una generación que no valida. El
    respaldo cargaba lo último que había funcionado, que eran las fixtures, y
    la pantalla decía «Se está mostrando una generación anterior» con el aviso
    de datos de demostración ya desaparecido.

    Ahora solo se recuerda una generación publicada. Con un selector presente
    y roto, lo que toca es decir que no hay datos: volver a las fixtures sería
    el sustituto silencioso que el acuerdo con T06 prohíbe.

    La carpeta se cambia en `config`, no con la variable de entorno, porque la
    variable es justo lo que impide pasar a la demostración, y aquí hace falta
    pasar a ella para reproducir lo que señaló la revisión.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        raiz.mkdir()
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)

        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
        prueba.run()
        primera = textos(prueba)

        # El ETL activa una generación que no existe.
        ayudas.activar_generacion(raiz, "ejecucion-002")
        prueba.run()
        segunda = textos(prueba)

    assert not prueba.exception
    # Primera carga: las fixtures, dichas como tales.
    assert "No hay datos válidos disponibles" in primera
    assert "fixtures ficticias" in primera
    # Y lo corregido: las fixtures no reaparecen disfrazadas de generación.
    assert "generación anterior" not in segunda
    assert "ejecucion-002" in segunda
    assert "No hay datos que mostrar" in segunda


# ---------------------------------------------------------------------------
# 2. El manifiesto se comprueba entero, o no se usa
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("campo", ["bytes", "filas"])
def test_un_recuento_que_falta_en_el_manifiesto_bloquea(monkeypatch, campo):
    """Antes, sin `bytes` o sin `filas` la comprobación se saltaba callada."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = publicada(raiz)
        manifiesto = json.loads(
            (carpeta / config.ARCHIVO_MANIFIESTO).read_text(encoding="utf-8"))
        del manifiesto["archivos"]["pedidos.csv"][campo]
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_al_leer(raiz, monkeypatch)

    assert campo in mensaje
    assert "pedidos.csv" in mensaje


def test_un_recuento_que_no_es_entero_bloquea(monkeypatch):
    """`"11"` no es 11: comparar texto con entero no comprueba nada."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = publicada(raiz)
        manifiesto = json.loads(
            (carpeta / config.ARCHIVO_MANIFIESTO).read_text(encoding="utf-8"))
        filas = manifiesto["archivos"]["pagos.csv"]["filas"]
        manifiesto["archivos"]["pagos.csv"]["filas"] = str(filas)
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_al_leer(raiz, monkeypatch)

    assert "filas" in mensaje and "pagos.csv" in mensaje


def test_un_sha256_que_no_lo_es_bloquea(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = publicada(raiz)
        manifiesto = json.loads(
            (carpeta / config.ARCHIVO_MANIFIESTO).read_text(encoding="utf-8"))
        manifiesto["archivos"]["articulos.csv"]["sha256"] = "sin comprobar"
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_al_leer(raiz, monkeypatch)

    assert "sha256" in mensaje and "articulos.csv" in mensaje


def test_un_total_que_falta_bloquea(monkeypatch):
    """Faltando un total no hay con qué conciliar ese importe."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = publicada(raiz)
        manifiesto = json.loads(
            (carpeta / config.ARCHIVO_MANIFIESTO).read_text(encoding="utf-8"))
        del manifiesto["totales_brl"]["articulos.freight_value"]
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_al_leer(raiz, monkeypatch)

    assert "articulos.freight_value" in mensaje
    assert "totales_brl" in mensaje


def test_sin_totales_no_se_lee(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = publicada(raiz)
        manifiesto = json.loads(
            (carpeta / config.ARCHIVO_MANIFIESTO).read_text(encoding="utf-8"))
        del manifiesto["totales_brl"]
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_al_leer(raiz, monkeypatch)

    assert "totales_brl" in mensaje


def test_unas_advertencias_que_no_son_un_objeto_bloquean(monkeypatch):
    """Si no se pueden leer, desaparecerían de la pantalla sin más."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = publicada(raiz)
        manifiesto = json.loads(
            (carpeta / config.ARCHIVO_MANIFIESTO).read_text(encoding="utf-8"))
        manifiesto["advertencias"] = ["pedidos_sin_pago"]
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_al_leer(raiz, monkeypatch)

    assert "advertencias" in mensaje


# ---------------------------------------------------------------------------
# 3. La generación queda fijada durante la sesión
# ---------------------------------------------------------------------------

def test_la_generacion_fijada_manda_sobre_el_selector(monkeypatch):
    """Cambiar un filtro no puede cambiar además de generación.

    Streamlit vuelve a ejecutar la página entera en cada interacción, así que
    sin fijarla el segundo cálculo saldría de otros datos.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz, "ejecucion-001")
        publicada(raiz, "ejecucion-002")      # activa la segunda

        origen = origen_de(raiz, monkeypatch, fijada="ejecucion-001")

    assert origen.generacion == "ejecucion-001"
    assert origen.nueva_disponible == "ejecucion-002"
    assert origen.identidad == "generacion:ejecucion-001"


def test_sin_nada_fijado_se_lee_la_activa(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz, "ejecucion-001")
        publicada(raiz, "ejecucion-002")

        origen = origen_de(raiz, monkeypatch)

    assert origen.generacion == "ejecucion-002"
    assert origen.nueva_disponible == ""


def test_si_la_fijada_ya_no_esta_se_pasa_a_la_activa(monkeypatch):
    """El ETL puede retirar una generación vieja; eso no deja a nadie colgado."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz, "ejecucion-002")

        origen = origen_de(raiz, monkeypatch, fijada="ejecucion-retirada")

    assert origen.generacion == "ejecucion-002"
    assert origen.nueva_disponible == ""


def test_la_pantalla_sigue_con_su_generacion_y_ofrece_la_nueva(monkeypatch):
    """La sesión no cambia de datos por su cuenta: lo dice y lo ofrece."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz, "ejecucion-001")
        monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(raiz))

        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
        prueba.run()
        assert "ejecucion-001" in textos(prueba)

        publicada(raiz, "ejecucion-002")      # el ETL activa otra
        prueba.run()
        anuncio = textos(prueba)

        # Y cuando se pide, se pasa a ella.
        prueba.button[0].click().run()
        despues = textos(prueba)

    assert not prueba.exception
    assert "ha activado otra generación" in anuncio
    assert "ejecucion-002" in anuncio
    assert "generación: **ejecucion-001**" in anuncio    # sigue en la suya
    assert "generación: **ejecucion-002**" in despues    # y después, en la nueva


# ---------------------------------------------------------------------------
# 4. El dinero se guarda en Decimal
# ---------------------------------------------------------------------------

def test_los_importes_se_leen_como_decimal():
    """Lo que pide `queries/README.md` y exige T06: sin pasar por float."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = pathlib.Path(temporal)
        ayudas.escribir_ejemplos_t01(carpeta)
        tres = tablas.leer_todas(carpeta)

    for clave, columnas in (("articulos", ("precio", "flete")),
                            ("pagos", ("importe",))):
        for columna in columnas:
            valores = tres[clave][columna]
            assert all(isinstance(valor, Decimal) for valor in valores), (
                "{}.{} no son Decimal".format(clave, columna))


def test_un_cero_con_signo_bloquea():
    """T06 lo bloquea; aceptarlo aquí sería taparle un error al origen."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = pathlib.Path(temporal)
        ayudas.escribir_ejemplos_t01(carpeta)
        ruta = carpeta / config.ARCHIVOS["pagos"]
        filas = [linea.split(",")
                 for linea in ruta.read_text(encoding="utf-8").splitlines()]
        donde = filas[0].index(config.PAGOS["importe"])
        filas[1][donde] = "-0.00"
        lineas = [",".join(fila) for fila in filas]
        ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")

        with pytest.raises(tablas.SalidaInvalida) as fallo:
            tablas.leer_todas(carpeta)

    assert "cero con signo" in str(fallo.value)
    assert "-0.00" in str(fallo.value)


def test_la_suma_exacta_no_pasa_por_float():
    """Con Decimal no hay redondeo intermedio que razonar."""
    valores = [Decimal("0.10"), Decimal("0.20")]
    assert metrics.suma_exacta(valores) == Decimal("0.30")
    # Y sigue aceptando lo que no venga del lector, sin arrastrar el error de
    # representación de la coma flotante.
    assert metrics.suma_exacta([0.1, 0.2]) == Decimal("0.30")
    assert metrics.suma_exacta(pd.Series([], dtype="object")) == Decimal("0.00")


def test_la_tabla_completa_escribe_el_importe_con_dos_decimales(monkeypatch):
    """Un 150.0 donde el contrato pide 150.00 es un importe mal escrito."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz)
        monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(raiz))

        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
        prueba.run()

        assert not prueba.exception
        tabla = prueba.dataframe[0].value
        columna = [nombre for nombre in tabla.columns
                   if config.MONEDA in nombre][0]
        importes = list(tabla[columna])

    assert importes, "la tabla completa no tiene filas"
    assert all(isinstance(valor, str) and valor.count(".") == 1
               and len(valor.split(".")[1]) == 2 for valor in importes), (
        "importes sin dos decimales: {}".format(importes))


# ---------------------------------------------------------------------------
# 5. La documentación decía cosas que las pruebas no hacían
# ---------------------------------------------------------------------------

def test_alternar_vendedores_y_categorias_sin_seleccion(monkeypatch):
    """El paso 6 de la verificación: alternar la dimensión sin pedidos.

    Estaba escrito como comprobado y ninguna prueba movía el selector. Ahora
    se mueve: las dos dimensiones tienen que aguantar la selección vacía sin
    excepción y sin inventarse un cero donde no hay dato.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz)
        monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(raiz))

        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
        prueba.run()

        # Sin ningún estado seleccionado no hay pedidos en la selección.
        prueba.multiselect[0].set_value([]).run()
        assert not prueba.exception
        vendedores = textos(prueba)

        prueba.radio[0].set_value("categorias").run()
        assert not prueba.exception
        categorias = textos(prueba)

        # Y de vuelta, que es el otro sentido del paso.
        prueba.radio[0].set_value("vendedores").run()
        assert not prueba.exception

    for pantalla_vista in (vendedores, categorias):
        assert config.ETIQUETA_SIN_DATOS in pantalla_vista
    assert "Sin datos en la selección" in categorias


# ---------------------------------------------------------------------------
# Menores
# ---------------------------------------------------------------------------

def test_un_selector_que_es_una_carpeta_bloquea(monkeypatch):
    """`is_file()` decía «no hay selector» y se pasaba a las fixtures."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz)
        selector = raiz / config.ARCHIVO_SELECTOR
        selector.unlink()
        selector.mkdir()

        mensaje = error_al_leer(raiz, monkeypatch)

    assert config.ARCHIVO_SELECTOR in mensaje
    assert "archivo normal" in mensaje


def test_un_selector_con_claves_de_mas_bloquea(monkeypatch):
    """T06 exige exactamente `{'generacion'}`; el lector, lo mismo.

    Un campo de más en el selector significaría algo para quien lo escribió, y
    este lector lo estaría ignorando.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz, "ejecucion-001")
        (raiz / config.ARCHIVO_SELECTOR).write_text(
            json.dumps({"generacion": "ejecucion-001", "modo": "pruebas"}),
            encoding="utf-8")

        mensaje = error_al_leer(raiz, monkeypatch)

    assert "una única clave" in mensaje
    assert "modo" in mensaje


def test_sin_revision_de_git_la_trazabilidad_sigue_diciendo_algo(monkeypatch):
    """El ETL en un contenedor sin `.git` publica `revision: null`.

    Antes desaparecía la fila entera del código, y con ella la única pista de
    qué versión del ETL generó los datos: los hashes de sus archivos.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz, codigo={"revision": None, "cambios_locales": None,
                                "archivos_sha256": {"store.py": "c" * 64}})
        monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(raiz))

        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
        prueba.run()
        escrito = textos(prueba)

    assert not prueba.exception
    assert "Código del ETL" in escrito
    assert "sin revisión de Git" in escrito
    assert "1 archivo(s) con hash" in escrito


def test_la_fecha_de_la_generacion_se_marca_como_utc(monkeypatch):
    """T06 la escribe en UTC; sin decirlo, la frescura del dato se lee mal."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        publicada(raiz, fecha="2026-12-07T09:00:00+00:00")
        monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(raiz))

        prueba = pantalla.AppTest.from_file(str(APP), default_timeout=60)
        prueba.run()
        escrito = textos(prueba)

    assert not prueba.exception
    assert "07/12/2026 09:00 UTC" in escrito
