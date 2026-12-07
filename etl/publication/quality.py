"""Validate native extracted tables without repair, deduplication or rounding.

David Lafuente (@davidlafuentem), assisted by OpenCode. Caller supplies an independent
source reference; the MySQL adapter reads independent evidence within T05's snapshot.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import re

from docs.verification.t01_values import read_money

from .contract import Contract, load_contract


class QualityError(ValueError):
    """Controlled message without individual values or identifiers."""


@dataclass(frozen=True)
class SourceReference:
    counts: dict[str, int]
    totals: dict[str, Decimal | None]
    foreign_key_errors: int
    hashes: dict[str, str]
    kind: str  # 'synthetic' in fixtures, 'mysql' in the integrated read-only adapter
    snapshot: dict | None = None


@dataclass(frozen=True)
class Validated:
    rows: dict[str, tuple[tuple, ...]]
    counts: dict[str, int]
    totals: dict[str, Decimal | None]
    warnings: dict[str, int]
    source: SourceReference
    contract: Contract


def _value(value, field, location):
    if value is None or value == '':
        if not field.nullable:
            raise QualityError(f'{location}: required value missing.')
        return None
    if field.kind == 'texto':
        if not isinstance(value, str) or not value.strip():
            raise QualityError(f'{location}: expected nonblank text.')
    elif field.kind == 'fecha-hora':
        if not isinstance(value, datetime) or value.tzinfo is not None or value.microsecond:
            raise QualityError(f'{location}: expected native naive datetime at second precision.')
    elif field.kind == 'entero':
        if type(value) is not int:
            raise QualityError(f'{location}: expected native integer, not coercion.')
    elif field.kind == 'decimal BRL':
        if not isinstance(value, Decimal):
            raise QualityError(f'{location}: expected Decimal; float is not accepted.')
        try:
            read_money(str(value), location)
        except ValueError:
            raise QualityError(f'{location}: invalid exact monetary precision/notation.') from None
    if field.rule.startswith('Mayor que cero') and value <= 0:
        raise QualityError(f'{location}: must be greater than zero.')
    if field.rule.startswith('Mayor o igual que cero') and (
        value < 0 or (isinstance(value, Decimal) and value.is_signed())
    ):
        raise QualityError(f'{location}: must be nonnegative.')
    return value


def validate(tables, reference, contract=None):
    contract = contract or load_contract()
    if not isinstance(reference, SourceReference) or reference.kind not in {'synthetic', 'mysql'}:
        raise QualityError('Independent source evidence is required.')
    if type(reference.foreign_key_errors) is not int or reference.foreign_key_errors != 0:
        raise QualityError('Source customer/product/seller references have not passed.')
    if not reference.hashes or any(
        not isinstance(name, str) or not re.fullmatch(r'[a-zA-Z0-9_-]+\.[a-zA-Z0-9]+', name)
        or not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest)
        for name, digest in reference.hashes.items()
    ):
        raise QualityError('Source fingerprints must be identified without personal paths.')
    if set(tables) != set(contract.schemas):
        raise QualityError('Exactly the three contracted tables are required.')
    checked, records, counts, totals = {}, {}, {}, {}
    for dataset, schema in contract.schemas.items():
        table = tables[dataset]
        if tuple(table.columns) != schema.columns:
            raise QualityError(f'{dataset}: column names/order differ from T01.')
        rows, seen = [], set()
        for position, row in enumerate(table.rows, start=1):
            if len(row) != len(schema.fields):
                raise QualityError(f'{dataset}, row {position}: unexpected width.')
            values = tuple(_value(value, field, f'{dataset}, row {position}, {field.name}')
                           for value, field in zip(row, schema.fields, strict=True))
            record = dict(zip(schema.columns, values, strict=True))
            key = tuple(record[column] for column in schema.keys)
            if key in seen:
                raise QualityError(f'{dataset}: duplicate key; no row was discarded.')
            seen.add(key)
            rows.append((key, values, record))
        rows.sort(key=lambda entry: entry[0])
        checked[dataset] = tuple(entry[1] for entry in rows)
        records[dataset] = [entry[2] for entry in rows]
        counts[dataset] = len(rows)
        for field in schema.fields:
            if field.kind == 'decimal BRL':
                totals[f'{dataset}.{field.name}'] = (sum((entry[2][field.name] for entry in rows), Decimal(0))
                                                     if rows else None)
    if (set(reference.counts) != set(counts) or any(type(n) is not int or n < 0 for n in reference.counts.values())
            or reference.counts != counts):
        raise QualityError('Output row counts differ from the independent source reference.')
    if (set(reference.totals) != set(totals)
            or any(value is not None and (not isinstance(value, Decimal) or not value.is_finite())
                   for value in reference.totals.values()) or reference.totals != totals):
        raise QualityError('Output amounts differ from the same concepts in the independent source.')
    orders = {row['order_id']: row for row in records['pedidos']}
    for row in orders.values():
        if row['order_status'] != contract.population or row['customer_state'] not in contract.states:
            raise QualityError('Order population or customer state violates T01.')
    for dataset in ('articulos', 'pagos'):
        if any(row['order_id'] not in orders for row in records[dataset]):
            raise QualityError(f'{dataset}: reference to absent order.')
    item_orders = {row['order_id'] for row in records['articulos']}
    if set(orders) != item_orders:
        raise QualityError('An order has no item; publication blocked.')

    warnings = defaultdict(int)
    paid_orders = {row['order_id'] for row in records['pagos']}
    warnings['pedidos_sin_pago'] = len(set(orders) - paid_orders)
    for row in orders.values():
        actual, estimated, purchase = (row[name] for name in (
            'order_delivered_customer_date', 'order_estimated_delivery_date', 'order_purchase_timestamp'))
        if actual is None or estimated is None or actual < purchase or estimated.date() < purchase.date():
            warnings['pedidos_excluidos_retrasos'] += 1
    costs, payments = defaultdict(lambda: Decimal(0)), defaultdict(lambda: Decimal(0))
    for row in records['articulos']:
        costs[row['order_id']] += row['price'] + row['freight_value']
        if row['product_category_name'] is None:
            warnings['articulos_sin_categoria'] += 1
            if row['product_category_name_english'] is not None:
                warnings['traduccion_sin_categoria'] += 1
        elif row['product_category_name_english'] is None:
            warnings['articulos_sin_traduccion'] += 1
    for row in records['pagos']:
        payments[row['order_id']] += row['payment_value']
        if row['payment_installments'] == 0:
            warnings['pagos_con_cuotas_cero'] += 1
        if row['payment_type'] not in contract.payment_codes or row['payment_type'] == contract.undefined_payment_code:
            warnings['pagos_tipo_no_definido'] += 1
        if row['payment_value'] == 0:
            warnings['pagos_cero'] += 1
    warnings['diferencias_pagos_productos_flete'] = sum(payments[key] != costs[key] for key in paid_orders)
    return Validated(checked, counts, totals, {key: value for key, value in warnings.items() if value},
                     reference, contract)
