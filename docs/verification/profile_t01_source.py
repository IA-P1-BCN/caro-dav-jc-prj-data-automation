"""Read-only profiling of a local original Olist ZIP, not the production ETL.

David Lafuente (@davidlafuentem), assisted by OpenCode. No downloads or extraction.
Default: JSON to stdout. --check compares to a committed snapshot without writing.
Use python3 -B to avoid Python bytecode-cache writes for the shared helper import.
"""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from t01_values import read_installments, read_money


FILES = {
    'customers': ('olist_customers_dataset.csv', ['customer_id']),
    'orders': ('olist_orders_dataset.csv', ['order_id']),
    'order_items': ('olist_order_items_dataset.csv', ['order_id', 'order_item_id']),
    'order_payments': ('olist_order_payments_dataset.csv', ['order_id', 'payment_sequential']),
    'order_reviews': ('olist_order_reviews_dataset.csv', ['review_id', 'order_id']),
    'products': ('olist_products_dataset.csv', ['product_id']),
    'sellers': ('olist_sellers_dataset.csv', ['seller_id']),
    'geolocation': ('olist_geolocation_dataset.csv', []),
    'categoria_traduccion': ('product_category_name_translation.csv', ['product_category_name']),
}


def profile(path):
    tables, result = {}, {'zip_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'tables': {}}
    with zipfile.ZipFile(path) as archive:
        for name, (filename, keys) in FILES.items():
            raw = archive.read(filename)
            reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline=''))
            columns = reader.fieldnames
            nulls, key_counts, seen, records = Counter(), Counter(), set(), []
            count, exact_extra, missing_key = 0, 0, 0
            geo_prefixes = set()
            for row in reader:
                count += 1
                values = tuple(row[c] for c in columns)
                exact_extra += values in seen
                seen.add(values)
                nulls.update(c for c, value in row.items() if value is None or value == '')
                if keys:
                    key = tuple(row[k] for k in keys)
                    key_counts[key] += 1
                    missing_key += any(value is None or value == '' for value in key)
                if name == 'geolocation':
                    geo_prefixes.add(row['geolocation_zip_code_prefix'])
                else:
                    records.append(row)
            stats = {'file': filename, 'sha256': hashlib.sha256(raw).hexdigest(), 'rows': count,
                     'nulls': dict(nulls), 'key': keys, 'key_missing_rows': missing_key if keys else None,
                     'key_extra_rows': sum(n - 1 for n in key_counts.values()) if keys else None,
                     'exact_duplicate_extra_rows': exact_extra}
            if name == 'geolocation':
                stats['distinct_postal_prefixes'] = len(geo_prefixes)
            result['tables'][name] = stats
            tables[name] = records
            del seen, raw, key_counts

    orders = {r['order_id']: r for r in tables['orders']}
    customers = {r['customer_id']: r for r in tables['customers']}
    products = {r['product_id']: r for r in tables['products']}
    sellers = {r['seller_id'] for r in tables['sellers']}
    delivered = {k for k, r in orders.items() if r['order_status'] == 'delivered'}
    items, payments = defaultdict(list), defaultdict(list)
    for r in tables['order_items']:
        items[r['order_id']].append(r)
    for r in tables['order_payments']:
        payments[r['order_id']].append(r)
    missing_delivered_customers = any(orders[k]['customer_id'] not in customers for k in delivered)
    result['population'] = {
        'statuses': dict(Counter(r['order_status'] for r in orders.values())),
        'purchase_min': min((r['order_purchase_timestamp'] for r in orders.values()), default=None),
        'purchase_max': max((r['order_purchase_timestamp'] for r in orders.values()), default=None),
        'people_all': len({r['customer_unique_id'] for r in customers.values()}),
        'delivered_orders': len(delivered),
        # Do not publish a partial people count as complete, or fail before reporting orphans.
        'delivered_people': None if missing_delivered_customers else len({
            customers[orders[k]['customer_id']]['customer_unique_id'] for k in delivered}),
        'delivered_item_rows': sum(len(items[k]) for k in delivered),
        'delivered_payment_rows': sum(len(payments[k]) for k in delivered),
        'delivered_without_items': sum(not items[k] for k in delivered),
        'delivered_without_payments': sum(not payments[k] for k in delivered),
        'delivered_without_actual_date': sum(not orders[k]['order_delivered_customer_date'] for k in delivered),
        'delivered_without_estimated_date': sum(not orders[k]['order_estimated_delivery_date'] for k in delivered),
    }
    result['orphans'] = {
        'orders_customer': sum(r['customer_id'] not in customers for r in orders.values()),
        'items_order': sum(r['order_id'] not in orders for r in tables['order_items']),
        'items_product': sum(r['product_id'] not in products for r in tables['order_items']),
        'items_seller': sum(r['seller_id'] not in sellers for r in tables['order_items']),
        'payments_order': sum(r['order_id'] not in orders for r in tables['order_payments']),
        'reviews_order': sum(r['order_id'] not in orders for r in tables['order_reviews']),
    }
    result['amounts'] = {}
    for table, field in [('order_items', 'price'), ('order_items', 'freight_value'), ('order_payments', 'payment_value')]:
        values = [read_money(r[field], f'{FILES[table][0]}, CSV record {i}, field {field}')
                  for i, r in enumerate(tables[table], start=2)]
        result['amounts'][field] = {'negative': sum(v < 0 for v in values),
                                   'zero': sum(v == 0 for v in values),
                                   'sum_all': str(sum(values, Decimal('0.00')))}
    translation = {r['product_category_name'] for r in tables['categoria_traduccion']}
    result['categories'] = {
        'products_without_category': sum(not r['product_category_name'] for r in products.values()),
        'untranslated_product_counts': dict(Counter(r['product_category_name'] for r in products.values()
            if r['product_category_name'] and r['product_category_name'] not in translation)),
    }
    result['additional_checks'] = {
        'review_id_extra_rows': len(tables['order_reviews']) - len({r['review_id'] for r in tables['order_reviews']}),
        'order_product_groups_multiple': sum(n > 1 for n in Counter((r['order_id'], r['product_id'])
            for r in tables['order_items']).values()),
        'installments_zero': sum(read_installments(r['payment_installments'],
            f'{FILES["order_payments"][0]}, CSV record {i}, field payment_installments') == 0
            for i, r in enumerate(tables['order_payments'], start=2)),
        'payment_type_counts': dict(Counter(r['payment_type'] for r in tables['order_payments'])),
    }
    totals = {'products': Decimal('0.00'), 'freight': Decimal('0.00'),
              'payments': Decimal('0.00'), 'wrong_direct_join_payments': Decimal('0.00')}
    compared, mismatch, over_cent, late, excluded = 0, 0, 0, 0, 0
    for k in delivered:
        price = sum((Decimal(r['price']) for r in items[k]), Decimal('0.00'))
        freight = sum((Decimal(r['freight_value']) for r in items[k]), Decimal('0.00'))
        paid = sum((Decimal(r['payment_value']) for r in payments[k]), Decimal('0.00'))
        totals['products'] += price
        totals['freight'] += freight
        totals['payments'] += paid
        totals['wrong_direct_join_payments'] += paid * len(items[k])
        if items[k] and payments[k]:
            compared += 1
            diff = paid - price - freight
            mismatch += diff != 0
            over_cent += abs(diff) > Decimal('.01')
        row = orders[k]
        if not row['order_delivered_customer_date'] or not row['order_estimated_delivery_date']:
            excluded += 1
            continue
        actual = datetime.fromisoformat(row['order_delivered_customer_date'])
        estimated = datetime.fromisoformat(row['order_estimated_delivery_date'])
        purchase = datetime.fromisoformat(row['order_purchase_timestamp'])
        if actual < purchase or estimated.date() < purchase.date():
            excluded += 1
        else:
            late += actual.date() > estimated.date()
    result['delivered_totals'] = {k: str(v) for k, v in totals.items()}
    result['diagnostics'] = {'compared_orders': compared, 'payment_product_freight_mismatches': mismatch,
        'mismatches_over_one_cent': over_cent, 'late_orders': late, 'excluded_delay_dates': excluded}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zip', type=Path, help='Local original ZIP; never modified')
    parser.add_argument('--check', type=Path, help='Compare all observed results to JSON snapshot')
    args = parser.parse_args()
    try:
        result = profile(args.zip)
    except ValueError as error:
        raise SystemExit(f'FAIL: {error}; no complete profile emitted') from None
    if args.check:
        expected = json.loads(args.check.read_text(encoding='utf-8'))
        if result != expected:
            raise SystemExit('FAIL: source/hash/profile differs; investigate, do not overwrite snapshot blindly')
        print('OK: ZIP hash, nine CSV hashes and all aggregate profile checks match the snapshot.')
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
