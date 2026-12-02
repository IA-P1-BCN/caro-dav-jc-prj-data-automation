"""Indicadores, filtros y agregados del dashboard - issues #7 y #8 (T07/T08).

Funciones puras: reciben DataFrames con los nombres internos de `config.py` y
devuelven números o DataFrames. No importan streamlit, así que se prueban sin
levantar la interfaz (ver `dashboard/tests/test_metrics.py`).

Reglas que vienen del contrato (#1) y del enunciado:

  - Los filtros se aplican al conjunto de PEDIDOS. Artículos y pagos se
    restringen después por esos pedidos, nunca al revés.
  - Artículos y pagos NO se unen entre sí para sumar importes. Un pedido con
    2 artículos y 2 pagos pasaría a 4 filas y su importe se contaría cuatro
    veces: es la "trampa del grano" del enunciado (~26 % en Olist real).
  - Selección vacía devuelve None, no 0: un 0 % engaña.
  - Los retrasos comparan días naturales, con ambas fechas válidas.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from config import (ETIQUETA_SIN_CATEGORIA, GRUPO_REPITEN,
                    GRUPO_UNA_COMPRA)

# Límites del filtro de fechas: ambos inclusive.
# PROVISIONAL: T01 (#1) menciona "tratamiento de límites de fechas" como
# decisión pendiente. Si se acuerda otra cosa, se cambia aquí.
LIMITES_INCLUSIVOS = True


def suma_exacta(valores) -> Decimal:
    """Suma importes sin error de coma flotante.

    Cada importe del contrato trae como mucho dos decimales, así que pasarlo
    a céntimos enteros es exacto y sumar enteros no acumula error.

    Sumando floats el resultado también saldría bien al centavo en este caso
    —el error acumulado sobre 16 millones de BRL es del orden de 0,0001, muy
    por debajo del medio centavo que haría cambiar el redondeo—, pero eso hay
    que razonarlo. Así se ve.
    """
    centimos = sum(int(round(float(valor) * 100)) for valor in valores)
    return Decimal(centimos).scaleb(-2).quantize(Decimal("0.01"))


def porcentaje(numerador: int, denominador: int) -> Decimal | None:
    """Porcentaje exacto a dos decimales, con la mitad hacia arriba.

    El contrato lo pide así: «sin redondeo intermedio y mostrarse a dos
    decimales con mitad hacia arriba». Se calcula con Decimal desde los dos
    recuentos enteros y se redondea una sola vez, al final.

    Con float no basta: `"{:.2f}".format(...)` redondea al par, así que un
    valor que caiga justo en la mitad puede bajar en vez de subir, y daría
    una cifra distinta de la de la implementación de referencia de T01.

    Denominador cero devuelve None, nunca 0: no hay nada que medir.
    """
    if denominador == 0:
        return None
    exacto = Decimal(numerador) * 100 / Decimal(denominador)
    return exacto.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Filtros
# ---------------------------------------------------------------------------

def filtrar_pedidos(pedidos: pd.DataFrame, desde=None, hasta=None,
                    estados=None) -> pd.DataFrame:
    """Aplica los dos filtros comunes al conjunto de pedidos.

    `desde`/`hasta` se comparan por día natural, ambos inclusive.
    `estados` es el estado del CLIENTE, no el del vendedor.

    Se distingue `estados=None` (no hay filtro de estado) de `estados=[]`
    (el usuario ha quitado todos): la lista vacía devuelve cero pedidos. Un
    filtro vacío que enseñase todos los datos mostraría cifras que nadie ha
    pedido, y el usuario no tendría forma de notarlo.
    """
    seleccion = pedidos

    if desde is not None:
        dia = seleccion["fecha_compra"].dt.normalize()
        seleccion = seleccion[dia >= pd.Timestamp(desde).normalize()]
    if hasta is not None:
        dia = seleccion["fecha_compra"].dt.normalize()
        seleccion = seleccion[dia <= pd.Timestamp(hasta).normalize()]
    if estados is not None:
        seleccion = seleccion[seleccion["estado_cliente"].isin(list(estados))]

    return seleccion.copy()


def restringir_por_pedidos(tabla: pd.DataFrame,
                           pedidos_sel: pd.DataFrame) -> pd.DataFrame:
    """Deja solo las filas cuyos pedidos están en la selección.

    Se usa para artículos y para pagos, por separado. Es justamente lo que
    evita tener que unir esas dos tablas entre sí.
    """
    claves = set(pedidos_sel["pedido"])
    return tabla[tabla["pedido"].isin(claves)].copy()


# ---------------------------------------------------------------------------
# Los cinco indicadores (contrato #1)
# ---------------------------------------------------------------------------

def n_pedidos(pedidos_sel: pd.DataFrame) -> int:
    """1. Pedidos entregados distintos."""
    return int(pedidos_sel["pedido"].nunique())


def n_personas(pedidos_sel: pd.DataFrame) -> int:
    """2. Personas compradoras distintas, por `customer_unique_id`."""
    return int(pedidos_sel["persona"].nunique())


def pct_repiten(pedidos_sel: pd.DataFrame) -> Decimal | None:
    """3. % de personas con al menos dos pedidos DENTRO de la selección.

    No es el historial completo de la persona: si alguien compró en enero y
    en junio, y el filtro solo cubre enero, aquí no es repetidora.

    Devuelve None si no hay personas: un 0 % sería engañoso.
    """
    if pedidos_sel.empty:
        return None
    por_persona = pedidos_sel.groupby("persona")["pedido"].nunique()
    return porcentaje(int((por_persona >= 2).sum()), len(por_persona))


def importe_pagos(pagos_sel: pd.DataFrame) -> Decimal | None:
    """4. Importe registrado en pagos, en BRL, de los pedidos seleccionados.

    `pagos_sel` ya viene restringido por `restringir_por_pedidos`. Se suma la
    tabla de pagos tal cual: una fila por pago, cada pago contado una vez.
    Las cuotas no multiplican nada: un pago de 120,00 en tres cuotas aporta
    120,00.

    Devuelve None cuando no hay **ningún** registro de pago, porque el
    contrato distingue dos situaciones que un 0 confundiría: «no hay
    registros» y «los registros suman cero». Olist real tiene un pedido
    entregado sin pagos, así que el caso es alcanzable.

    No es beneficio, ni ingresos de Olist, ni facturación contable.
    """
    if pagos_sel.empty:
        return None
    return suma_exacta(pagos_sel["importe"])


def cobertura_de_pagos(pedidos_sel: pd.DataFrame,
                       pagos_sel: pd.DataFrame) -> tuple[int, int]:
    """Pedidos con registro de pago y sin él, dentro de la selección.

    El contrato pide mostrarlo junto al indicador monetario: un importe sin
    su cobertura se lee como la totalidad cobrada, y no lo es.
    """
    if pedidos_sel.empty:
        return 0, 0
    con_registro = int(pedidos_sel["pedido"].isin(set(pagos_sel["pedido"])).sum())
    return con_registro, len(pedidos_sel) - con_registro


def pct_entregas_tardias(
        pedidos_sel: pd.DataFrame) -> tuple[Decimal | None, int]:
    """5. % de entregas tardías, y recuento de pedidos excluidos.

    Se excluyen los pedidos sin fecha de entrega o sin fecha estimada, y los
    incoherentes. El contrato define dos incoherencias distintas:

      - entrega real anterior a la compra, comparando **fecha y hora**;
      - día estimado anterior al **día** de compra.

    La segunda no es redundante: una estimación anterior a la compra es un
    dato imposible, aunque la entrega sí sea posterior.

    Se comparan días naturales: entregar el día estimado, aunque sea a las
    23:50, NO es retraso.

    Devuelve (None, excluidas) si no queda ningún pedido comparable.
    """
    total = len(pedidos_sel)
    if total == 0:
        return None, 0

    comparables = pedidos_sel.dropna(subset=["fecha_entrega", "fecha_estimada"])
    coherentes = (
        (comparables["fecha_entrega"] >= comparables["fecha_compra"])
        & (comparables["fecha_estimada"].dt.normalize()
           >= comparables["fecha_compra"].dt.normalize())
    )
    comparables = comparables.loc[coherentes]
    excluidas = total - len(comparables)

    if comparables.empty:
        return None, excluidas

    tarde = (comparables["fecha_entrega"].dt.normalize()
             > comparables["fecha_estimada"].dt.normalize())
    return porcentaje(int(tarde.sum()), len(comparables)), excluidas


# ---------------------------------------------------------------------------
# Los cuatro gráficos: datos agregados. El dibujo está en charts.py
# ---------------------------------------------------------------------------

def clientes_una_vs_repetidores(pedidos_sel: pd.DataFrame) -> pd.DataFrame:
    """Gráfico 1, eje clientes. Personas con una compra frente a repetidoras."""
    if pedidos_sel.empty:
        return pd.DataFrame({"grupo": [], "personas": []})

    por_persona = pedidos_sel.groupby("persona")["pedido"].nunique()
    return pd.DataFrame({
        "grupo": [GRUPO_UNA_COMPRA, GRUPO_REPITEN],
        "personas": [int((por_persona == 1).sum()),
                     int((por_persona >= 2).sum())],
    })


def pagos_por_estado(pedidos_sel: pd.DataFrame,
                     pagos_sel: pd.DataFrame) -> pd.DataFrame:
    """Gráfico 2, eje geografía. Importe de pagos por estado del cliente.

    Se une pagos con pedidos por `pedido`. `pedidos_sel` tiene una fila por
    pedido, así que la unión no multiplica filas de pago: `validate="m:1"`
    lo deja comprobado por pandas en cada ejecución.
    """
    if pagos_sel.empty:
        return pd.DataFrame({"estado_cliente": [], "importe": []})

    estados = pedidos_sel[["pedido", "estado_cliente"]]
    # `validate="m:1"` vigila que la unión no multiplique filas. Con una
    # clave de pedido repetida lanzaría MergeError, pero eso ya no puede
    # llegar aquí: `tablas.revisar_salida` lo bloquea al leer.
    unido = pagos_sel.merge(estados, on="pedido", how="inner", validate="m:1")
    # La suma es exacta en céntimos; el float es solo para que Plotly pueda
    # dibujar la barra.
    agregado = (unido.groupby("estado_cliente", dropna=False)["importe"]
                .apply(lambda serie: float(suma_exacta(serie)))
                .reset_index())
    return (agregado.sort_values(["importe", "estado_cliente"],
                                 ascending=[False, True])
            .reset_index(drop=True))


def pedidos_por_mes(pedidos_sel: pd.DataFrame) -> pd.DataFrame:
    """Gráfico 3, eje tiempo. Pedidos por mes de compra.

    Los meses sin pedidos aparecen con 0. Si se omitieran, la línea uniría
    dos meses distantes y daría a entender una continuidad que no existe.
    """
    if pedidos_sel.empty:
        return pd.DataFrame({"mes": [], "pedidos": []})

    meses = pedidos_sel["fecha_compra"].dt.to_period("M")
    conteo = pedidos_sel.groupby(meses)["pedido"].nunique()
    completo = pd.period_range(meses.min(), meses.max(), freq="M")
    conteo = conteo.reindex(completo, fill_value=0)
    return pd.DataFrame({
        "mes": conteo.index.to_timestamp(),
        "pedidos": conteo.to_numpy(dtype=int),
    })


def importe_productos_por(articulos_sel: pd.DataFrame,
                          dimension: str) -> pd.DataFrame:
    """Gráfico 4, eje vendedores/categorías. Importe de PRODUCTOS.

    Usa `precio`: no el flete, y no el importe pagado.

    `dimension` es "vendedores" o "categorias". Devuelve tres columnas:
    `grupo` (la clave por la que se agrupa), `etiqueta` (lo que se escribe
    en pantalla) e `importe`.

    Para categorías, la clave es la **categoría original en portugués**, no
    la traducción: el contrato dice «No agrupar por etiqueta traducida». Si
    se agrupara por la traducción, todas las categorías sin traducir caerían
    en un mismo montón junto a las que no tienen categoría, sumando importes
    de cosas distintas. La etiqueta es la traducción cuando existe, el
    portugués cuando no, y «Sin categoría» cuando no hay categoría original.

    Desempate: importe descendente; a igualdad, clave ascendente y la
    categoría ausente al final.
    """
    if dimension == "vendedores":
        clave, columna_etiqueta = "vendedor", None
    elif dimension == "categorias":
        clave, columna_etiqueta = "categoria_original", "categoria_traducida"
    else:
        raise ValueError("dimensión desconocida: {!r}".format(dimension))

    if articulos_sel.empty:
        return pd.DataFrame({"grupo": [], "etiqueta": [], "importe": []})

    datos = articulos_sel.copy()
    # Para agrupar, un texto vacío y un nulo son lo mismo.
    datos[clave] = datos[clave].replace("", pd.NA)
    if columna_etiqueta is not None:
        datos[columna_etiqueta] = datos[columna_etiqueta].replace("", pd.NA)

    agregado = (datos.groupby(clave, dropna=False)["precio"]
                .apply(lambda serie: float(suma_exacta(serie)))
                .reset_index()
                .rename(columns={clave: "grupo", "precio": "importe"}))

    if columna_etiqueta is None:
        agregado["etiqueta"] = agregado["grupo"].astype(str)
    else:
        traducciones = (datos.dropna(subset=[clave])
                        .groupby(clave)[columna_etiqueta].first().to_dict())

        def etiquetar(grupo):
            if pd.isna(grupo):
                return ETIQUETA_SIN_CATEGORIA
            traducida = traducciones.get(grupo)
            return str(grupo) if pd.isna(traducida) else str(traducida)

        agregado["etiqueta"] = agregado["grupo"].map(etiquetar)

    # La bandera hace que la categoría ausente quede al final de cada empate,
    # y no solo al final de la tabla.
    agregado["_ausente"] = agregado["grupo"].isna()
    agregado = agregado.sort_values(["importe", "_ausente", "grupo"],
                                    ascending=[False, True, True],
                                    na_position="last")
    return (agregado[["grupo", "etiqueta", "importe"]]
            .reset_index(drop=True))
