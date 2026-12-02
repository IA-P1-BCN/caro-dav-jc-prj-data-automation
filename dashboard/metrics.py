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

import pandas as pd

from config import (ETIQUETA_SIN_CATEGORIA, GRUPO_REPITEN,
                    GRUPO_UNA_COMPRA)

# Límites del filtro de fechas: ambos inclusive.
# PROVISIONAL: T01 (#1) menciona "tratamiento de límites de fechas" como
# decisión pendiente. Si se acuerda otra cosa, se cambia aquí.
LIMITES_INCLUSIVOS = True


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


def pct_repiten(pedidos_sel: pd.DataFrame) -> float | None:
    """3. % de personas con al menos dos pedidos DENTRO de la selección.

    No es el historial completo de la persona: si alguien compró en enero y
    en junio, y el filtro solo cubre enero, aquí no es repetidora.

    Devuelve None si no hay personas: un 0 % sería engañoso.
    """
    if pedidos_sel.empty:
        return None
    por_persona = pedidos_sel.groupby("persona")["pedido"].nunique()
    return 100.0 * float((por_persona >= 2).sum()) / float(len(por_persona))


def importe_pagos(pagos_sel: pd.DataFrame) -> float:
    """4. Importe registrado en pagos, en BRL, de los pedidos seleccionados.

    `pagos_sel` ya viene restringido por `restringir_por_pedidos`. Se suma la
    tabla de pagos tal cual: una fila por pago, cada pago contado una vez.

    No es beneficio, ni ingresos de Olist, ni facturación contable.
    """
    if pagos_sel.empty:
        return 0.0
    return round(float(pagos_sel["importe"].sum()), 2)


def pct_entregas_tardias(pedidos_sel: pd.DataFrame) -> tuple[float | None, int]:
    """5. % de entregas tardías, y recuento de pedidos excluidos.

    Se excluyen los pedidos sin fecha de entrega o sin fecha estimada, y los
    incoherentes (entrega anterior a la compra). Se comparan días naturales:
    entregar el día estimado, aunque sea a las 23:50, NO es retraso.

    Devuelve (None, excluidas) si no queda ningún pedido comparable.
    """
    total = len(pedidos_sel)
    if total == 0:
        return None, 0

    comparables = pedidos_sel.dropna(subset=["fecha_entrega", "fecha_estimada"])
    coherentes = comparables["fecha_entrega"] >= comparables["fecha_compra"]
    comparables = comparables.loc[coherentes]
    excluidas = total - len(comparables)

    if comparables.empty:
        return None, excluidas

    tarde = (comparables["fecha_entrega"].dt.normalize()
             > comparables["fecha_estimada"].dt.normalize())
    return 100.0 * float(tarde.mean()), excluidas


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
    unido = pagos_sel.merge(estados, on="pedido", how="inner", validate="m:1")
    agregado = (unido.groupby("estado_cliente", dropna=False)["importe"]
                .sum().round(2).reset_index())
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

    Usa `precio`: no el flete, y no el importe pagado (contrato #1 y T08).
    `dimension` es "vendedores" o "categorias".

    Desempate determinista: importe descendente y, a igualdad, nombre
    ascendente. Las categorías ausentes se etiquetan, no se borran.
    """
    columna = {"vendedores": "vendedor", "categorias": "categoria"}[dimension]

    if articulos_sel.empty:
        return pd.DataFrame({columna: [], "importe": []})

    datos = articulos_sel.copy()
    if columna == "categoria":
        datos["categoria"] = (datos["categoria"]
                              .replace("", pd.NA)
                              .fillna(ETIQUETA_SIN_CATEGORIA))

    agregado = (datos.groupby(columna, dropna=False)["precio"]
                .sum().round(2).reset_index()
                .rename(columns={"precio": "importe"}))
    return (agregado.sort_values(["importe", columna],
                                 ascending=[False, True])
            .reset_index(drop=True))
