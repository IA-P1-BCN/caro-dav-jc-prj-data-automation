"""Lectura y comprobación de los tres CSV - issue #7 (T07).

Solo pandas. Sin Streamlit a propósito: así los tests de `metrics.py` se
ejecutan sin instalar la interfaz, y la lectura se puede probar por separado
de la caché y del manifiesto, que viven en `data_loader.py`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

import pandas as pd

import config


class SalidaNoDisponible(Exception):
    """No hay una generación de CSV que se pueda leer con el contrato actual."""


class SalidaInvalida(SalidaNoDisponible):
    """La salida existe, pero incumple el contrato de forma que falsea cifras.

    Hereda de `SalidaNoDisponible` para que la pantalla de error que ya existe
    la recoja sin tocar nada: para el usuario, el efecto es el mismo —no hay
    datos que se puedan mostrar—, y el mensaje explica cuál es la diferencia.
    """


MAPAS = {
    "pedidos": config.PEDIDOS,
    "articulos": config.ARTICULOS,
    "pagos": config.PAGOS,
}

# El contrato: «Dinero SHALL ser decimal exacto en BRL con dos decimales y
# sin miles» y «Enteros SHALL escribirse sin parte decimal». Se comprueba el
# texto del CSV, no el número ya convertido: `100.005` convertido a float y
# redondeado daría 100,00 y el dinero desaparecería sin que nadie lo note.
PATRONES = {
    "dinero": re.compile(r"-?[0-9]+(?:\.[0-9]{1,2})?"),
    "entero": re.compile(r"-?[0-9]+"),
}


def _numero_valido(texto: str, tipo: str, ubicacion: str):
    """Convierte un valor numérico del CSV o explica por qué no se puede."""
    if texto == "":
        raise SalidaInvalida(
            "{}: la columna es obligatoria y viene vacía".format(ubicacion))
    if PATRONES[tipo].fullmatch(texto) is None:
        esperado = ("decimal con punto y hasta dos decimales, sin separador "
                    "de miles ni exponente" if tipo == "dinero"
                    else "entero sin parte decimal")
        raise SalidaInvalida(
            "{}: «{}» no cumple el formato del contrato ({}). Redondearlo no "
            "es una correccion.".format(ubicacion, texto[:32], esperado))
    return float(texto) if tipo == "dinero" else int(texto)


def _ubicacion(ruta: Path, posicion: int, columna: str) -> str:
    """Donde está el problema. El registro 1 es la cabecera."""
    return "{}, registro {}, columna {}".format(ruta.name, posicion, columna)


def _comprobar_obligatorias(tabla: pd.DataFrame, clave: str,
                            ruta: Path) -> None:
    """Un campo obligatorio vacío bloquea: es un dato que falta, no un nulo."""
    for columna in config.OBLIGATORIAS[clave]:
        vacias = tabla[columna].astype(str).str.strip() == ""
        if vacias.any():
            posicion = int(vacias.to_numpy().argmax()) + 2
            raise SalidaInvalida(
                "{}: la columna es obligatoria y viene vacía. Tratarla como "
                "un valor más alteraría las cifras sin avisar.".format(
                    _ubicacion(ruta, posicion, columna)))


def _convertir_fechas(tabla: pd.DataFrame, clave: str,
                      ruta: Path) -> pd.DataFrame:
    """Convierte las fechas y bloquea las que no se pueden interpretar.

    El contrato: «Una fecha no vacía pero imposible de interpretar SHALL
    bloquear publicación». Sin esta comprobación, un texto que no es una
    fecha quedaba como nulo y se mezclaba con las ausencias legítimas: una
    fecha de entrega ilegible salía del cálculo de retrasos y el porcentaje
    pasaba de 33,33 % a 25,00 % sin que nada lo dijera.
    """
    for columna in config.FECHAS[clave]:
        texto = tabla[columna].astype(str)
        convertida = pd.to_datetime(texto,
                                    format=config.FORMATO_FECHA_CSV,
                                    errors="coerce")
        ilegibles = convertida.isna() & (texto.str.strip() != "")
        if ilegibles.any():
            posicion = int(ilegibles.to_numpy().argmax()) + 2
            valor = texto.iloc[posicion - 2]
            raise SalidaInvalida(
                "{}: «{}» no es una fecha con el formato del contrato "
                "({}). No se trata como ausente, porque eso cambiaría los "
                "cálculos en silencio.".format(
                    _ubicacion(ruta, posicion, columna), valor[:32],
                    config.FORMATO_FECHA_CSV))
        tabla[columna] = convertida
    return tabla


def _convertir_numeros(tabla: pd.DataFrame, clave: str,
                       ruta: Path) -> pd.DataFrame:
    """Comprueba y convierte las columnas numéricas de una tabla."""
    for columna, (tipo, minimo, admite) in config.NUMEROS[clave].items():
        valores = []
        for posicion, bruto in enumerate(tabla[columna], start=2):
            ubicacion = _ubicacion(ruta, posicion, columna)
            valor = _numero_valido(str(bruto), tipo, ubicacion)
            if valor < minimo or (valor == minimo and not admite):
                raise SalidaInvalida(
                    "{}: {} no cumple la regla del contrato ({} que {}). "
                    "No se corrige ni se descarta.".format(
                        ubicacion, valor,
                        "mayor o igual" if admite else "mayor",
                        minimo))
            valores.append(valor)
        tabla[columna] = valores
    return tabla


def salida_completa(directorio: Path) -> bool:
    return all((directorio / nombre).is_file()
               for nombre in config.ARCHIVOS.values())


def salida_iniciada(directorio: Path) -> bool:
    """Existe al menos uno de los tres archivos.

    Sirve para distinguir «aquí no se ha ejecutado nada» de «hay una
    generación a medio escribir», que no son lo mismo para quien mira.
    """
    return any((directorio / nombre).is_file()
               for nombre in config.ARCHIVOS.values())


def directorio_datos() -> tuple[Path, bool]:
    """Decide qué carpeta leer. Devuelve (directorio, es_demo).

    Orden: la variable de entorno manda; si no está, la salida real del ETL;
    y si no hay nada, las fixtures en modo demostración.

    Una salida **a medias** no se trata como «no hay salida». Si existe
    alguno de los tres archivos es que alguien ejecutó el ETL, y entonces el
    dashboard tiene que decir que está incompleta en vez de pasar a la
    demostración sin avisar: quien la viera creería que esos son sus datos.
    """
    ruta_configurada = os.environ.get(config.VARIABLE_ENTORNO_DATOS)
    if ruta_configurada:
        return Path(ruta_configurada), False
    if salida_completa(config.DIRECTORIO_SALIDA):
        return config.DIRECTORIO_SALIDA, False
    if salida_iniciada(config.DIRECTORIO_SALIDA):
        return config.DIRECTORIO_SALIDA, False
    return config.DIRECTORIO_FIXTURES, True


def leer_tabla(directorio: Path, clave: str) -> pd.DataFrame:
    """Lee un CSV, comprueba las columnas del contrato y las renombra.

    Renombrar aquí es lo que permite que el resto del dashboard use nombres
    estables: si el ETL cambia una columna, se toca `config.py` y nada más.
    """
    mapa = MAPAS[clave]
    ruta = Path(directorio) / config.ARCHIVOS[clave]

    if not ruta.is_file():
        raise SalidaNoDisponible("Falta {} en {}.".format(ruta.name,
                                                          directorio))
    try:
        # Todo como texto y sin interpretar nulos: así el nulo del contrato
        # (campo vacío) se conserva tal cual, los identificadores no se
        # convierten a número, y los importes se pueden comprobar antes de
        # convertirlos.
        bruto = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    except Exception as error:  # vacío, corrupto, codificación inesperada
        raise SalidaNoDisponible(
            "No se pudo leer {}: {}".format(ruta.name, error)) from error

    ausentes = [externo for externo in mapa.values()
                if externo not in bruto.columns]
    if ausentes:
        raise SalidaNoDisponible(
            "{}: faltan las columnas {}.\n"
            "El archivo trae: {}.\n"
            "Si el ETL las llama de otra forma, se ajusta la correspondencia "
            "en dashboard/config.py y no hace falta tocar nada más."
            .format(ruta.name, ausentes, list(bruto.columns)))

    inverso = {externo: interno for interno, externo in mapa.items()}
    tabla = bruto.rename(columns=inverso)[list(mapa.keys())]

    _comprobar_obligatorias(tabla, clave, ruta)
    tabla = _convertir_fechas(tabla, clave, ruta)
    return _convertir_numeros(tabla, clave, ruta)


def leer_todas(directorio: Path) -> dict[str, pd.DataFrame]:
    return {clave: leer_tabla(directorio, clave) for clave in config.ARCHIVOS}


def revisar_salida(tablas: dict[str, pd.DataFrame]) -> tuple[dict, dict]:
    """Comprueba la salida y devuelve (bloqueos, advertencias).

    La diferencia no es de severidad, es de consecuencia:

      - **Bloqueo**: el problema falsea las cifras. Una clave duplicada hace
        que un pedido se cuente dos veces; un pago sin pedido suma un importe
        que no pertenece a la selección; una fecha de compra ilegible saca al
        pedido de todos los filtros sin que nadie lo note. En esos casos el
        dashboard no muestra nada, porque su propio criterio de aceptación
        prohíbe «métricas falsas».
      - **Advertencia**: el problema se puede contar y enseñar sin que las
        cifras mientan. Un estado distinto de `delivered` ensancha la
        población, y el banner lo dice; unas cuotas a cero el contrato pide
        advertirlas, nada más.

    Nada se corrige ni se borra aquí: eso es del ETL (issue #6).
    """
    bloqueos: dict[str, int] = {}
    avisos: dict[str, int] = {}

    for clave, tabla in tablas.items():
        duplicadas = int(tabla.duplicated(subset=config.CLAVES[clave]).sum())
        if duplicadas:
            bloqueos["claves_duplicadas_" + clave] = duplicadas

    pedidos = set(tablas["pedidos"]["pedido"])
    for clave in ("articulos", "pagos"):
        huerfanos = int((~tablas[clave]["pedido"].isin(pedidos)).sum())
        if huerfanos:
            bloqueos[clave + "_sin_pedido"] = huerfanos

    # `order_purchase_timestamp` es obligatoria y es la referencia de todos
    # los filtros: sin ella el pedido desaparece de cualquier selección.
    ilegibles = int(tablas["pedidos"]["fecha_compra"].isna().sum())
    if ilegibles:
        bloqueos["pedidos_sin_fecha_compra"] = ilegibles

    # «Cada pedido entregado SHALL tener al menos un artículo; su ausencia
    # bloquea publicación en esta versión».
    con_articulos = set(tablas["articulos"]["pedido"])
    sin_articulos = sum(1 for pedido in pedidos if pedido not in con_articulos)
    if sin_articulos:
        bloqueos["pedidos_sin_articulos"] = sin_articulos

    # El contrato: «La población inicial de las tres salidas SHALL contener
    # exclusivamente pedidos `delivered`». Bloquea, no avisa: el indicador se
    # llama «Pedidos entregados», así que contar uno enviado hace falsa la
    # propia etiqueta. Con nueve entregados y uno enviado decía «10 pedidos
    # entregados», que es exactamente una métrica falsa.
    fuera = int((tablas["pedidos"]["estado_pedido"] != config.POBLACION).sum())
    if fuera:
        bloqueos["pedidos_fuera_de_" + config.POBLACION] = fuera

    # «payment_installments … Mayor o igual que cero; cero se advierte».
    cuotas_cero = int((tablas["pagos"]["cuotas"] == 0).sum())
    if cuotas_cero:
        avisos["pagos_con_cuotas_cero"] = cuotas_cero

    return bloqueos, avisos


# ---------------------------------------------------------------------------
# Identidad de la generación: de aquí salen la caché y la fecha de los datos
# ---------------------------------------------------------------------------

def leer_manifiesto(directorio: Path) -> dict | None:
    """Lee el archivo que marca una generación completa, si existe.

    PROVISIONAL. T06 dice «por ejemplo generación identificada con
    manifiesto/puntero activado al final, coordinada con T07/T08»: ni el
    mecanismo ni los campos están acordados. Esta función supone un JSON con
    `id_ejecucion`, `fecha` y `advertencias`. Es una propuesta.
    """
    ruta = Path(directorio) / config.ARCHIVO_MANIFIESTO
    if not ruta.is_file():
        return None
    try:
        contenido = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return None
    return contenido if isinstance(contenido, dict) else None


def _hash_de(ruta: Path) -> str:
    """SHA-256 del contenido de un archivo, por bloques."""
    digest = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def identidad_salida(directorio: Path) -> str:
    """Huella de la generación actual. Si cambia, hay que releer.

    Con manifiesto, es su id de ejecución. Sin manifiesto, el hash del
    contenido de los tres CSV.

    Antes se usaban el tamaño y la fecha de modificación, y eso dejaba un
    hueco que señaló David: cambiar `100.00` por `101.00` no altera el tamaño,
    y si la reescritura cae en el mismo segundo tampoco la fecha, así que la
    huella no cambiaba y la caché seguía sirviendo la cifra vieja. El hash no
    tiene ese hueco.

    Cuesta leer los tres archivos enteros en cada interacción, que con la
    salida real de Olist son unos 25 MB. Es una razón más para que T06
    publique un manifiesto: con él, esta rama ni se ejecuta.

    Devuelve cadena vacía si falta algún archivo.
    """
    carpeta = Path(directorio)
    manifiesto = leer_manifiesto(carpeta)
    if manifiesto and manifiesto.get("id_ejecucion"):
        return "manifiesto:{}".format(manifiesto["id_ejecucion"])

    partes = []
    for nombre in config.ARCHIVOS.values():
        ruta = carpeta / nombre
        if not ruta.is_file():
            return ""
        partes.append(_hash_de(ruta)[:16])
    return "hash:" + "|".join(partes)


def fecha_de_la_salida(directorio: Path, manifiesto: dict | None) -> str:
    """Cuándo se generó la salida que se está leyendo.

    La del manifiesto si la trae; si no, la fecha del archivo de pedidos
    como aproximación.
    """
    if manifiesto and manifiesto.get("fecha"):
        return str(manifiesto["fecha"])
    marca = (Path(directorio) / config.ARCHIVOS["pedidos"]).stat().st_mtime
    return pd.Timestamp(marca, unit="s").strftime("%Y-%m-%d %H:%M")


def leer_salida(directorio: Path) -> dict:
    """Lee y comprueba una generación completa. Solo pandas.

    Devuelve las tres tablas, la fecha de los datos y las advertencias, o
    lanza `SalidaNoDisponible` si no hay nada legible.
    """
    carpeta = Path(directorio)
    if not identidad_salida(carpeta):
        faltan = [nombre for nombre in config.ARCHIVOS.values()
                  if not (carpeta / nombre).is_file()]
        if len(faltan) == len(config.ARCHIVOS):
            raise SalidaNoDisponible(
                "Todavía no hay ninguna salida en {}.\n"
                "Hacen falta estos tres archivos: {}.".format(
                    carpeta, ", ".join(faltan)))
        raise SalidaNoDisponible(
            "La salida de {} está incompleta: falta {}.\n"
            "Puede ser una generación a medio escribir. El dashboard no lee "
            "una salida parcial, porque mezclaría dos ejecuciones.".format(
                carpeta, ", ".join(faltan)))

    tres = leer_todas(carpeta)
    bloqueos, avisos = revisar_salida(tres)
    if bloqueos:
        detalle = "\n".join("  - {}: {}".format(nombre, cuantos)
                            for nombre, cuantos in sorted(bloqueos.items()))
        raise SalidaInvalida(
            "La salida de {} incumple el contrato y no se puede usar:\n{}\n\n"
            "Corregirlo es del ETL. El dashboard no muestra cifras sobre "
            "datos que sabe que están mal: un pedido repetido se contaría dos "
            "veces, y un pago sin pedido sumaría un importe que no pertenece "
            "a la selección.".format(carpeta, detalle))

    manifiesto = leer_manifiesto(carpeta) or {}
    advertencias_etl = manifiesto.get("advertencias")
    if isinstance(advertencias_etl, dict):
        avisos.update(advertencias_etl)

    return {
        "tablas": tres,
        "fecha_datos": fecha_de_la_salida(carpeta, manifiesto),
        "advertencias": avisos,
    }
