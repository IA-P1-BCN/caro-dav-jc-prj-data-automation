"""Utilidades compartidas por las pruebas. No forma parte del dashboard."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import time
from decimal import Decimal
from pathlib import Path

import config

# Los ejemplos de aceptación de T01: seis pedidos ficticios con los valores de
# los cinco indicadores calculados a mano en la propia especificación. Son la
# referencia independiente del dashboard; no se tocan desde aquí.
RUTA_EJEMPLOS_T01 = (Path(__file__).resolve().parents[2]
                     / "docs" / "verification" / "t01_examples.json")


def ejemplos_t01() -> dict:
    """Lee los ejemplos de T01 tal cual, sin interpretarlos."""
    return json.loads(RUTA_EJEMPLOS_T01.read_text(encoding="utf-8"))


def escribir_ejemplos_t01(carpeta) -> Path:
    """Escribe los ejemplos de T01 en los tres CSV del contrato.

    El formato es el que fija T01: cabecera con los nombres de columna del
    contrato, nulos como campo vacío, fechas `YYYY-MM-DD HH:MM:SS`, dinero con
    dos decimales y punto. Así el dashboard los lee por el mismo camino que
    una salida del ETL, y sus cifras se pueden comparar con las que T01 dio
    por buenas.
    """
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    datos = ejemplos_t01()

    def escribir(nombre, cabecera, filas):
        ruta = carpeta / config.ARCHIVOS[nombre]
        with ruta.open("w", encoding="utf-8", newline="") as archivo:
            escritor = csv.writer(archivo, lineterminator="\n")
            escritor.writerow(cabecera)
            escritor.writerows(filas)

    escribir("pedidos", list(config.PEDIDOS.values()),
             [[fila["id"], fila["person"], fila["state"], config.POBLACION,
               fila["purchase"], fila["actual"] or "",
               fila["estimated"] or ""] for fila in datos["orders"]])
    escribir("articulos", list(config.ARTICULOS.values()),
             [[fila["order"], fila["item"], fila["product"], fila["seller"],
               fila["category"] or "", fila["english"] or "",
               fila["price"], fila["freight"]] for fila in datos["items"]])
    escribir("pagos", list(config.PAGOS.values()),
             [[fila["order"], fila["sequence"], "credit_card",
               fila["installments"], fila["value"]]
              for fila in datos["payments"]])
    return carpeta


def copiar_fixtures(destino) -> Path:
    """Copia las fixtures a una carpeta temporal.

    Hace falta para poder estropearlas —duplicar una clave, vaciar un
    campo— sin tocar las del repositorio.
    """
    carpeta = Path(destino)
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre in config.ARCHIVOS.values():
        origen = config.DIRECTORIO_FIXTURES / nombre
        (carpeta / nombre).write_text(origen.read_text(encoding="utf-8"),
                                      encoding="utf-8")
    return carpeta


def duplicar_primera_fila(ruta) -> None:
    """Repite la primera fila de datos de un CSV, dejando la cabecera."""
    archivo = Path(ruta)
    lineas = archivo.read_text(encoding="utf-8").splitlines(True)
    archivo.write_text("".join(lineas) + lineas[1], encoding="utf-8")


def quitar_filas(ruta, prefijos) -> None:
    """Borra las filas cuyo primer campo empieza por alguno de los prefijos."""
    archivo = Path(ruta)
    lineas = archivo.read_text(encoding="utf-8").splitlines(True)
    cabecera, filas = lineas[0], lineas[1:]
    filas = [f for f in filas
             if not any(f.startswith(p + ",") for p in prefijos)]
    archivo.write_text(cabecera + "".join(filas), encoding="utf-8")


def reescribir_conservando_tamano_y_fecha(ruta, viejo: bytes,
                                          nuevo: bytes) -> None:
    """Cambia un valor por otro igual de largo sin alterar tamaño ni fecha.

    Imita lo que pasa cuando el ETL reescribe un CSV dentro del mismo
    segundo: ni el tamaño ni la fecha truncada a segundos se mueven.
    """
    archivo = Path(ruta)
    antes = archivo.stat()
    datos = archivo.read_bytes()
    cambiados = datos.replace(viejo, nuevo)
    if len(cambiados) != len(datos):
        raise ValueError("el reemplazo tiene que medir lo mismo")
    if cambiados == datos:
        raise ValueError("no se encontró {!r}".format(viejo))
    archivo.write_bytes(cambiados)
    os.utime(archivo, (antes.st_atime, antes.st_mtime))


def escribir_manifiesto(carpeta, **campos) -> None:
    """Deja un manifiesto tal cual, sin completarlo.

    Para los casos en los que el manifiesto tiene que estar mal a propósito.
    Para uno correcto, `publicar_generacion`.
    """
    (Path(carpeta) / config.ARCHIVO_MANIFIESTO).write_text(
        json.dumps(campos, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------
# Publicación: imita lo que escribe `etl/publication/store.py` (T06)
#
# Los campos son los del manifiesto real, leídos de ese módulo: `version`,
# `id_ejecucion`, `fecha`, `advertencias`, `archivos` (con `sha256`, `filas` y
# `bytes`), `totales_brl`, `contrato`, `codigo` y `origen`. Las pruebas que
# usan el publicador de verdad están en `test_publicacion_t06.py`; estas
# ayudas sirven para los casos que ese publicador no deja construir, como una
# carpeta a medio escribir.
# ---------------------------------------------------------------------------

def _totales(carpeta) -> dict:
    """Suma en céntimos las columnas de dinero de cada CSV."""
    columnas = {"articulos.price": ("articulos", "price"),
                "articulos.freight_value": ("articulos", "freight_value"),
                "pagos.payment_value": ("pagos", "payment_value")}
    totales = {}
    for campo, (clave, columna) in columnas.items():
        filas = _leer(Path(carpeta) / config.ARCHIVOS[clave])
        if not filas:
            totales[campo] = None
            continue
        centimos = sum(int(round(float(fila[columna]) * 100)) for fila in filas)
        totales[campo] = format(Decimal(centimos).scaleb(-2), ".2f")
    return totales


def _leer(ruta) -> list:
    with Path(ruta).open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def _filas(ruta) -> int:
    """Registros CSV, no líneas físicas: un campo entre comillas puede
    contener un salto de línea."""
    contenido = Path(ruta).read_text(encoding="utf-8")
    return max(len(list(csv.reader(io.StringIO(contenido, newline="")))) - 1, 0)


def manifiesto_de(carpeta, identificador, **extra) -> dict:
    """El manifiesto que describe los tres CSV que hay en la carpeta."""
    archivos = {}
    for nombre in config.ARCHIVOS.values():
        ruta = Path(carpeta) / nombre
        contenido = ruta.read_bytes()
        archivos[nombre] = {
            "sha256": hashlib.sha256(contenido).hexdigest(),
            "filas": _filas(ruta),
            "bytes": len(contenido),
        }
    manifiesto = {
        "version": config.VERSION_MANIFIESTO,
        "id_ejecucion": identificador,
        "fecha": "2026-12-07T09:00:00+00:00",
        "advertencias": {},
        "archivos": archivos,
        "totales_brl": _totales(carpeta),
        "contrato": {"version": 1, "sha256": "a" * 64},
        "codigo": {"revision": "b" * 40, "cambios_locales": False,
                   "archivos_sha256": {}},
        "origen": {"tipo": "sintetico", "hashes": {},
                   "snapshot": {"protocol": "prueba de dashboard"},
                   "recuentos": {clave: _filas(Path(carpeta) / nombre)
                                 for clave, nombre in config.ARCHIVOS.items()},
                   "totales_brl": _totales(carpeta), "referencias_rotas": 0},
    }
    manifiesto.update(extra)
    return manifiesto


def publicar_generacion(raiz, identificador="ejecucion-001", *,
                        activar=True, **extra) -> Path:
    """Copia las fixtures a `generaciones/<id>/` y activa el selector.

    Devuelve la carpeta de la generación. Con `activar=False` la deja
    preparada sin tocar `actual.json`, que es el estado de una publicación
    que no llegó a terminar.
    """
    raiz = Path(raiz)
    carpeta = raiz / config.DIRECTORIO_GENERACIONES / identificador
    copiar_fixtures(carpeta)
    escribir_manifiesto(carpeta, **manifiesto_de(carpeta, identificador,
                                                 **extra))
    if activar:
        activar_generacion(raiz, identificador)
    return carpeta


def activar_generacion(raiz, identificador) -> None:
    """Escribe el selector, como hace el publicador al final."""
    (Path(raiz) / config.ARCHIVO_SELECTOR).write_text(
        json.dumps({"generacion": identificador}), encoding="utf-8")


def refrescar_manifiesto(carpeta, identificador, **extra) -> None:
    """Vuelve a describir los CSV que hay ahora en la carpeta.

    Se usa tras modificar un CSV a propósito, cuando lo que se quiere probar
    no es el hash sino otra cosa.
    """
    escribir_manifiesto(carpeta, **manifiesto_de(carpeta, identificador,
                                                 **extra))


def envejecer(ruta, segundos: float = 1.1) -> None:
    """Cambia la fecha de modificación de un archivo.

    La huella usa segundos enteros, así que dos escrituras en el mismo
    segundo no se distinguirían.
    """
    time.sleep(segundos)
    os.utime(Path(ruta), None)
