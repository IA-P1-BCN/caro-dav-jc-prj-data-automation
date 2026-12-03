"""Exact opposite-residual search, not cancellation or refund identification.

David Lafuente (@davidlafuentem), assisted by OpenCode. Explicit CLI exports
individual order references ONLY to ignored local results; never customer IDs.
The notebook uses only the aggregate summary returned by analyze().
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from uuid import uuid4

import pandas as pd

import eda


def comparable_source_orders(source: eda.Source) -> pd.DataFrame:
    tables = source.tables
    items = tables["order_items"].groupby("order_id").agg(
        products_cents=("price_cents", "sum"), freight_cents=("freight_value_cents", "sum"))
    paid = tables["order_payments"].groupby("order_id").payment_value_cents.sum().rename("paid_cents")
    people = tables["customers"].set_index("customer_id").customer_unique_id
    orders = tables["orders"].join(items, on="order_id", validate="1:1").join(
        paid, on="order_id", validate="1:1").dropna(subset=["products_cents", "paid_cents"]).copy()
    for field in ["products_cents", "freight_cents", "paid_cents"]:
        orders[field] = orders[field].astype("int64")
    orders["cost_cents"] = orders.products_cents + orders.freight_cents
    orders["difference_cents"] = orders.paid_cents - orders.cost_cents
    orders["person"] = orders.customer_id.map(people)
    # Basket identity compares products, sellers and row multiplicity, not IDs
    # assigned to the order or its item positions. No basket contents are exported.
    baskets = {}
    for order, group in tables["order_items"].groupby("order_id"):
        composition = sorted(Counter(zip(group.product_id, group.seller_id, strict=True)).items())
        baskets[order] = hashlib.sha256(json.dumps(composition).encode()).hexdigest()
    orders["basket"] = orders.order_id.map(baskets)
    return orders


def opposite_pairs(negative: pd.DataFrame, positive: pd.DataFrame) -> pd.DataFrame:
    """The intentional many-to-many match is a candidate search, NEVER a money sum."""
    eda.unique(negative, ["order_id"], "pedidos negativos")
    eda.unique(positive, ["order_id"], "pedidos positivos")
    if not negative.difference_cents.lt(0).all() or not positive.difference_cents.gt(0).all():
        raise ValueError("La búsqueda necesita diferencias estrictamente negativas y positivas")
    pairs = negative.assign(match_cents=-negative.difference_cents).merge(
        positive.assign(match_cents=positive.difference_cents), on="match_cents",
        suffixes=("_negative", "_positive"))
    for field in ("person", "basket"):
        left, right = pairs[field + "_negative"].fillna(""), pairs[field + "_positive"].fillna("")
        pairs["same_" + field] = left.ne("") & right.ne("") & left.eq(right)
    pairs["same_cost"] = pairs.cost_cents_negative.eq(pairs.cost_cents_positive)
    return pairs


def analyze(source: eda.Source) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    orders = comparable_source_orders(source)
    negative = orders.loc[orders.order_status.eq("delivered") & orders.difference_cents.lt(0)].copy()
    positive = orders.loc[orders.difference_cents.gt(0)].copy()  # Includes other source statuses explicitly.
    pairs = opposite_pairs(negative, positive)
    delivered = pairs.order_status_positive.eq("delivered")
    cancelled = pairs.order_status_positive.eq("canceled")
    same = pairs.same_person & pairs.same_basket
    summary = {
        "target": "negative residuals in delivered orders; positive candidates across all original statuses",
        "negative_delivered_orders": len(negative),
        "positive_comparable_orders_by_status": positive.order_status.value_counts().to_dict(),
        "negative_orders_with_positive_delivered_candidate": int(pairs.loc[delivered, "order_id_negative"].nunique()),
        "negative_orders_with_any_positive_candidate": int(pairs.order_id_negative.nunique()),
        "negative_orders_without_candidate": len(negative) - int(pairs.order_id_negative.nunique()),
        "negative_orders_with_positive_canceled_candidate": int(pairs.loc[cancelled, "order_id_negative"].nunique()),
        "candidate_pairs": len(pairs), "same_person_candidate_pairs": int(pairs.same_person.sum()),
        "same_person_and_basket_candidate_pairs": int(same.sum()),
        "same_cost_candidate_pairs": int(pairs.same_cost.sum()),
        "raw_negative_payment_records": int(source.tables["order_payments"].payment_value_cents.lt(0).sum()),
        "conclusion": "amount coincidences only; no cancellation or refund established",
    }
    # Export schema is an explicit allowlist; no customer_id/unique_id/person/basket tokens.
    listing = pd.DataFrame({"pedido_id": negative.order_id, "estado": negative.order_status,
                            "compra": negative.order_purchase_timestamp})
    for internal, label in [("products_cents", "productos_BRL"), ("freight_cents", "flete_BRL"),
                             ("cost_cents", "productos_mas_flete_BRL"), ("paid_cents", "pagos_BRL"),
                             ("difference_cents", "diferencia_BRL")]:
        listing[label] = negative[internal].map(eda.money_text)
    criteria = {"candidatos_importe_opuesto": pd.Series(True, index=pairs.index),
                "candidatos_entregados": delivered, "candidatos_cancelados": cancelled,
                "candidatos_misma_persona": pairs.same_person,
                "candidatos_misma_persona_y_cesta": same}
    for label, mask in criteria.items():
        counts = pairs.loc[mask].groupby("order_id_negative").size()
        listing[label] = negative.order_id.map(counts).fillna(0).astype(int)
    pair_listing = pd.DataFrame({
        "pedido_negativo": pairs.order_id_negative, "pedido_positivo": pairs.order_id_positive,
        "estado_positivo": pairs.order_status_positive,
        "diferencia_negativa_BRL": pairs.difference_cents_negative.map(eda.money_text),
        "diferencia_positiva_BRL": pairs.difference_cents_positive.map(eda.money_text),
        "productos_mas_flete_negativo_BRL": pairs.cost_cents_negative.map(eda.money_text),
        "productos_mas_flete_positivo_BRL": pairs.cost_cents_positive.map(eda.money_text),
        "pagos_negativo_BRL": pairs.paid_cents_negative.map(eda.money_text),
        "pagos_positivo_BRL": pairs.paid_cents_positive.map(eda.money_text),
        "compra_negativo": pairs.order_purchase_timestamp_negative,
        "compra_positivo": pairs.order_purchase_timestamp_positive,
        "misma_persona": pairs.same_person, "misma_cesta": pairs.same_basket,
        "mismo_coste_productos_mas_flete": pairs.same_cost,
    })
    amounts = []
    for amount, part in negative.groupby("difference_cents", sort=True):
        candidates = positive.loc[positive.difference_cents.eq(-amount)]
        amounts.append({"diferencia_negativa_BRL": eda.money_text(amount),
                        "pedidos_negativos": len(part), "candidatos_positivos": len(candidates),
                        "candidatos_entregados": int(candidates.order_status.eq("delivered").sum()),
                        "candidatos_cancelados": int(candidates.order_status.eq("canceled").sum())})
    listing = listing.loc[negative.sort_values(["difference_cents", "order_id"]).index]
    return summary, listing, pair_listing, pd.DataFrame(amounts)


def main() -> None:
    source = eda.load_source(eda.data_directory())
    summary, listing, pairs, amounts = analyze(source)
    # Generated individual references stay local and ignored by Git.
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    directory = eda.ROOT / "analysis/results" / ("negative-matches-" + run_id)
    if subprocess.run(["git", "check-ignore", "-q", "--no-index", str(directory / "probe.csv")],
                      cwd=eda.ROOT).returncode:
        raise ValueError("Se rechaza exportar referencias individuales a un directorio no ignorado")
    directory.mkdir(parents=True, exist_ok=False)
    listing.to_csv(directory / "207_casos_negativos.csv", index=False)
    pairs.to_csv(directory / "pares_candidatos.csv", index=False)
    pairs.loc[pairs.misma_persona].to_csv(directory / "candidatos_misma_persona.csv", index=False)
    amounts.to_csv(directory / "resumen_por_importe.csv", index=False)
    if eda.verify_inputs(eda.data_directory()) != source.hashes:
        raise ValueError("Los originales cambiaron durante el diagnóstico")
    record = {"summary": summary, "input_hashes": source.hashes,
              "code_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=eda.ROOT, text=True).strip(),
              "dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=eda.ROOT).strip()),
              "source_hashes": {name: eda.sha256(eda.ROOT / name)
                                for name in ["analysis/eda.py", "analysis/negative_matches.py",
                                             "docs/verification/t01_values.py", "data/SHA256SUMS"]},
              "python": platform.python_version(), "pandas": version("pandas"),
              "individual_exports": "local only; no customer identifiers; not for publication"}
    (directory / "investigation.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Listado local:", directory.relative_to(eda.ROOT) / "207_casos_negativos.csv")


if __name__ == "__main__":
    main()
