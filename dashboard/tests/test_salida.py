"""Pruebas de lectura y validación de una generación - issue #7 (T07).

Lo que se comprueba aquí es cuándo el dashboard puede usar una salida y
cuándo no, y cómo se identifica una generación para que la caché no
perpetúe cifras anteriores.

Solo pandas y las fixtures. Nada de Streamlit ni de MySQL.
"""

from __future__ import annotations

import pathlib
import tempfile
from decimal import Decimal

import ayudas
import config
import metrics
import tablas


# ---------------------------------------------------------------------------
# Bloqueos: la salida existe, pero sus cifras serían falsas
# ---------------------------------------------------------------------------

def test_una_clave_duplicada_bloquea_en_vez_de_reventar():
    """Antes avisaba y después moría al pintar el gráfico de geografía.

    `pagos_por_estado` une pagos con pedidos con `validate="m:1"`, que con un
    `order_id` repetido lanza `MergeError`: la pantalla mostraba un aviso
    amable y acto seguido un traceback. El criterio de aceptación de T07
    prohíbe las dos cosas, métricas falsas y traceback como única
    explicación, así que la salida se bloquea antes de calcular nada.
    """
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ayudas.duplicar_primera_fila(carpeta / config.ARCHIVOS["pedidos"])

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")

    assert "claves_duplicadas_pedidos" in mensaje
    assert "no se puede usar" in mensaje


def test_un_pago_sin_pedido_bloquea():
    """Sumaría un importe que no pertenece a la selección."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        # Se queda el pago de O10 y desaparece su pedido.
        ayudas.quitar_filas(carpeta / config.ARCHIVOS["pedidos"], ["O10"])
        ayudas.quitar_filas(carpeta / config.ARCHIVOS["articulos"], ["O10"])

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            assert "pagos_sin_pedido" in str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")


def test_una_fecha_de_compra_ilegible_bloquea():
    """Sin fecha de compra el pedido se caería de todos los filtros, callado.

    El bloqueo salta al leer, nombrando la columna y el valor, antes de que
    `revisar_salida` llegue a contar nada.
    """
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pedidos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8")
            .replace("2017-01-10 09:15:00", "no es una fecha"),
            encoding="utf-8")

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")

    assert "columna fecha_compra" in mensaje
    assert "no es una fecha" in mensaje


def test_un_bloqueo_nombra_todos_los_problemas():
    """El mensaje lista cada problema con su recuento, no solo el primero."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ayudas.duplicar_primera_fila(carpeta / config.ARCHIVOS["pedidos"])
        ayudas.duplicar_primera_fila(carpeta / config.ARCHIVOS["pagos"])

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")

    assert "claves_duplicadas_pedidos: 1" in mensaje
    assert "claves_duplicadas_pagos: 1" in mensaje


def test_un_importe_invalido_bloquea_y_dice_donde():
    """Cuatro formas de importe inválido, cada una con su motivo.

    Antes, el negativo y los tres decimales se aceptaban en silencio —uno
    restaba del total y el otro hacía desaparecer dinero al redondear— y el
    texto o el campo vacío daban un traceback en pantalla. Lo señaló David
    al revisar.
    """
    casos = {
        "-100.00": "mayor o igual",
        "100.005": "no cumple el formato",
        "cien": "no cumple el formato",
        "": "obligatoria y viene vacía",
    }
    for valor, esperado in casos.items():
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = ayudas.copiar_fixtures(temporal)
            ruta = carpeta / config.ARCHIVOS["pagos"]
            ruta.write_text(
                ruta.read_text(encoding="utf-8")
                .replace("credit_card,1,100.00", "credit_card,1," + valor),
                encoding="utf-8")
            try:
                tablas.leer_salida(carpeta)
            except tablas.SalidaInvalida as error:
                mensaje = str(error)
            else:
                raise AssertionError("no bloqueó con {!r}".format(valor))

        assert "pagos.csv, registro 2, columna importe" in mensaje, valor
        assert esperado in mensaje, valor


def test_un_campo_obligatorio_vacio_bloquea():
    """Cinco columnas que el contrato declara no nulas.

    Un `customer_unique_id` vacío se contaba como una persona más: nueve
    clientes y 11,11 % de repetidores en vez de ocho y 25,00 %. Lo señaló
    David. Las otras cuatro son de la misma clase y pasaban igual de
    calladas: un estado de cliente vacío sería una barra propia en el mapa, y
    un vendedor vacío, una fila propia en la clasificación.
    """
    casos = [
        ("pedidos", "O01,P1,SP,delivered", "O01,,SP,delivered", "persona"),
        ("pedidos", "O01,P1,SP,delivered", "O01,P1,,delivered",
         "estado_cliente"),
        ("pedidos", "O01,P1,SP,delivered", "O01,P1,SP,", "estado_pedido"),
        ("articulos", "PR01,S01,cama", "PR01,,cama", "vendedor"),
        ("pagos", "O01,1,credit_card", "O01,1,", "tipo"),
    ]

    for archivo, viejo, nuevo, columna in casos:
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = ayudas.copiar_fixtures(temporal)
            ruta = carpeta / config.ARCHIVOS[archivo]
            ruta.write_text(
                ruta.read_text(encoding="utf-8").replace(viejo, nuevo),
                encoding="utf-8")
            try:
                tablas.leer_salida(carpeta)
            except tablas.SalidaInvalida as error:
                mensaje = str(error)
            else:
                raise AssertionError("no bloqueó: {}".format(columna))

        assert "columna {}".format(columna) in mensaje, columna
        assert "obligatoria y viene vacía" in mensaje, columna


def test_una_fecha_ilegible_bloquea_y_una_ausente_no():
    """La distinción que faltaba, y que señaló David.

    Las dos cosas tenían el mismo efecto visible: el porcentaje de retrasos
    pasaba de 33,33 % a 25,00 % con dos excluidas. Pero una fecha vacía es un
    nulo que el contrato permite, y un texto que no es una fecha es un dato
    inválido que el contrato manda bloquear.
    """
    entrega_de_o03 = "2017-02-01 20:10:00"

    # Ilegible: bloquea.
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pedidos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8")
            .replace(entrega_de_o03, "no-es-una-fecha"), encoding="utf-8")
        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            assert "columna fecha_entrega" in str(error)
            assert "no es una fecha" in str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")

    # Ausente: se acepta, y el pedido queda fuera del cálculo de retrasos.
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pedidos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8").replace(entrega_de_o03, ""),
            encoding="utf-8")

        salida = tablas.leer_salida(carpeta)

    pedidos = metrics.filtrar_pedidos(salida["tablas"]["pedidos"])
    porcentaje, excluidas = metrics.pct_entregas_tardias(pedidos)
    assert porcentaje == Decimal("25.00")   # dos tardíos de ocho
    assert excluidas == 2                   # O07 y ahora O03


def test_un_precio_de_cero_bloquea():
    """El contrato: «price … Mayor que cero en este contrato inicial»."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["articulos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8")
            .replace("bed_bath_table,100.00", "bed_bath_table,0.00"),
            encoding="utf-8")

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            assert "columna precio" in str(error)
            assert "mayor que 0" in str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")


def test_los_identificadores_se_conservan_como_texto():
    """El contrato: «Identificadores SHALL conservarse como texto».

    En Olist son hashes de 32 caracteres, pero si alguno fuese solo dígitos,
    convertirlo a número perdería los ceros de delante y rompería la unión.
    """
    tres = tablas.leer_todas(config.DIRECTORIO_FIXTURES)

    for tabla, columna in (("pedidos", "pedido"), ("articulos", "producto"),
                           ("pagos", "tipo")):
        assert isinstance(tres[tabla][columna].iloc[0], str), (tabla, columna)


def test_las_fixtures_se_leen_sin_bloqueos_ni_advertencias():
    salida = tablas.leer_salida(config.DIRECTORIO_FIXTURES)

    assert salida["advertencias"] == {}
    assert len(salida["tablas"]["pedidos"]) == 10
    assert salida["fecha_datos"]


def test_un_pedido_no_entregado_bloquea():
    """Nueve entregados y uno enviado no son «10 pedidos entregados»."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pedidos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8")
            .replace("O01,P1,SP,delivered", "O01,P1,SP,shipped"),
            encoding="utf-8")

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaInvalida as error:
            assert "pedidos_fuera_de_delivered: 1" in str(error)
        else:
            raise AssertionError("tendría que haber bloqueado")


def test_una_advertencia_no_bloquea():
    """Unas cuotas a cero se cuentan y se enseñan, pero no bloquean.

    El contrato solo pide advertirlas, y no falsean ninguna cifra: el importe
    no se multiplica por las cuotas.
    """
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pagos"]
        ruta.write_text(
            ruta.read_text(encoding="utf-8")
            .replace("credit_card,1,100.00", "credit_card,0,100.00"),
            encoding="utf-8")

        salida = tablas.leer_salida(carpeta)

    assert salida["advertencias"] == {"pagos_con_cuotas_cero": 1}
    assert len(salida["tablas"]["pagos"]) == 11


# ---------------------------------------------------------------------------
# De qué carpeta se lee
# ---------------------------------------------------------------------------

def test_sin_ninguna_salida_se_usa_la_demostracion(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA",
                            pathlib.Path(temporal) / "output")

        carpeta, es_demo = tablas.directorio_datos()

    assert es_demo
    assert carpeta == config.DIRECTORIO_FIXTURES


def test_una_salida_a_medias_no_cae_en_la_demostracion(monkeypatch):
    """Si existe alguno de los tres archivos, alguien ejecutó el ETL.

    Pasar a la demostración en silencio haría que quien mire crea que esos
    son sus datos. Lo señaló jcxk al revisar la integración con T03.
    """
    with tempfile.TemporaryDirectory() as temporal:
        salida = ayudas.copiar_fixtures(pathlib.Path(temporal) / "output")
        (salida / config.ARCHIVOS["pagos"]).unlink()

        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", salida)

        carpeta, es_demo = tablas.directorio_datos()
        assert not es_demo
        assert carpeta == salida

        try:
            tablas.leer_salida(carpeta)
        except tablas.SalidaNoDisponible as error:
            mensaje = str(error)
        else:
            raise AssertionError("tendría que haber avisado")

    assert "incompleta" in mensaje
    assert config.ARCHIVOS["pagos"] in mensaje


def test_una_salida_completa_se_lee_y_no_es_demostracion(monkeypatch):
    with tempfile.TemporaryDirectory() as temporal:
        salida = ayudas.copiar_fixtures(pathlib.Path(temporal) / "output")
        monkeypatch.delenv(config.VARIABLE_ENTORNO_DATOS, raising=False)
        monkeypatch.setattr(config, "DIRECTORIO_SALIDA", salida)

        carpeta, es_demo = tablas.directorio_datos()
        assert not es_demo
        assert carpeta == salida
        assert len(tablas.leer_salida(carpeta)["tablas"]["pedidos"]) == 10


# ---------------------------------------------------------------------------
# Identidad de la generación
#
# Es lo que hace que la caché de Streamlit no perpetúe cifras anteriores: la
# huella entra como argumento de la función cacheada, así que al cambiar, lo
# guardado se descarta. Lo que se prueba aquí es el mecanismo —que la huella
# cambie cuando debe y solo cuando debe—, no el comportamiento interno de la
# caché de Streamlit, que no se puede ejercitar sin la interfaz.
# ---------------------------------------------------------------------------

def test_una_salida_completa_tiene_huella():
    assert tablas.identidad_salida(config.DIRECTORIO_FIXTURES)


def test_si_falta_un_archivo_la_huella_esta_vacia():
    """La huella vacía es lo que hace que la pantalla diga que no hay datos."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        (carpeta / config.ARCHIVOS["pagos"]).unlink()

        assert tablas.identidad_salida(carpeta) == ""


def test_cambiar_el_contenido_cambia_la_huella():
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        antes = tablas.identidad_salida(carpeta)

        ayudas.quitar_filas(carpeta / config.ARCHIVOS["pagos"], ["O10"])
        despues = tablas.identidad_salida(carpeta)

    assert antes and despues
    assert antes != despues


def test_reescribir_un_csv_identico_no_cambia_la_huella():
    """Y eso es lo correcto, no un descuido.

    El contrato dice que repetir la ejecución con el mismo origen conserva el
    contenido de negocio. Si la huella fuese la fecha del archivo, volver a
    ejecutar el ETL sin cambios obligaría a releer y recalcular todo para
    acabar en las mismas cifras.
    """
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        antes = tablas.identidad_salida(carpeta)

        ayudas.envejecer(carpeta / config.ARCHIVOS["pedidos"])

        assert tablas.identidad_salida(carpeta) == antes


def test_la_huella_detecta_un_cambio_del_mismo_tamano():
    """Un importe cambiado por otro igual de largo, en el mismo segundo.

    Con la huella anterior —tamaño y fecha truncada a segundos— esto no se
    distinguía: la caché habría seguido mostrando 1.463,00 mientras el CSV
    sumaba 1.464,00. Lo señaló David al revisar.
    """
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ruta = carpeta / config.ARCHIVOS["pagos"]

        antes_huella = tablas.identidad_salida(carpeta)
        antes_stat = ruta.stat()

        ayudas.reescribir_conservando_tamano_y_fecha(
            ruta, b"credit_card,1,100.00", b"credit_card,1,101.00")

        # Las dos condiciones que hacían invisible el cambio.
        assert ruta.stat().st_size == antes_stat.st_size
        assert int(ruta.stat().st_mtime) == int(antes_stat.st_mtime)

        despues_huella = tablas.identidad_salida(carpeta)
        salida = tablas.leer_salida(carpeta)

    assert antes_huella != despues_huella
    pedidos = metrics.filtrar_pedidos(salida["tablas"]["pedidos"])
    pagos = metrics.restringir_por_pedidos(salida["tablas"]["pagos"], pedidos)
    assert metrics.importe_pagos(pagos) == Decimal("1464.00")


def test_con_manifiesto_manda_el_id_de_ejecucion():
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ayudas.escribir_manifiesto(carpeta, id_ejecucion="gen-A")

        assert tablas.identidad_salida(carpeta) == "manifiesto:gen-A"

        ayudas.escribir_manifiesto(carpeta, id_ejecucion="gen-B")
        assert tablas.identidad_salida(carpeta) == "manifiesto:gen-B"


def test_un_manifiesto_ilegible_no_rompe_nada():
    """Se cae al hash del contenido en vez de fallar."""
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        (carpeta / config.ARCHIVO_MANIFIESTO).write_text("{roto",
                                                         encoding="utf-8")

        assert tablas.leer_manifiesto(carpeta) is None
        assert tablas.identidad_salida(carpeta).startswith("hash:")


def test_la_fecha_y_las_advertencias_salen_del_manifiesto():
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ayudas.escribir_manifiesto(
            carpeta, id_ejecucion="gen-A", fecha="2026-12-02T09:00:00",
            advertencias={"pedidos_sin_fecha_entrega": 8})

        salida = tablas.leer_salida(carpeta)

    assert salida["fecha_datos"] == "2026-12-02T09:00:00"
    assert salida["advertencias"]["pedidos_sin_fecha_entrega"] == 8


def test_sin_manifiesto_la_fecha_es_la_del_archivo():
    salida = tablas.leer_salida(config.DIRECTORIO_FIXTURES)
    # Formato aproximado del apaño: YYYY-MM-DD HH:MM
    assert len(salida["fecha_datos"]) == 16


# ---------------------------------------------------------------------------
# Segunda generación: el criterio de T07 sobre no perpetuar cifras
#
# Totales calculados a mano:
#   A = las diez fixtures         -> 10 pedidos, 8 personas, 1.463,00
#   B = sin los pedidos O09/O10   ->  8 pedidos, 6 personas, 1.265,00
#     (1.463,00 - 77,00 de O09 - 121,00 de O10)
# ---------------------------------------------------------------------------

def cifras_de(salida) -> dict:
    """Lo mismo que calcula la pantalla, sin filtros."""
    pedidos = metrics.filtrar_pedidos(salida["tablas"]["pedidos"])
    pagos = metrics.restringir_por_pedidos(salida["tablas"]["pagos"], pedidos)
    return {
        "pedidos": metrics.n_pedidos(pedidos),
        "personas": metrics.n_personas(pedidos),
        "importe": metrics.importe_pagos(pagos),
    }


def test_una_segunda_generacion_no_arrastra_las_cifras_anteriores():
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = ayudas.copiar_fixtures(temporal)
        ayudas.escribir_manifiesto(carpeta, id_ejecucion="gen-A",
                                   fecha="2026-12-02T09:00:00")
        primera = tablas.leer_salida(carpeta)
        huella_a = tablas.identidad_salida(carpeta)

        assert cifras_de(primera) == {"pedidos": 10, "personas": 8,
                                      "importe": Decimal("1463.00")}
        assert primera["fecha_datos"] == "2026-12-02T09:00:00"

        # El ETL vuelve a ejecutarse y publica una salida sin dos pedidos.
        for nombre in config.ARCHIVOS.values():
            ayudas.quitar_filas(carpeta / nombre, ["O09", "O10"])
        ayudas.escribir_manifiesto(carpeta, id_ejecucion="gen-B",
                                   fecha="2026-12-02T18:30:00")
        segunda = tablas.leer_salida(carpeta)
        huella_b = tablas.identidad_salida(carpeta)

    assert cifras_de(segunda) == {"pedidos": 8, "personas": 6,
                                  "importe": Decimal("1265.00")}
    assert segunda["fecha_datos"] == "2026-12-02T18:30:00"
    assert huella_a != huella_b
    assert segunda["advertencias"] == {}

    # Y la primera lectura conserva sus propias cifras: no se contaminan.
    assert cifras_de(primera) == {"pedidos": 10, "personas": 8,
                                  "importe": Decimal("1463.00")}
