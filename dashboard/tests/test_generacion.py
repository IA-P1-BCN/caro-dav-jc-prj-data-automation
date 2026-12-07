"""Pruebas del protocolo de publicación de T06 visto desde el lector - #8.

Lo que se comprueba aquí es la mitad del acuerdo que le toca al dashboard
(`docs/development.md#publicacion-csv`):

  - el selector `actual.json` se lee una vez y lo que dice se fija;
  - los tres CSV salen de `generaciones/<id>/`, nunca de CSV sueltos puestos
    en su lugar;
  - el manifiesto de esa carpeta identifica la generación y permite
    comprobar que los archivos son los que el ETL validó;
  - cada situación que impide mostrar cifras tiene su propio mensaje: no hay
    selector todavía, el selector no se entiende, la carpeta está a medias.

Las reglas del contrato de datos (claves, tipos, importes) se prueban en
`test_salida.py`, y los indicadores en `test_metrics.py`.

Solo pandas y las fixtures. Nada de Streamlit ni de MySQL.
"""

from __future__ import annotations

import json
import pathlib
import tempfile
from decimal import Decimal

import ayudas
import config
import metrics
import tablas


def cifras_de(salida) -> dict:
    """Lo mismo que calcula la pantalla sin filtros, para comparar."""
    pedidos = metrics.filtrar_pedidos(salida["tablas"]["pedidos"])
    pagos = metrics.restringir_por_pedidos(salida["tablas"]["pagos"], pedidos)
    return {
        "pedidos": metrics.n_pedidos(pedidos),
        "personas": metrics.n_personas(pedidos),
        "importe": metrics.importe_pagos(pagos),
    }


def leer(origen) -> dict:
    return tablas.leer_salida(origen.directorio, origen.modo)


def error_de(raiz, monkeypatch, tipo=tablas.SalidaNoDisponible) -> str:
    """Selecciona el origen esperando que falle, y devuelve el mensaje."""
    monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
    monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)
    try:
        origen = tablas.seleccionar_origen()
        leer(origen)
    except tipo as error:
        return str(error)
    raise AssertionError("tendría que haber fallado con {}".format(
        tipo.__name__))


# ---------------------------------------------------------------------------
# Todavía no hay nada que mostrar
# ---------------------------------------------------------------------------

def test_sin_selector_se_dice_que_no_hay_datos_validos(monkeypatch):
    """Sin generación activa se ve la demostración, con el literal acordado.

    Las dos cosas a la vez: la interfaz se puede revisar antes de que el ETL
    publique (criterio de T07) y el aviso empieza diciendo que no hay datos
    válidos (acuerdo con T06), de modo que nadie tome esas cifras por Olist.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        raiz.mkdir()
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)

        origen = tablas.seleccionar_origen()

    assert origen.es_demo
    assert origen.aviso.startswith("**No hay datos válidos disponibles.")
    assert config.ARCHIVO_SELECTOR in origen.aviso
    assert "fixtures ficticias" in origen.aviso


def test_una_generacion_preparada_sin_activar_no_es_una_salida(monkeypatch):
    """Una carpeta preparada no es una generación activa.

    T06 prepara los archivos y solo al final sustituye el selector. Entre las
    dos cosas hay una carpeta completa que **no** se puede usar: el ETL
    todavía no ha dicho que la validó. Y el aviso lo explica, porque ver
    carpetas llenas y ninguna cifra despista.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001", activar=False)
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)

        origen = tablas.seleccionar_origen()

    assert origen.es_demo
    assert "No hay datos válidos disponibles" in origen.aviso
    assert "ninguna está activada" in origen.aviso


def test_con_la_carpeta_configurada_y_sin_selector_no_se_muestran_cifras(
        monkeypatch):
    """Quien fija la variable espera datos reales, no una demostración."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001", activar=False)
        monkeypatch.setenv(config.VARIABLE_ENTORNO_DATOS, str(raiz))

        try:
            tablas.seleccionar_origen()
        except tablas.SalidaNoDisponible as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber fallado")

    assert "No hay datos válidos disponibles" in mensaje
    assert config.VARIABLE_ENTORNO_DATOS in mensaje


# ---------------------------------------------------------------------------
# El selector
# ---------------------------------------------------------------------------

def test_leer_el_selector_sin_selector_explica_que_falta():
    """La función que lee el selector, por separado del resto.

    `seleccionar_origen` comprueba antes si el archivo existe, así que este
    camino no se recorre desde la pantalla. Se prueba igual porque es el
    mensaje acordado con T06, y porque cualquiera que llame a `leer_selector`
    —un script de verificación, por ejemplo— depende de él.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal)

        try:
            tablas.leer_selector(raiz)
        except tablas.SalidaNoDisponible as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber fallado")

    assert mensaje.startswith("No hay datos válidos disponibles")
    assert config.ARCHIVO_SELECTOR in mensaje

def test_un_selector_ilegible_no_cae_en_los_csv_sueltos(monkeypatch):
    """Con selector roto y CSV sueltos al lado, no se leen los sueltos.

    Es la regla de T06: «No SHALL buscar CSV sueltos como sustitución
    silenciosa». Esos CSV podrían ser de otra ejecución, y nadie lo notaría.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")
        ayudas.copiar_fixtures(raiz)          # CSV sueltos en la raíz
        (raiz / config.ARCHIVO_SELECTOR).write_text("{roto",
                                                    encoding="utf-8")

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "no se puede leer" in mensaje
    assert "sueltos" in mensaje


def test_un_selector_con_ruta_no_sale_de_su_carpeta(monkeypatch):
    """`../..` no es un identificador, y no se usa para construir una ruta."""
    casos = ["../..", "/etc", "Ejecucion-001", "", "a" * 200]
    for identificador in casos:
        with tempfile.TemporaryDirectory() as temporal:
            raiz = pathlib.Path(temporal) / "output"
            ayudas.publicar_generacion(raiz, "ejecucion-001")
            (raiz / config.ARCHIVO_SELECTOR).write_text(
                json.dumps({"generacion": identificador}), encoding="utf-8")

            mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

        assert "no nombra una generación válida" in mensaje, identificador


def test_un_selector_sin_la_clave_acordada_es_un_error(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")
        (raiz / config.ARCHIVO_SELECTOR).write_text(
            json.dumps({"carpeta": "ejecucion-001"}), encoding="utf-8")

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "`generacion`" in mensaje


def test_un_selector_que_senala_una_carpeta_que_no_existe(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")
        ayudas.activar_generacion(raiz, "ejecucion-002")

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "ejecucion-002" in mensaje
    assert "no es una carpeta" in mensaje


# ---------------------------------------------------------------------------
# El manifiesto
# ---------------------------------------------------------------------------

def test_una_generacion_sin_manifiesto_no_se_lee(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        (carpeta / config.ARCHIVO_MANIFIESTO).unlink()

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert config.ARCHIVO_MANIFIESTO in mensaje
    assert "no se muestran cifras" in mensaje


def test_un_manifiesto_de_otra_version_no_se_interpreta(monkeypatch):
    """Un campo con el mismo nombre puede significar otra cosa."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        ayudas.refrescar_manifiesto(carpeta, "ejecucion-001", version=99)

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "versión 99" in mensaje
    assert "T06" in mensaje


def test_un_manifiesto_de_otra_ejecucion_no_se_lee(monkeypatch):
    """Si el manifiesto dice otra ejecución, no se sabe qué se está leyendo."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        ayudas.refrescar_manifiesto(carpeta, "ejecucion-001",
                                    id_ejecucion="ejecucion-000")

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "ejecucion-000" in mensaje


def test_un_manifiesto_con_dos_archivos_no_es_una_generacion(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        manifiesto = ayudas.manifiesto_de(carpeta, "ejecucion-001")
        manifiesto["archivos"].pop(config.ARCHIVOS["pagos"])
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "los tres archivos" in mensaje


# ---------------------------------------------------------------------------
# Integridad: lo que impide mostrar una mezcla
# ---------------------------------------------------------------------------

def test_una_generacion_a_medio_escribir_no_se_lee(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        (carpeta / config.ARCHIVOS["pagos"]).unlink()

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert config.ARCHIVOS["pagos"] in mensaje
    assert "a medio escribir" in mensaje


def test_un_csv_cambiado_despues_de_publicar_no_coincide_con_su_hash(
        monkeypatch):
    """El caso que de verdad importa: leer durante una actualización.

    Si alguien reescribe un CSV de una generación ya publicada —o si una copia
    se interrumpe a mitad—, el archivo deja de dar el hash que el ETL registró
    al validarlo. Lo que se leería no es ninguna ejecución completa, así que
    no se muestran cifras.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        ayudas.reescribir_conservando_tamano_y_fecha(
            carpeta / config.ARCHIVOS["pagos"],
            b"credit_card,1,100.00", b"credit_card,1,101.00")

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert config.ARCHIVOS["pagos"] in mensaje
    assert "no coincide con el manifiesto" in mensaje


def test_importes_que_no_cuadran_con_el_manifiesto_bloquean(monkeypatch):
    """Conciliación con lo que T06 validó contra el origen.

    El hash dice que el archivo es el bueno; esto dice que **leerlo** da las
    mismas cifras. Si el dashboard se dejara filas o interpretara mal un
    importe, el hash seguiría coincidiendo y nadie se enteraría.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        manifiesto = ayudas.manifiesto_de(carpeta, "ejecucion-001")
        manifiesto["totales_brl"]["pagos.payment_value"] = "1500.00"
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "importe_distinto_pagos.payment_value" in mensaje


def test_filas_que_no_cuadran_con_el_manifiesto_bloquean(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        manifiesto = ayudas.manifiesto_de(carpeta, "ejecucion-001")
        manifiesto["archivos"][config.ARCHIVOS["pedidos"]]["filas"] = 99
        ayudas.escribir_manifiesto(carpeta, **manifiesto)

        mensaje = error_de(raiz, monkeypatch, tablas.SalidaInvalida)

    assert "filas_distintas_pedidos" in mensaje


# ---------------------------------------------------------------------------
# Una generación que sí se puede usar
# ---------------------------------------------------------------------------

def test_una_generacion_valida_se_lee_entera(monkeypatch):
    """Las cifras de las fixtures, calculadas a mano: 10 / 8 / 1.463,00."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)

        origen = tablas.seleccionar_origen()
        salida = leer(origen)

    assert origen.es_publicada
    assert origen.generacion == "ejecucion-001"
    assert origen.identidad == "generacion:ejecucion-001"
    assert cifras_de(salida) == {"pedidos": 10, "personas": 8,
                                 "importe": Decimal("1463.00")}
    assert salida["fecha_datos"] == "2026-12-07T09:00:00+00:00"
    assert salida["manifiesto"]["contrato"]["version"] == 1


def test_las_advertencias_del_etl_se_muestran_junto_a_las_propias(monkeypatch):
    """Las del manifiesto y las que calcula el dashboard, en la misma lista."""
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        carpeta = ayudas.publicar_generacion(raiz, "ejecucion-001")
        ayudas.refrescar_manifiesto(
            carpeta, "ejecucion-001",
            advertencias={"pedidos_sin_pago": 1, "articulos_sin_categoria": 1})
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)

        salida = leer(tablas.seleccionar_origen())

    assert salida["advertencias"] == {"pedidos_sin_pago": 1,
                                      "articulos_sin_categoria": 1}
    # Y todas tienen una frase que leer en pantalla.
    for nombre in salida["advertencias"]:
        assert nombre in config.ETIQUETAS_ADVERTENCIAS


def test_el_selector_se_lee_una_vez_y_la_lectura_no_cambia_de_generacion(
        monkeypatch):
    """Si el ETL activa otra generación a mitad, se termina con la elegida.

    Es el escenario del acuerdo: «Si el selector cambia durante la lectura,
    termina usando el conjunto que eligió al principio».
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)

        elegida = tablas.seleccionar_origen()

        # El ETL publica y activa otra generación, con dos pedidos menos.
        segunda = ayudas.publicar_generacion(raiz, "ejecucion-002")
        for nombre in config.ARCHIVOS.values():
            ayudas.quitar_filas(segunda / nombre, ["O09", "O10"])
        ayudas.refrescar_manifiesto(segunda, "ejecucion-002")

        # La lectura en curso usa la que eligió, no la nueva.
        salida = leer(elegida)
        assert cifras_de(salida) == {"pedidos": 10, "personas": 8,
                                     "importe": Decimal("1463.00")}

        # Y una carga nueva ya ve la nueva, con sus propias cifras.
        nueva = tablas.seleccionar_origen()
        assert nueva.generacion == "ejecucion-002"
        assert cifras_de(leer(nueva)) == {"pedidos": 8, "personas": 6,
                                          "importe": Decimal("1265.00")}
        assert nueva.identidad != elegida.identidad


def test_dos_generaciones_del_mismo_contenido_tienen_identidades_distintas(
        monkeypatch):
    """La identidad es el nombre de la ejecución, no el contenido.

    El contrato lo dice al revés y las dos cosas conviven: repetir con el
    mismo origen conserva el contenido de negocio, y el identificador y la
    fecha de ejecución pueden cambiar. Lo segundo es lo que la caché usa.
    """
    with tempfile.TemporaryDirectory() as temporal:
        raiz = pathlib.Path(temporal) / "output"
        ayudas.publicar_generacion(raiz, "ejecucion-001")
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", raiz)
        primera = tablas.seleccionar_origen()

        ayudas.publicar_generacion(raiz, "ejecucion-002")
        segunda = tablas.seleccionar_origen()

        assert primera.identidad != segunda.identidad
        assert cifras_de(leer(primera)) == cifras_de(leer(segunda))
