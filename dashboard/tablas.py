"""Lectura y comprobación de una generación de CSV - issues #7 y #8 (T07/T08).

Solo pandas. Sin Streamlit a propósito: así los tests de `metrics.py` se
ejecutan sin instalar la interfaz, y la lectura se puede probar por separado
de la caché, que vive en `data_loader.py`.

Lo que añade T08 es leer la publicación **real** de T06 (#6) en vez de tres
CSV sueltos, siguiendo el acuerdo de `docs/development.md#publicacion-csv`:

  1. `actual.json` se lee al empezar y la generación que nombre queda
     **fijada para la sesión**. Streamlit vuelve a ejecutar la página en cada
     cambio de filtro, así que fijarla es lo único que impide que mover una
     fecha cambie además de generación sin que nadie lo pida. Si el ETL activa
     otra, la pantalla lo dice y se pasa a ella cuando se pide (lo señaló jcxk
     al revisar T08: antes el texto prometía esto y el código releía el
     selector en cada interacción).
  2. Los tres CSV se leen de `generaciones/<id>/`, la carpeta que nombra el
     selector. No se buscan CSV sueltos como sustituto silencioso.
  3. El manifiesto de esa misma carpeta dice cuántas filas y qué hash tiene
     cada archivo. Se comprueban antes de calcular nada: eso es lo que impide
     mostrar una generación a medio escribir o una mezcla de dos.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import pandas as pd

import config
# La suma en céntimos vive en `metrics`, que solo depende de `config`. Se
# reutiliza para no tener dos implementaciones de la misma regla de dinero.
from metrics import suma_exacta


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
    if tipo != "dinero":
        return int(texto)
    # El importe se guarda en `Decimal`, no en `float`. Lo pide
    # `queries/README.md` -«el importe no pasa por float»- y lo exige T06
    # («expected Decimal; float is not accepted», en
    # `etl/publication/quality.py`). Con dos decimales la suma salia exacta de
    # las dos maneras, pero el texto que se muestra y el CSV que se descarga
    # no: un 150.0 donde el contrato pide 150.00 es un importe mal escrito.
    valor = Decimal(texto)
    if valor.is_signed() and valor == 0:
        raise SalidaInvalida(
            "{}: «{}» es un cero con signo. El ETL lo bloquea con la regla "
            "«mayor o igual que cero» de `etl/publication/quality.py`, asi "
            "que aqui tampoco se acepta: convertirlo a cero sin decirlo "
            "taparia un error de calculo del origen.".format(ubicacion, texto))
    return valor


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


def raiz_de_publicacion() -> Path:
    """Carpeta raíz donde el ETL publica. La variable de entorno manda."""
    configurada = os.environ.get(config.VARIABLE_ENTORNO_DATOS)
    return Path(configurada) if configurada else config.DIRECTORIO_SALIDA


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
# La generación: selector, manifiesto e integridad (protocolo de T06)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Origen:
    """De dónde salen las cifras de esta carga, ya elegido y fijado.

    `identidad` es lo que distingue una generación de otra para la caché:
    mientras no cambie, Streamlit sirve las mismas tablas sin releer.
    """

    directorio: Path
    identidad: str
    modo: str                      # "generacion", "sueltos" o "demo"
    raiz: Path
    generacion: str | None = None
    manifiesto: dict = field(default_factory=dict)
    # Lo que la pantalla tiene que decir sobre este origen. Vacío cuando se
    # está leyendo una generación publicada: ahí no hay nada que advertir.
    aviso: str = ""
    # El ETL ha activado otra generación, y esta sesión sigue con la que
    # eligió. Vacío cuando lo que se lee es la activa.
    nueva_disponible: str = ""

    @property
    def es_demo(self) -> bool:
        return self.modo == "demo"

    @property
    def es_publicada(self) -> bool:
        return self.modo == "generacion"


def leer_manifiesto(directorio: Path) -> dict | None:
    """Lee el manifiesto de una generación, si existe y es un objeto JSON."""
    ruta = Path(directorio) / config.ARCHIVO_MANIFIESTO
    if not ruta.is_file():
        return None
    try:
        contenido = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return None
    return contenido if isinstance(contenido, dict) else None


def sin_generacion_valida(raiz: Path) -> str:
    """El mensaje de que todavía no hay ninguna generación que mostrar.

    El literal «No hay datos válidos disponibles» es el acordado con T06. Se
    usa en los dos sitios donde hace falta: cuando no se puede mostrar nada, y
    en el aviso de los datos de demostración, para que quien mire sepa que lo
    que ve no viene del ETL.
    """
    raiz = Path(raiz)
    preparadas = raiz / config.DIRECTORIO_GENERACIONES
    detalle = ""
    if preparadas.is_dir() and any(preparadas.iterdir()):
        detalle = (" Hay carpetas en `{}`, pero ninguna está activada: una "
                   "generación preparada no es una salida válida, porque el "
                   "ETL activa el selector solo cuando ha validado las tres."
                   .format(preparadas.as_posix()))
    return ("No hay datos válidos disponibles. Falta el selector `{}` en "
            "`{}`, así que el ETL (issue #6) todavía no ha activado ninguna "
            "generación.{}".format(config.ARCHIVO_SELECTOR, raiz.as_posix(),
                                   detalle))


def leer_selector(raiz: Path) -> str:
    """Devuelve el identificador de la generación activa. Se lee una vez.

    Tres situaciones distintas, con tres mensajes distintos:

      - no hay selector: todavía no hay ninguna generación válida;
      - el selector no se puede leer o no dice lo acordado: es un error, y se
        informa sin buscar CSV sueltos por su cuenta;
      - el selector está bien: devuelve el identificador.

    El identificador se comprueba contra el mismo patrón que acepta el
    publicador. No es una formalidad: sin esa comprobación un selector con
    `../..` leería archivos de fuera de la carpeta de publicación.
    """
    raiz = Path(raiz)
    ruta = raiz / config.ARCHIVO_SELECTOR
    # Existe pero no es un archivo normal: un enlace -roto o no- o una
    # carpeta. Antes caía en «no hay selector» y se pasaba a los CSV sueltos o
    # a las fixtures, que es el sustituto silencioso que no debe ocurrir. T06
    # hace la misma comprobación al publicar (`_plain`, en `store.py`).
    if ruta.is_symlink() or (ruta.exists() and not ruta.is_file()):
        raise SalidaInvalida(
            "`{}` existe en `{}` pero no es un archivo normal.\n\nNo se lee "
            "ni se sustituye por otra cosa: hay que revisar la publicación "
            "del ETL (issue #6)."
            .format(config.ARCHIVO_SELECTOR, raiz.as_posix()))
    if not ruta.is_file():
        raise SalidaNoDisponible(sin_generacion_valida(raiz))
    try:
        contenido = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as error:
        raise SalidaInvalida(
            "El selector `{}` no se puede leer: {}.\n\nNo se muestran cifras "
            "y no se buscan CSV sueltos como sustituto: eso podría mezclar dos "
            "ejecuciones.".format(config.ARCHIVO_SELECTOR, error)) from error

    # Una sola clave, la acordada. Es lo que exige el publicador
    # («Selector must contain only the generation identifier», en
    # `etl/publication/store.py`): si alguien añadiera ahí un segundo campo con
    # significado, este lector lo ignoraría y los dos lados dejarían de
    # entender lo mismo por el mismo archivo.
    if not isinstance(contenido, dict) or set(contenido) != {"generacion"}:
        leido = (", ".join(sorted(map(str, contenido)))
                 if isinstance(contenido, dict) else type(contenido).__name__)
        raise SalidaInvalida(
            "El selector `{}` no tiene la forma acordada.\n\nTiene que ser "
            "un objeto JSON con una única clave, `generacion`. Leído: {}."
            .format(config.ARCHIVO_SELECTOR, leido))

    identificador = contenido["generacion"]
    if (not isinstance(identificador, str)
            or re.fullmatch(config.PATRON_GENERACION, identificador) is None):
        raise SalidaInvalida(
            "El selector `{}` no nombra una generación válida.\n\n`generacion` "
            "tiene que ser el nombre de una carpeta de `{}/`: minúsculas, "
            "números, guion o guion bajo. No admite rutas."
            .format(config.ARCHIVO_SELECTOR, config.DIRECTORIO_GENERACIONES))
    return identificador


def _hash_de(ruta: Path) -> str:
    """SHA-256 del contenido de un archivo, por bloques."""
    digest = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def huella_contenido(directorio: Path) -> str:
    """Huella de tres CSV sueltos, por su contenido. Vacía si falta alguno.

    Solo se usa para las fixtures y para una carpeta de CSV sueltos, donde no
    hay manifiesto que identifique la generación. Una generación publicada se
    identifica por su nombre, que el publicador no reutiliza.

    Antes se usaban el tamaño y la fecha de modificación, y eso dejaba un
    hueco que señaló David: cambiar `100.00` por `101.00` no altera el tamaño,
    y si la reescritura cae en el mismo segundo tampoco la fecha, así que la
    huella no cambiaba y la caché seguía sirviendo la cifra vieja. El hash no
    tiene ese hueco.
    """
    carpeta = Path(directorio)
    partes = []
    for nombre in config.ARCHIVOS.values():
        ruta = carpeta / nombre
        if not ruta.is_file():
            return ""
        partes.append(_hash_de(ruta)[:16])
    return "|".join(partes)


def comprobar_manifiesto(manifiesto: dict | None, identificador: str,
                         directorio: Path) -> dict:
    """Comprueba que el manifiesto describe **esta** generación.

    Es la parte barata: identidad, versión y nombres de archivo. Los hashes se
    comprueban en `comprobar_archivos`, que sí cuesta leer los CSV enteros.
    """
    if manifiesto is None:
        raise SalidaInvalida(
            "La generación `{}` no tiene un `{}` legible.\n\nSin manifiesto no "
            "se puede saber si la carpeta está completa ni de qué ejecución "
            "viene, así que no se muestran cifras."
            .format(identificador, config.ARCHIVO_MANIFIESTO))

    version = manifiesto.get("version")
    if version != config.VERSION_MANIFIESTO:
        raise SalidaInvalida(
            "El manifiesto de `{}` dice versión {!r} y este lector entiende la "
            "{}.\n\nNo se interpretan campos de otra versión: podrían "
            "significar otra cosa. Hay que coordinarlo con T06 (issue #6)."
            .format(identificador, version, config.VERSION_MANIFIESTO))

    if manifiesto.get("id_ejecucion") != identificador:
        raise SalidaInvalida(
            "El manifiesto de la carpeta `{}` dice que es la ejecución {!r}.\n\n"
            "No coinciden, así que no se sabe qué generación se está leyendo."
            .format(identificador, manifiesto.get("id_ejecucion")))

    archivos = manifiesto.get("archivos")
    esperados = set(config.ARCHIVOS.values())
    if not isinstance(archivos, dict) or set(archivos) != esperados:
        raise SalidaInvalida(
            "El manifiesto de `{}` no describe los tres archivos del contrato "
            "({}).\n\nUna generación son las tres salidas de una misma "
            "ejecución; con dos no se muestran cifras."
            .format(identificador, ", ".join(sorted(esperados))))

    # Ordenados: el mensaje tiene que salir igual en cada ejecución.
    faltan = [nombre for nombre in sorted(esperados)
              if not (Path(directorio) / nombre).is_file()]
    if faltan:
        raise SalidaInvalida(
            "La generación `{}` no tiene {}.\n\nPuede ser una carpeta a medio "
            "escribir. El dashboard no lee una generación incompleta, porque "
            "mezclaría dos ejecuciones."
            .format(identificador, ", ".join(faltan)))

    comprobar_evidencias(manifiesto, identificador)
    return manifiesto


def _entero_no_negativo(valor) -> bool:
    """Un entero de verdad: `True` es `int` en Python, pero no es un recuento."""
    return type(valor) is int and valor >= 0


def comprobar_evidencias(manifiesto: dict, identificador: str) -> None:
    """Comprueba que el manifiesto trae **todas** las evidencias, bien tipadas.

    Esto es fallar cerrado, y lo señaló jcxk al revisar T08: antes, si `bytes`
    no era un entero o faltaba `totales_brl`, esa comprobación se saltaba en
    silencio y la lectura seguía adelante. Un lector que valida tiene que
    hacer lo contrario —si no puede comprobar, no muestra—, que es lo que hace
    el publicador en `etl/publication/quality.py`.

    T06 escribe siempre los tres campos de cada archivo, los tres totales y
    las advertencias, así que exigirlos no rechaza ninguna publicación suya:
    rechaza un manifiesto escrito por otra cosa.
    """
    for nombre, evidencia in sorted((manifiesto.get("archivos") or {}).items()):
        if not isinstance(evidencia, dict):
            raise SalidaInvalida(
                "El manifiesto de `{}` no describe `{}` de la forma acordada."
                .format(identificador, nombre))
        digest = evidencia.get("sha256")
        if (not isinstance(digest, str)
                or re.fullmatch(r"[a-f0-9]{64}", digest) is None):
            raise SalidaInvalida(
                "El manifiesto de `{}` no trae el sha256 de `{}`.\n\nSin él no "
                "hay con qué comprobar que el archivo es el que el ETL "
                "validó, así que no se muestran cifras."
                .format(identificador, nombre))
        for campo in ("bytes", "filas"):
            if not _entero_no_negativo(evidencia.get(campo)):
                raise SalidaInvalida(
                    "El manifiesto de `{}` no trae `{}` de `{}` como un "
                    "entero.\n\nLeído: {!r}. Es una de las evidencias con las "
                    "que se concilia lo leído; sin ella no se comprueba, y lo "
                    "que no se puede comprobar no se muestra."
                    .format(identificador, campo, nombre,
                            evidencia.get(campo)))

    totales = manifiesto.get("totales_brl")
    faltan = ([] if isinstance(totales, dict)
              else sorted(config.TOTALES_MANIFIESTO))
    if isinstance(totales, dict):
        faltan = sorted(set(config.TOTALES_MANIFIESTO) - set(totales))
    if faltan:
        raise SalidaInvalida(
            "El manifiesto de `{}` no trae {} en `totales_brl`.\n\nSon los "
            "importes que T06 ya concilió con el origen; sin ellos no se "
            "puede comprobar que leer los CSV dé las mismas cifras."
            .format(identificador, ", ".join("`{}`".format(campo)
                                             for campo in faltan)))

    if not isinstance(manifiesto.get("advertencias"), dict):
        raise SalidaInvalida(
            "El manifiesto de `{}` no trae las advertencias de calidad como "
            "un objeto.\n\nT06 las escribe siempre, vacías si no hubo "
            "ninguna. Leerlas mal haría desaparecer de la pantalla avisos que "
            "el ETL sí dio."
            .format(identificador))


def comprobar_archivos(directorio: Path, manifiesto: dict) -> None:
    """Compara cada CSV con el hash y el tamaño que registró el manifiesto.

    Esto es lo que impide leer una mezcla. El publicador escribe el manifiesto
    cuando ya ha validado los tres archivos; si lo que hay en disco no da el
    mismo hash, lo que se está leyendo no es lo que se validó —una carpeta a
    medias, una copia interrumpida, un archivo tocado a mano— y las cifras no
    representarían ninguna ejecución.
    """
    carpeta = Path(directorio)
    for nombre in sorted(config.ARCHIVOS.values()):
        evidencia = manifiesto["archivos"][nombre]
        ruta = carpeta / nombre
        if not isinstance(evidencia, dict):
            raise SalidaInvalida(
                "El manifiesto no describe `{}` de la forma acordada."
                .format(nombre))
        esperado = evidencia.get("sha256")
        medido = _hash_de(ruta)
        if esperado != medido:
            raise SalidaInvalida(
                "`{}` no coincide con el manifiesto de su generación.\n\n"
                "Esperado `{}…`, leído `{}…`. Lo que hay en disco no es lo que "
                "el ETL validó: puede ser una generación a medio escribir o un "
                "archivo modificado después. No se muestran cifras."
                .format(nombre, str(esperado)[:12], medido[:12]))
        # `comprobar_manifiesto` ya ha exigido que `bytes` sea un entero,
        # así que aquí se compara siempre; no hay rama que se salte.
        tamano = evidencia["bytes"]
        if ruta.stat().st_size != tamano:
            raise SalidaInvalida(
                "`{}` mide {} bytes y el manifiesto dice {}."
                .format(nombre, ruta.stat().st_size, tamano))


def conciliar_con_manifiesto(tablas: dict[str, pd.DataFrame],
                             manifiesto: dict) -> dict:
    """Compara filas e importes leídos con los que el manifiesto registró.

    El hash ya garantiza que el archivo es el que se validó. Esto comprueba lo
    otro: que **leerlo** no cambia las cifras. Si el dashboard se dejara filas
    por el camino o interpretara mal un importe, el hash seguiría coincidiendo
    y el error pasaría callado. Aquí se ve.

    Los importes del manifiesto ya vienen conciliados por T06 contra consultas
    independientes del origen, así que cuadrar con ellos es cuadrar con MySQL
    para la selección completa.

    Devuelve un diccionario de bloqueos, vacío si todo cuadra.
    """
    bloqueos: dict[str, int] = {}

    # Los campos existen y están bien tipados: `comprobar_manifiesto` lo ha
    # exigido antes de leer una sola fila. Aquí ya no hay ramas que se salten.
    for clave, nombre in config.ARCHIVOS.items():
        esperadas = manifiesto["archivos"][nombre]["filas"]
        if len(tablas[clave]) != esperadas:
            bloqueos["filas_distintas_" + clave] = abs(
                len(tablas[clave]) - esperadas)

    totales = manifiesto["totales_brl"]
    for campo, (clave, columna) in config.TOTALES_MANIFIESTO.items():
        registrado = totales[campo]
        tabla = tablas[clave]
        # `None` significa tabla vacía: no hay importes que sumar.
        if registrado is None:
            if not tabla.empty:
                bloqueos["importe_distinto_" + campo] = len(tabla)
            continue
        try:
            esperado = Decimal(str(registrado))
        except ArithmeticError:
            bloqueos["importe_ilegible_" + campo] = 1
            continue
        leido = (suma_exacta(tabla[columna]) if not tabla.empty
                 else Decimal("0.00"))
        if leido != esperado:
            bloqueos["importe_distinto_" + campo] = 1
    return bloqueos


def _origen_de_generacion(raiz: Path, identificador: str,
                          nueva: str = "") -> Origen:
    """Comprueba una generación publicada y la devuelve como origen."""
    carpeta = raiz / config.DIRECTORIO_GENERACIONES / identificador
    if carpeta.is_symlink() or not carpeta.is_dir():
        raise SalidaInvalida(
            "La generación `{}` no está en `{}` como una carpeta.\n\nNo se "
            "leen otros archivos en su lugar: hay que revisar la publicación "
            "del ETL (issue #6)."
            .format(identificador, carpeta.as_posix()))
    # Solo el manifiesto, que es un JSON pequeño. Los hashes de los CSV los
    # comprueba `leer_salida`, que pasa por la caché: hacerlo aquí volvería a
    # leer los tres archivos enteros -unos 25 MB con Olist- en cada cambio de
    # filtro, porque Streamlit vuelve a ejecutar la página entera.
    manifiesto = comprobar_manifiesto(leer_manifiesto(carpeta),
                                      identificador, carpeta)
    return Origen(directorio=carpeta,
                  identidad="generacion:" + identificador,
                  modo="generacion", raiz=raiz,
                  generacion=identificador, manifiesto=manifiesto,
                  nueva_disponible=nueva)


def seleccionar_origen(fijada: str | None = None) -> Origen:
    """Elige de dónde se lee. `fijada` es la generación que ya usa la sesión.

    Mientras la generación fijada se pueda seguir usando, se usa, aunque el
    ETL haya activado otra: lo contrario sería cambiar de datos a mitad de una
    consulta, y quien mira no tiene por qué notarlo. La generación nueva se
    anuncia en `nueva_disponible` para que la pantalla la ofrezca. Si la
    fijada ya no está —el ETL la ha retirado—, se pasa a la activa.

    Orden:

      1. Si la raíz de publicación tiene selector, se usa la generación que
         nombre. Es el camino normal con el ETL en marcha.
      2. Si no hay selector pero sí tres CSV sueltos en esa carpeta, se leen
         avisando de que no son una generación publicada. Es el modo de
         desarrollo que había antes de T06, y sigue siendo útil para revisar
         la interfaz con una salida copiada a mano.
      3. Si no hay nada y la carpeta es la predeterminada, se usan las
         fixtures en modo demostración.

    La diferencia con el paso 2 del acuerdo de T06 es importante: aquí no se
    sustituye una generación por CSV sueltos, porque solo se llega al paso 2
    cuando **no hay** selector. Si el selector existe y señala algo que no se
    puede usar, se informa del error y no se lee nada más.
    """
    raiz = raiz_de_publicacion()
    configurada = bool(os.environ.get(config.VARIABLE_ENTORNO_DATOS))

    # `lexists`, no `is_file`: un selector que existe y no es un archivo
    # normal tiene que dar error, no caer en el camino de los CSV sueltos.
    if os.path.lexists(raiz / config.ARCHIVO_SELECTOR):
        activa = leer_selector(raiz)
        if fijada and fijada != activa:
            try:
                return _origen_de_generacion(raiz, fijada, nueva=activa)
            except SalidaNoDisponible:
                pass        # la fijada ya no se puede usar: se sigue con la activa
        return _origen_de_generacion(raiz, activa)

    if salida_iniciada(raiz):
        huella = huella_contenido(raiz)
        if not huella:
            faltan = [nombre for nombre in config.ARCHIVOS.values()
                      if not (raiz / nombre).is_file()]
            raise SalidaInvalida(
                "En `{}` hay CSV sueltos y falta {}.\n\nNi es una generación "
                "publicada (no hay `{}`) ni está completa, así que no se "
                "muestran cifras."
                .format(raiz.as_posix(), ", ".join(faltan),
                        config.ARCHIVO_SELECTOR))
        return Origen(
            directorio=raiz, identidad="sueltos:" + huella, modo="sueltos",
            raiz=raiz,
            aviso=("**CSV sueltos, no una generación publicada.** En `{}` no "
                   "hay `{}`, así que no hay manifiesto con el que comprobar "
                   "los archivos ni conciliar los importes. Sirve para "
                   "revisar la interfaz; para dar una cifra por buena, usa "
                   "una generación del ETL."
                   .format(raiz.as_posix(), config.ARCHIVO_SELECTOR)))

    if configurada:
        raise SalidaNoDisponible(
            "No hay datos válidos disponibles.\n\nEn `{}` no hay ni selector "
            "`{}` ni los tres CSV. La carpeta la fija la variable `{}`; no se "
            "pasa a los datos de demostración por su cuenta, porque quien la "
            "ha configurado espera datos reales."
            .format(raiz.as_posix(), config.ARCHIVO_SELECTOR,
                    config.VARIABLE_ENTORNO_DATOS))

    # Sin selector y sin CSV, quedan las fixtures. No es una sustitución
    # silenciosa: el aviso empieza diciendo que no hay datos válidos, y la
    # pantalla lo enseña antes que cualquier cifra.
    return Origen(directorio=config.DIRECTORIO_FIXTURES,
                  identidad="demo:" + huella_contenido(
                      config.DIRECTORIO_FIXTURES),
                  modo="demo", raiz=raiz,
                  aviso=("**{}**\n\nLo que se ve son las fixtures ficticias de "
                         "`dashboard/fixtures/`, no Olist: sirven para revisar "
                         "la interfaz mientras el ETL no publica su primera "
                         "salida.".format(sin_generacion_valida(raiz))))


def fecha_de_la_salida(directorio: Path, manifiesto: dict | None) -> str:
    """Cuándo se generó la salida que se está leyendo.

    La del manifiesto si la trae; si no, la fecha del archivo de pedidos
    como aproximación.
    """
    if manifiesto and manifiesto.get("fecha"):
        return str(manifiesto["fecha"])
    marca = (Path(directorio) / config.ARCHIVOS["pedidos"]).stat().st_mtime
    return pd.Timestamp(marca, unit="s").strftime("%Y-%m-%d %H:%M")


def leer_salida(directorio: Path, modo: str = "generacion") -> dict:
    """Lee y comprueba una generación completa. Solo pandas.

    Devuelve las tres tablas, la fecha de los datos, las advertencias y el
    manifiesto, o lanza `SalidaNoDisponible` si no hay nada que se pueda
    mostrar.

    Con `modo="generacion"` se comprueban además los hashes del manifiesto y
    se concilian filas e importes. Con CSV sueltos o fixtures no hay
    manifiesto, y se comprueba solo lo que dice el contrato de datos.
    """
    carpeta = Path(directorio)
    manifiesto: dict = {}

    if modo == "generacion":
        manifiesto = comprobar_manifiesto(leer_manifiesto(carpeta),
                                          carpeta.name, carpeta)
        comprobar_archivos(carpeta, manifiesto)
    else:
        faltan = [nombre for nombre in config.ARCHIVOS.values()
                  if not (carpeta / nombre).is_file()]
        if len(faltan) == len(config.ARCHIVOS):
            raise SalidaNoDisponible(
                "No hay datos válidos disponibles.\n\nTodavía no hay ninguna "
                "salida en {}. Hacen falta estos tres archivos: {}.".format(
                    carpeta, ", ".join(faltan)))
        if faltan:
            raise SalidaNoDisponible(
                "La salida de {} está incompleta: falta {}.\n"
                "Puede ser una generación a medio escribir. El dashboard no "
                "lee una salida parcial, porque mezclaría dos ejecuciones."
                .format(carpeta, ", ".join(faltan)))

    tres = leer_todas(carpeta)
    bloqueos, avisos = revisar_salida(tres)
    if manifiesto:
        bloqueos.update(conciliar_con_manifiesto(tres, manifiesto))
    if bloqueos:
        detalle = "\n".join("  - {}: {}".format(nombre, cuantos)
                            for nombre, cuantos in sorted(bloqueos.items()))
        raise SalidaInvalida(
            "La salida de {} incumple el contrato y no se puede usar:\n{}\n\n"
            "Corregirlo es del ETL. El dashboard no muestra cifras sobre "
            "datos que sabe que están mal: un pedido repetido se contaría dos "
            "veces, y un pago sin pedido sumaría un importe que no pertenece "
            "a la selección.".format(carpeta, detalle))

    if manifiesto:
        # Comprobadas al abrir el manifiesto; si no fueran un objeto, la
        # lectura ya habría parado en vez de perderlas por el camino.
        avisos.update(manifiesto["advertencias"])

    return {
        "tablas": tres,
        "fecha_datos": fecha_de_la_salida(carpeta, manifiesto),
        "advertencias": avisos,
        "manifiesto": manifiesto,
    }
