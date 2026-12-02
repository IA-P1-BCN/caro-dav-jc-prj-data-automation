"""Regression checks for T01 review; synthetic ZIPs only, never the real dataset.

David Lafuente (@davidlafuentem), assisted by OpenCode. Standard library only.
Run: python3 -B docs/verification/test_t01_regressions.py
"""

import copy
import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_t01_examples import evaluate
from profile_t01_source import FILES, profile


def source_rows():
    """Minimal source-shaped rows with the fields the diagnostic script reads."""
    return {
        'customers': [{'customer_id': 'C1', 'customer_unique_id': 'P1'}],
        'orders': [{
            'order_id': 'O1', 'customer_id': 'C1', 'order_status': 'delivered',
            'order_purchase_timestamp': '2017-01-01 10:00:00',
            'order_delivered_customer_date': '2017-01-02 12:00:00',
            'order_estimated_delivery_date': '2017-01-03 00:00:00',
        }],
        'order_items': [{'order_id': 'O1', 'order_item_id': '1', 'product_id': 'PR1',
                         'seller_id': 'S1', 'price': '10.00', 'freight_value': '0.00'}],
        'order_payments': [{'order_id': 'O1', 'payment_sequential': '1',
                            'payment_installments': '1', 'payment_value': '10.00'}],
        'order_reviews': [{'order_id': 'O1', 'review_id': 'R1'}],
        'products': [{'product_id': 'PR1', 'product_category_name': 'livros'}],
        'sellers': [{'seller_id': 'S1'}],
        'geolocation': [{'geolocation_zip_code_prefix': '01000'}],
        'categoria_traduccion': [{'product_category_name': 'livros'}],
    }


def profile_synthetic(rows):
    headers = source_rows()
    with tempfile.TemporaryDirectory(prefix='olist-t01-regression-') as directory:
        path = Path(directory) / 'synthetic.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            for name, (filename, _) in FILES.items():
                text = io.StringIO(newline='')
                writer = csv.DictWriter(text, fieldnames=list(headers[name][0]))
                writer.writeheader()
                writer.writerows(rows[name])
                archive.writestr(filename, text.getvalue())
        return profile(path)


class T01ReviewRegressions(unittest.TestCase):
    def setUp(self):
        self.examples = json.loads(Path(__file__).with_name('t01_examples.json').read_text(encoding='utf-8'))

    def test_empty_selection_has_no_monetary_values(self):
        case = next(c for c in self.examples['cases'] if c['name'] == 'empty')
        actual = evaluate(self.examples, case)
        self.assertEqual(actual['orders'], 0)
        for field in ('payments', 'products', 'freight'):
            self.assertIsNone(actual[field])

    def test_existing_free_freight_is_zero_not_missing(self):
        data = copy.deepcopy(self.examples)
        case = next(c for c in data['cases'] if c['name'] == 'last_day')
        for row in data['items']:
            row['freight'] = '0.00'
        actual = evaluate(data, case)
        self.assertEqual(actual['orders'], 1)
        self.assertEqual(actual['freight'], '0.00')
        self.assertEqual(actual['products'], '40.00')

    def test_complete_source_has_complete_people_count(self):
        result = profile_synthetic(source_rows())
        self.assertEqual(result['population']['delivered_people'], 1)
        self.assertEqual(result['orphans']['orders_customer'], 0)
        self.assertEqual(result['amounts']['payment_value']['sum_all'], '10.00')

    def test_missing_customer_is_reported_without_partial_people_count(self):
        rows = source_rows()
        orphan = dict(rows['orders'][0], order_id='O2', customer_id='MISSING')
        rows['orders'].append(orphan)
        result = profile_synthetic(rows)
        self.assertEqual(result['population']['delivered_orders'], 2)
        self.assertEqual(result['orphans']['orders_customer'], 1)
        self.assertIsNone(result['population']['delivered_people'])

    def test_empty_payments_have_decimal_zero_and_missing_coverage(self):
        rows = source_rows()
        rows['order_payments'] = []
        result = profile_synthetic(rows)
        self.assertEqual(result['amounts']['payment_value']['sum_all'], '0.00')
        self.assertEqual(result['tables']['order_payments']['rows'], 0)
        self.assertEqual(result['population']['delivered_without_payments'], 1)
        # This is the diagnostic sum of an empty source table, not a dashboard KPI.
        self.assertEqual(result['delivered_totals']['payments'], '0.00')

    def test_all_empty_source_tables_are_profiled_without_crashing(self):
        result = profile_synthetic({name: [] for name in FILES})
        self.assertIsNone(result['population']['purchase_min'])
        self.assertIsNone(result['population']['purchase_max'])
        self.assertEqual(result['population']['delivered_orders'], 0)
        self.assertEqual(result['population']['delivered_people'], 0)
        for stats in result['amounts'].values():
            self.assertEqual(stats['sum_all'], '0.00')


if __name__ == '__main__':
    unittest.main(verbosity=2)
