"""Read-only exploratory diagnostics for T11, not production ETL.

David Lafuente (@davidlafuentem), assisted by OpenCode. Business definitions
remain in T01; existing dashboard calculations and T01 checks are reused.
Only aggregates should be displayed by the notebook.
"""

from __future__ import annotations

import csv
from collections import defaultdict
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs" / "verification"))
from profile_t01_source import FILES  # noqa: E402
from t01_values import read_installments, read_money  # noqa: E402

sys.path.insert(0, str(ROOT / "dashboard"))
import config  # noqa: E402
import metrics  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def data_directory() -> Path:
    return Path(os.environ.get("OLIST_DATA_DIR", ROOT / "data" / "raw"))


def verify_inputs(directory: Path) -> dict[str, str]:
    """Verify all nine originals before any analysis; no downloads or writes."""
    wanted = dict(line.split()[::-1] for line in
                  (ROOT / "data" / "SHA256SUMS").read_text().splitlines())
    observed = {}
    for filename, _ in FILES.values():
        path = directory / filename
        if not path.is_file():
            raise ValueError(f"Falta {filename}; preparar originales según docs/setup-docker.md")
        observed[filename] = sha256(path)
        if observed[filename] != wanted[filename]:
            raise ValueError(f"Hash distinto: {filename}; no corregir ni sustituir el origen")
    return observed


def money_cents(values: pd.Series, field: str) -> pd.Series:
    """Exact integer cents; T01 parser rejects missing/fractional/nonfinite input."""
    result = []
    for position, raw in enumerate(values, start=2):
        value = read_money(raw, f"{field}, registro CSV {position}")
        if value < 0 or (field == "price" and value == 0):
            raise ValueError(f"{field}, registro CSV {position}: signo no permitido")
        result.append(int(value * 100))
    return pd.Series(result, index=values.index, dtype="int64")


def money_text(cents: int) -> str:
    return format(Decimal(int(cents)).scaleb(-2), ".2f")


def unique(table: pd.DataFrame, keys: list[str], name: str) -> None:
    if table[keys].isna().any().any() or table[keys].eq("").any().any():
        raise ValueError(f"{name}: clave vacía")
    if table.duplicated(keys).any():
        raise ValueError(f"{name}: clave duplicada; no se elimina ninguna fila")


def parsed_date(values: pd.Series, required: bool = False) -> pd.Series:
    converted = pd.to_datetime(values, format=config.FORMATO_FECHA_CSV, errors="coerce")
    if (converted.isna() & (values.ne("") | required)).any():
        raise ValueError(f"{values.name}: fecha ilegible o fecha obligatoria ausente")
    return converted


@dataclass
class Selection:
    orders: pd.DataFrame
    items: pd.DataFrame
    payments: pd.DataFrame


@dataclass
class Source:
    tables: dict[str, pd.DataFrame]
    rows: dict[str, int]
    hashes: dict[str, str]


def load_source(directory: Path) -> Source:
    hashes = verify_inputs(directory)
    rows = {}
    for name, (filename, _) in FILES.items():
        with (directory / filename).open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source)
            next(reader)
            rows[name] = sum(1 for _ in reader)
    # Reviews and geolocation are verified/counted, but their text/coordinates
    # are not needed for this EDA and are never loaded into the notebook.
    columns = {
        "orders": ["order_id", "customer_id", "order_status", "order_purchase_timestamp",
                   "order_delivered_customer_date", "order_estimated_delivery_date"],
        "customers": ["customer_id", "customer_unique_id", "customer_state"],
        "order_items": list(config.ARTICULOS.values())[:4] +
                       ["shipping_limit_date", "price", "freight_value"],
        "order_payments": list(config.PAGOS.values()),
        "products": ["product_id", "product_category_name"],
        "sellers": ["seller_id"],
        "categoria_traduccion": ["product_category_name", "product_category_name_english"],
    }
    tables = {}
    for name, fields in columns.items():
        table = pd.read_csv(directory / FILES[name][0], usecols=fields,
                            dtype=str, keep_default_na=False, encoding="utf-8-sig")
        unique(table, FILES[name][1], name)
        tables[name] = table
    orders = tables["orders"]
    for field in ["order_purchase_timestamp", "order_delivered_customer_date",
                  "order_estimated_delivery_date"]:
        orders[field] = parsed_date(orders[field], required=field == "order_purchase_timestamp")
    for name, field in [("order_items", "price"), ("order_items", "freight_value"),
                        ("order_payments", "payment_value")]:
        tables[name][field + "_cents"] = money_cents(tables[name][field], field)
    for child, field, parent, parent_key in [
        ("orders", "customer_id", "customers", "customer_id"),
        ("order_items", "order_id", "orders", "order_id"),
        ("order_items", "product_id", "products", "product_id"),
        ("order_items", "seller_id", "sellers", "seller_id"),
        ("order_payments", "order_id", "orders", "order_id"),
    ]:
        if not tables[child][field].isin(tables[parent][parent_key]).all():
            raise ValueError(f"Referencia rota: {child}.{field}")
    return Source(tables, rows, hashes)


def prepare(source: Source) -> Selection:
    """Exploratory in-memory views; no CSV generation or replacement of T04/T06."""
    tables = source.tables
    orders = tables["orders"].query("order_status == @config.POBLACION").merge(
        tables["customers"], on="customer_id", how="left", validate="m:1")
    if orders[["customer_unique_id", "customer_state"]].eq("").any().any():
        raise ValueError("Cliente sin identificador o estado")
    ids = set(orders["order_id"])
    items = tables["order_items"].loc[lambda t: t.order_id.isin(ids)].merge(
        tables["products"], on="product_id", how="left", validate="m:1").merge(
        tables["categoria_traduccion"], on="product_category_name", how="left", validate="m:1")
    payments = tables["order_payments"].loc[lambda t: t.order_id.isin(ids)].copy()
    if not orders["order_id"].isin(items["order_id"]).all():
        raise ValueError("Pedido entregado sin artículos")
    views = []
    for table, mapping in [(orders, config.PEDIDOS), (items, config.ARTICULOS),
                            (payments, config.PAGOS)]:
        views.append(table.rename(columns={external: internal
                                           for internal, external in mapping.items()}))
    return Selection(*views)


def select(view: Selection, start=None, end=None, states=None) -> Selection:
    if start is not None and end is not None and pd.Timestamp(start) > pd.Timestamp(end):
        raise ValueError("Inicio posterior a fin")
    orders = metrics.filtrar_pedidos(view.orders, start, end, states)
    return Selection(orders, metrics.restringir_por_pedidos(view.items, orders),
                     metrics.restringir_por_pedidos(view.payments, orders))


def delay_details(orders: pd.DataFrame) -> pd.DataFrame:
    """Exploratory durations; cross-checked with existing dashboard KPI below."""
    actual, estimated, bought = (orders[column] for column in
                                ("fecha_entrega", "fecha_estimada", "fecha_compra"))
    valid = (actual.notna() & estimated.notna() & (actual >= bought)
             & (estimated.dt.normalize() >= bought.dt.normalize()))
    details = pd.DataFrame(index=orders.index)
    details["comparable"] = valid
    details["elapsed_days"] = ((actual - bought).dt.total_seconds() / 86400).where(valid)
    details["delay_days"] = ((actual.dt.normalize() - estimated.dt.normalize()).dt.days).where(valid)
    return details


def summary(view: Selection) -> dict:
    details = delay_details(view.orders)
    late = int(details.delay_days.gt(0).sum())
    valid = int(details.comparable.sum())
    delay, excluded = metrics.pct_entregas_tardias(view.orders)
    if delay != metrics.porcentaje(late, valid) or excluded != len(view.orders) - valid:
        raise ValueError("Duraciones exploratorias y KPI de retrasos discrepan")
    paid, missing = metrics.cobertura_de_pagos(view.orders, view.payments)
    payments = (money_text(view.payments.payment_value_cents.sum())
                if not view.payments.empty else None)
    # Same values, two independent representations: exact source integer cents
    # versus the existing dashboard calculation; never round away differences.
    dashboard_paid = metrics.importe_pagos(view.payments)
    if (Decimal(payments) if payments is not None else None) != dashboard_paid:
        raise ValueError("Dinero exacto de origen y cálculo del dashboard discrepan")
    return {
        "orders": metrics.n_pedidos(view.orders),
        "people": metrics.n_personas(view.orders),
        "repeat_percent": str(value) if (value := metrics.pct_repiten(view.orders)) is not None else None,
        "item_rows": len(view.items), "payment_rows": len(view.payments),
        "products": money_text(view.items.price_cents.sum()) if not view.orders.empty else None,
        "freight": money_text(view.items.freight_value_cents.sum()) if not view.orders.empty else None,
        "payments": payments, "paid_orders": paid, "missing_payment_orders": missing,
        "late_orders": late, "excluded_dates": excluded,
        "late_percent": str(delay) if delay is not None else None,
    }


def reconcile(source: Source, view: Selection) -> dict:
    """Independent recorded T01 observation for exactly the same nine CSVs."""
    reference = json.loads((ROOT / "docs" / "evidence" / "olist-profile.json").read_text())
    for name, stats in reference["tables"].items():
        if source.hashes[stats["file"]] != stats["sha256"] or source.rows[name] != stats["rows"]:
            raise ValueError(f"T01: origen/recuento distinto en {name}")
    observed = summary(view)
    expected = {
        "orders": reference["population"]["delivered_orders"],
        "people": reference["population"]["delivered_people"],
        "item_rows": reference["population"]["delivered_item_rows"],
        "payment_rows": reference["population"]["delivered_payment_rows"],
        "missing_payment_orders": reference["population"]["delivered_without_payments"],
        **reference["delivered_totals"],
        "late_orders": reference["diagnostics"]["late_orders"],
        "excluded_dates": reference["diagnostics"]["excluded_delay_dates"],
    }
    expected.pop("wrong_direct_join_payments")
    for field, value in expected.items():
        if observed[field] != value:
            raise ValueError(f"Conciliación T01 fallida: {field}")
    return {"status": "passed", "source_tables_checked": len(source.rows),
            "delivered_fields_checked": list(expected), "observed": observed}


def per_order(view: Selection) -> pd.DataFrame:
    """Aggregate each many-side first, then left join from orders, retaining absence."""
    items = view.items.groupby("pedido").agg(
        articles=("articulo", "size"), products_cents=("price_cents", "sum"),
        freight_cents=("freight_value_cents", "sum"))
    payments = view.payments.groupby("pedido").agg(
        payment_records=("secuencia", "size"), payments_cents=("payment_value_cents", "sum"))
    result = view.orders.join(items, on="pedido", validate="1:1").join(
        payments, on="pedido", validate="1:1")
    for field in ["articles", "products_cents", "freight_cents", "payment_records", "payments_cents"]:
        result[field] = result[field].astype("Int64")
    return result


def monthly(source: Source, view: Selection) -> pd.DataFrame:
    bought = source.tables["orders"]["order_purchase_timestamp"]
    months = pd.period_range(bought.min().to_period("M"), bought.max().to_period("M"), freq="M")
    result = pd.DataFrame(index=months)
    result["origen_todos_estados"] = bought.groupby(bought.dt.to_period("M")).size()
    result["entregados"] = view.orders.groupby(view.orders.fecha_compra.dt.to_period("M")).size()
    result = result.fillna(0).astype(int)
    result["borde_intervalo_observado"] = result.index.isin([months[0], months[-1]])
    result.index = result.index.astype(str)
    result.index.name = "mes_compra"
    return result


def distribution(values: pd.Series, monetary: bool = False) -> pd.Series:
    """Descriptive quantiles only: never round source amounts or delete tails."""
    numeric = values.dropna().astype(float)
    stats = numeric.quantile([0, .25, .5, .75, .95, .99, 1])
    stats.index = ["mínimo", "P25", "mediana", "P75", "P95", "P99", "máximo"]
    return stats / 100 if monetary else stats


def tail_diagnostic(values: pd.Series) -> dict:
    """Strictly above empirical P99 (higher observed cent); no automatic cleansing."""
    known = values.dropna().astype("int64")
    if known.empty:
        return {"records": 0, "threshold_brl": None, "records_above": 0, "amount_share_percent": None}
    threshold = int(known.quantile(.99, interpolation="higher"))
    tail = known[known > threshold]
    return {"records": len(known), "threshold_brl": money_text(threshold),
            "records_above": len(tail),
            "record_share_percent": str(metrics.porcentaje(len(tail), len(known))),
            "amount_share_percent": (str(metrics.porcentaje(int(tail.sum()), int(known.sum())))
                                     if known.sum() else None)}


def state_concentration(view: Selection) -> pd.DataFrame:
    paid_ids = set(view.payments.pedido)
    orders = view.orders.assign(con_pago=view.orders.pedido.isin(paid_ids))
    result = orders.groupby("estado_cliente").agg(pedidos=("pedido", "size"), con_pago=("con_pago", "sum"))
    result["sin_pago"] = result.pedidos - result.con_pago
    paid = view.payments.merge(view.orders[["pedido", "estado_cliente"]],
                               on="pedido", validate="m:1")
    # An absent payment remains unavailable, not zero; known zero is preserved.
    result["importe_pagos_BRL"] = paid.groupby("estado_cliente").payment_value_cents.sum().reindex(
        result.index).map(lambda value: money_text(int(value)) if pd.notna(value) else None)
    return result.sort_values(["pedidos", "estado_cliente"], ascending=[False, True])


def category_concentration(view: Selection) -> pd.DataFrame:
    ranking = metrics.importe_productos_por(view.items, "categorias")
    counts = view.items.assign(group=view.items.categoria_original.replace("", pd.NA)).groupby(
        "group", dropna=False).size()
    ranking["artículos"] = ranking.grupo.map(counts)
    return ranking.rename(columns={"grupo": "categoría_original", "etiqueta": "etiqueta",
                                    "importe": "productos_BRL"})


def payment_comparison_rows(view: Selection) -> pd.DataFrame:
    """One comparison per delivered order with payments, never a financial correction.

    Missing payment records are excluded explicitly, not assigned zero. Multiple
    payment records/instalments and item rows are not multiplied into one another.
    Individual IDs remain internal and must not be displayed by the notebook.
    """
    unique(view.orders, ["pedido"], "pedidos seleccionados")
    unique(view.items, ["pedido", "articulo"], "artículos seleccionados")
    unique(view.payments, ["pedido", "secuencia"], "pagos seleccionados")
    ids = set(view.orders.pedido)
    for table in (view.items, view.payments):
        if not table.pedido.isin(ids).all():
            raise ValueError("El diagnóstico recibió registros fuera de los pedidos seleccionados")
    orders = per_order(view)
    if orders.articles.isna().any():
        raise ValueError("No se compara un pedido sin artículos")
    rows = orders.dropna(subset=["payments_cents"]).copy()
    rows["difference_cents"] = rows.payments_cents - rows.products_cents - rows.freight_cents
    rows["absolute_cents"] = rows.difference_cents.abs()
    rows["registros_pago"] = rows.payment_records.gt(1).map({True: "Varios pagos", False: "Un pago"})
    rows["filas_articulo"] = rows.articles.gt(1).map({True: "Varios artículos", False: "Un artículo"})
    rows["mes_compra"] = rows.fecha_compra.dt.to_period("M").astype(str)
    payment_features = view.payments[["pedido", "tipo", "cuotas"]].copy()
    if payment_features.tipo.isna().any() or payment_features.tipo.eq("").any():
        raise ValueError("Medio de pago vacío: no se inventa una etiqueta explicativa")
    payment_features["varias_cuotas"] = [
        read_installments(str(value), "payment_installments del diagnóstico") > 1
        for value in payment_features.cuotas
    ]
    types = payment_features.groupby("pedido").tipo.agg(lambda values: " + ".join(sorted(set(values))))
    instalments = payment_features.groupby("pedido").varias_cuotas.any()
    rows["medios_pago"] = rows.pedido.map(types)
    rows["cuotas"] = rows.pedido.map(instalments).map({
        True: "Algún pago con varias cuotas", False: "Ningún pago con varias cuotas"})
    return rows


def comparison_groups(rows: pd.DataFrame, column: str) -> pd.DataFrame:
    """Frequency denominators are all comparable orders in each displayed group."""
    records = []
    for group, part in rows.groupby(column, dropna=False, sort=True):
        differing = part.difference_cents.ne(0)
        records.append({
            "grupo": str(group), "pedidos_comparables": len(part),
            "con_diferencia": int(differing.sum()),
            "porcentaje_con_diferencia": str(metrics.porcentaje(int(differing.sum()), len(part))),
            "diferencia_neta_BRL": money_text(part.difference_cents.sum()),
            "diferencia_absoluta_BRL": money_text(part.absolute_cents.sum()),
        })
    return pd.DataFrame(records, columns=["grupo", "pedidos_comparables", "con_diferencia",
                                          "porcentaje_con_diferencia", "diferencia_neta_BRL",
                                          "diferencia_absoluta_BRL"])


def monetary_diagnostic(view: Selection) -> tuple[dict, dict[str, pd.DataFrame]]:
    """Describe signed differences; neither offsetting signs nor a one-cent tolerance hides cases."""
    rows = payment_comparison_rows(view)
    difference = rows.difference_cents
    positive = difference.gt(0)
    negative = difference.lt(0)
    n = len(rows)
    report = {
        "delivered_orders": len(view.orders), "compared_orders": n,
        "excluded_without_payment_records": len(view.orders) - n,
        "equal_orders": int(difference.eq(0).sum()),
        "positive_orders": int(positive.sum()), "negative_orders": int(negative.sum()),
        "mismatching_orders": int(difference.ne(0).sum()),
        "mismatch_percent_of_comparable_orders": (str(metrics.porcentaje(int(difference.ne(0).sum()), n))
                                                    if n else None),
        "payments_compared_BRL": money_text(rows.payments_cents.sum()),
        "products_compared_BRL": money_text(rows.products_cents.sum()),
        "freight_compared_BRL": money_text(rows.freight_cents.sum()),
        "positive_difference_sum_BRL": money_text(difference[positive].sum()),
        "negative_difference_sum_BRL": money_text(difference[negative].sum()),
        "net_difference_BRL": money_text(difference.sum()),
        "absolute_difference_BRL": money_text(rows.absolute_cents.sum()),
        "absolute_difference_percent_of_compared_payments": (
            str(metrics.porcentaje(int(rows.absolute_cents.sum()), int(rows.payments_cents.sum())))
            if rows.payments_cents.sum() else None),
        "minimum_signed_difference_BRL": money_text(difference.min()) if n else None,
        "maximum_signed_difference_BRL": money_text(difference.max()) if n else None,
        "one_cent_difference_orders": int(rows.absolute_cents.eq(1).sum()),
        "over_one_cent_difference_orders": int(rows.absolute_cents.gt(1).sum()),
        "cause_status": "not_established",
    }
    buckets = pd.Series("Más de 10 BRL", index=rows.index)
    for limit, label in [(1000, "1,01 a 10 BRL"), (100, "0,02 a 1 BRL"),
                         (1, "0,01 BRL"), (0, "Igualdad exacta")]:
        buckets.loc[rows.absolute_cents.le(limit)] = label
    rows["magnitud"] = buckets
    tables = {name: comparison_groups(rows, name) for name in
              ["magnitud", "registros_pago", "filas_articulo", "cuotas", "medios_pago", "mes_compra"]}
    report["groups"] = {name: table.to_dict(orient="records") for name, table in tables.items()}
    return report, tables


def verify_raw_comparisons(source: Source, view: Selection) -> dict:
    """Independent exact per-order sums directly from original text, no joins.

    This verifies the discrepancy calculation, not its business cause. It also
    reproduces the recorded T01 diagnostic for the entire delivered population.
    """
    rows = payment_comparison_rows(view)
    selected = set(view.orders.pedido)
    costs, paid = defaultdict(int), defaultdict(int)
    item_counts = defaultdict(int)
    for row in source.tables["order_items"].itertuples(index=False):
        if row.order_id in selected:
            costs[row.order_id] += int((read_money(row.price, "price de origen")
                                       + read_money(row.freight_value, "freight_value de origen")) * 100)
            item_counts[row.order_id] += 1
    for row in source.tables["order_payments"].itertuples(index=False):
        if row.order_id in selected:
            paid[row.order_id] += int(read_money(row.payment_value, "payment_value de origen") * 100)
    observed = dict(zip(rows.pedido, rows.difference_cents.astype(int), strict=True))
    expected = {order: value - costs[order] for order, value in paid.items()}
    if observed != expected:
        raise ValueError("El diagnóstico agregado no coincide con la suma independiente de los originales")
    # T01 reference applies only to its full delivered population, not arbitrary filters.
    full_ids = set(source.tables["orders"].loc[
        source.tables["orders"].order_status.eq(config.POBLACION), "order_id"])
    reference_checked = selected == full_ids
    if reference_checked:
        reference = json.loads((ROOT / "docs/evidence/olist-profile.json").read_text())
        diagnostics = reference["diagnostics"]
        if (len(expected) != diagnostics["compared_orders"]
                or sum(value != 0 for value in expected.values()) != diagnostics["payment_product_freight_mismatches"]
                or sum(abs(value) > 1 for value in expected.values()) != diagnostics["mismatches_over_one_cent"]):
            raise ValueError("El diagnóstico no concuerda con T01 para la misma población")
        wrong = sum(value * item_counts[order] for order, value in paid.items())
        if money_text(wrong) != reference["delivered_totals"]["wrong_direct_join_payments"]:
            raise ValueError("El contraejemplo de unión directa no coincide con T01")
    return {"status": "passed", "method": "exact_original_text_sums_without_joins",
            "orders_compared": len(expected), "T01_full_population_checked": reference_checked,
            "business_cause": "not_established"}
