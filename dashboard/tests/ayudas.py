"""Utilidades compartidas por las pruebas. No forma parte del dashboard."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import config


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
    """Deja un manifiesto en la carpeta, como lo haría el ETL al terminar."""
    (Path(carpeta) / config.ARCHIVO_MANIFIESTO).write_text(
        json.dumps(campos, ensure_ascii=False), encoding="utf-8")


def envejecer(ruta, segundos: float = 1.1) -> None:
    """Cambia la fecha de modificación de un archivo.

    La huella usa segundos enteros, así que dos escrituras en el mismo
    segundo no se distinguirían.
    """
    time.sleep(segundos)
    os.utime(Path(ruta), None)
