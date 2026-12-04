"""Read-only Olist extraction check in a dedicated disposable database, not T06.

David Lafuente (@davidlafuentem), assisted by OpenCode. Only aggregates leave this process.
"""

from datetime import datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, '/app/etl')
from src.extraction import Settings, connect_mysql, extract, load_queries


def main():
    if os.environ.get('T05_OLIST_DISPOSABLE') != '1' or os.environ.get('MYSQL_DATABASE') != 'olist':
        raise SystemExit('Only the explicitly isolated Olist test database is allowed.')
    reference = json.loads(Path('/review/docs/evidence/olist-profile.json').read_text())
    settings = Settings.from_env(os.environ)
    queries = load_queries('/review/queries')
    tables = extract(settings, queries)
    orders, items, payments = (tables[name] for name in ('pedidos', 'articulos', 'pagos'))
    order_index = {name: orders.columns.index(name) for name in orders.columns}
    item_index = {name: items.columns.index(name) for name in items.columns}
    pay_index = {name: payments.columns.index(name) for name in payments.columns}
    ids = {row[order_index['order_id']] for row in orders.rows}
    people = {row[order_index['customer_unique_id']] for row in orders.rows}
    paid_ids = {row[pay_index['order_id']] for row in payments.rows}
    assert len(ids) == len(orders.rows), 'Duplicate extracted order keys.'
    assert len({(r[item_index['order_id']], r[item_index['order_item_id']]) for r in items.rows}) == len(items.rows), 'Duplicate item keys.'
    assert len({(r[pay_index['order_id']], r[pay_index['payment_sequential']]) for r in payments.rows}) == len(payments.rows), 'Duplicate payment keys.'
    assert all(r[order_index['order_status']] == 'delivered' for r in orders.rows), 'Unexpected population.'
    assert all(r[item_index['order_id']] in ids for r in items.rows), 'Item outside extracted orders.'
    assert paid_ids <= ids, 'Payment outside extracted orders.'
    assert all(isinstance(r[order_index['order_purchase_timestamp']], datetime) for r in orders.rows), 'Non-native purchase dates.'
    assert all(isinstance(r[item_index[c]], Decimal) for r in items.rows for c in ('price', 'freight_value')), 'Non-decimal item money.'
    assert all(isinstance(r[pay_index['payment_value']], Decimal) for r in payments.rows), 'Non-decimal payment money.'

    products = sum((r[item_index['price']] for r in items.rows), Decimal(0))
    freight = sum((r[item_index['freight_value']] for r in items.rows), Decimal(0))
    paid = sum((r[pay_index['payment_value']] for r in payments.rows), Decimal(0))
    observed = (len(orders.rows), len(people), len(items.rows), products, freight,
                len(payments.rows), len(paid_ids), paid)
    # Independent test oracle: aggregates directly on source tables, without executing
    # the production joins or combining item rows with payment rows.
    connection = connect_mysql(settings)
    cursor = connection.cursor()
    try:
        cursor.execute('''
SELECT
 (SELECT COUNT(*) FROM orders WHERE order_status='delivered'),
 (SELECT COUNT(DISTINCT customer_unique_id) FROM customers
  WHERE customer_id IN (SELECT customer_id FROM orders WHERE order_status='delivered')),
 (SELECT COUNT(*) FROM order_items WHERE order_id IN (SELECT order_id FROM orders WHERE order_status='delivered')),
 (SELECT SUM(price) FROM order_items WHERE order_id IN (SELECT order_id FROM orders WHERE order_status='delivered')),
 (SELECT SUM(freight_value) FROM order_items WHERE order_id IN (SELECT order_id FROM orders WHERE order_status='delivered')),
 (SELECT COUNT(*) FROM order_payments WHERE order_id IN (SELECT order_id FROM orders WHERE order_status='delivered')),
 (SELECT COUNT(DISTINCT order_id) FROM order_payments WHERE order_id IN (SELECT order_id FROM orders WHERE order_status='delivered')),
 (SELECT SUM(payment_value) FROM order_payments WHERE order_id IN (SELECT order_id FROM orders WHERE order_status='delivered'))
''')
        assert observed == tuple(cursor.fetchone()), 'ETL differs from independent source totals.'
        for table, stats in reference['tables'].items():
            # Names come from the versioned T01 reference, never external input.
            cursor.execute(f'SELECT COUNT(*) FROM `{table}`')
            assert cursor.fetchone()[0] == stats['rows'], 'Imported source row count differs from T01.'
        cursor.execute('SHOW GRANTS FOR CURRENT_USER')
        grants = [row[0].upper() for row in cursor.fetchall()]
        assert any('GRANT SELECT ON `OLIST`.*' in value for value in grants), 'Expected SELECT-only schema grant.'
        assert all(value.startswith('GRANT USAGE ON *.*') or value.startswith('GRANT SELECT ON `OLIST`.*')
                   for value in grants), 'Unexpected privilege granted to ETL reader.'
    finally:
        cursor.close()
        connection.rollback()
        connection.close()

    population, totals = reference['population'], reference['delivered_totals']
    expected = (population['delivered_orders'], population['delivered_people'], population['delivered_item_rows'],
                Decimal(totals['products']), Decimal(totals['freight']), population['delivered_payment_rows'],
                population['delivered_orders'] - population['delivered_without_payments'], Decimal(totals['payments']))
    assert observed == expected, 'ETL differs from recorded T01 evidence for these verified CSVs.'
    assert len(ids - paid_ids) == population['delivered_without_payments'], 'Missing payments were not preserved.'
    print(json.dumps({
        'status': 'passed', 'olist_data': True, 'published': False,
        'rows': {name: len(table.rows) for name, table in tables.items()},
        'people': len(people), 'missing_payment_orders': len(ids - paid_ids),
        'products_BRL': format(products, '.2f'), 'freight_BRL': format(freight, '.2f'),
        'payments_BRL': format(paid, '.2f'),
        'checks': ['native-decimals-and-datetimes', 'unique-keys', 'delivered-population',
                   'independent-source-totals', 'T01-reference', 'nine-imported-row-counts',
                   'missing-payment-preserved', 'SELECT-only-account'],
    }))


if __name__ == '__main__':
    main()
