"""Regression checks for T01 review; synthetic ZIPs only, never the real dataset.

David Lafuente (@davidlafuentem), assisted by OpenCode. Standard library only.
Run: python3 -B docs/verification/test_t01_regressions.py
"""

import copy
import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from check_t01_examples import evaluate, main as check_examples
from profile_t01_source import FILES, profile
from t01_values import read_money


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
                            'payment_installments': '1', 'payment_value': '10.00',
                            'payment_type': 'credit_card'}],
        'order_reviews': [{'order_id': 'O1', 'review_id': 'R1'}],
        'products': [{'product_id': 'PR1', 'product_category_name': 'livros'}],
        'sellers': [{'seller_id': 'S1'}],
        'geolocation': [{'geolocation_zip_code_prefix': '01000'}],
        'categoria_traduccion': [{'product_category_name': 'livros'}],
    }


def write_synthetic_zip(path, rows, overrides=None):
    headers = source_rows()
    with zipfile.ZipFile(path, 'w') as archive:
        for name, (filename, _) in FILES.items():
            text = io.StringIO(newline='')
            writer = csv.DictWriter(text, fieldnames=list(headers[name][0]))
            writer.writeheader()
            writer.writerows(rows[name])
            archive.writestr(filename, (overrides or {}).get(name, text.getvalue()))


def profile_synthetic(rows, overrides=None):
    with tempfile.TemporaryDirectory(prefix='olist-t01-regression-') as directory:
        path = Path(directory) / 'synthetic.zip'
        write_synthetic_zip(path, rows, overrides)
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

    def test_fractional_cent_is_rejected_before_example_sum(self):
        case = next(c for c in self.examples['cases'] if c['name'] == 'last_day')
        for table, field in [('items', 'price'), ('items', 'freight'), ('payments', 'value')]:
            with self.subTest(table=table, field=field):
                data = copy.deepcopy(self.examples)
                next(r for r in data[table] if r['order'] == 'O2')[field] = '0.005'
                with self.assertRaisesRegex(ValueError, 'more than two decimal places'):
                    evaluate(data, case)

    def test_invalid_money_is_not_repaired_or_coerced(self):
        for raw in ('', None, 'NaN', 'Infinity', '-Infinity', 'text', '1e2', '1.000'):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(ValueError, 'test-field'):
                    read_money(raw, 'test-field')

    def test_explicit_empty_states_are_not_unrestricted(self):
        case = next(c for c in self.examples['cases'] if c['name'] == 'all')
        self.assertEqual(evaluate(self.examples, dict(case, states=None))['orders'], 6)
        actual = evaluate(self.examples, dict(case, states=[]))
        self.assertEqual(actual['orders'], 0)
        self.assertIsNone(actual['payments'])

    def test_summary_uses_the_number_of_cases_actually_executed(self):
        data = copy.deepcopy(self.examples)
        data['cases'].append(dict(data['cases'][0], name='eighth_case'))
        output = io.StringIO()
        with patch('check_t01_examples.Path.read_text', return_value=json.dumps(data)):
            with redirect_stdout(output):
                check_examples()
        self.assertIn('PASS eighth_case:', output.getvalue())
        self.assertIn('OK: 8 acceptance scenarios', output.getvalue())
        self.assertNotIn('OK: 7 acceptance scenarios', output.getvalue())

    def test_invalid_source_money_has_file_record_and_field(self):
        for table, field in [('order_items', 'price'), ('order_items', 'freight_value'),
                             ('order_payments', 'payment_value')]:
            for value in ('', None, '0.005', 'NaN'):
                with self.subTest(table=table, field=field, value=value):
                    rows = source_rows()
                    rows[table][0][field] = value
                    with self.assertRaisesRegex(ValueError, f'{FILES[table][0]}, CSV record 2, field {field}'):
                        profile_synthetic(rows)

    def test_invalid_installments_have_file_record_and_field(self):
        for value in ('', None, '1.5', '-1', 'text'):
            with self.subTest(value=value):
                rows = source_rows()
                rows['order_payments'][0]['payment_installments'] = value
                with self.assertRaisesRegex(ValueError, 'olist_order_payments_dataset.csv, CSV record 2, field payment_installments'):
                    profile_synthetic(rows)

    def test_profile_cli_reports_invalid_value_without_partial_json_or_traceback(self):
        with tempfile.TemporaryDirectory(prefix='olist-t01-cli-') as directory:
            path = Path(directory) / 'synthetic.zip'
            rows = source_rows()
            rows['order_payments'][0]['payment_value'] = ''
            write_synthetic_zip(path, rows)
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            result = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('profile_t01_source.py')),
                                     str(path)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')
            self.assertIn('FAIL:', result.stderr)
            self.assertIn('CSV record 2, field payment_value', result.stderr)
            self.assertNotIn('Traceback', result.stderr)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_undefined_geolocation_key_is_not_reported_as_passed(self):
        stats = profile_synthetic(source_rows())['tables']['geolocation']
        self.assertEqual(stats['key'], [])
        self.assertIsNone(stats['key_missing_rows'])
        self.assertIsNone(stats['key_extra_rows'])
        self.assertEqual(stats['rows'], 1)

    def test_short_csv_row_counts_missing_fields_and_key(self):
        # review_id is absent, not an explicit empty trailing field.
        result = profile_synthetic(source_rows(), {'order_reviews': 'order_id,review_id\nO1\n'})
        stats = result['tables']['order_reviews']
        self.assertEqual(stats['nulls']['review_id'], 1)
        self.assertEqual(stats['key_missing_rows'], 1)

    def test_short_numeric_row_fails_with_context(self):
        raw = 'order_id,payment_sequential,payment_installments,payment_value,payment_type\nO1,1,1\n'
        with self.assertRaisesRegex(ValueError, 'CSV record 2, field payment_value'):
            profile_synthetic(source_rows(), {'order_payments': raw})

    def test_payment_types_are_observed_not_hardcoded(self):
        rows = source_rows()
        rows['order_payments'].extend([
            dict(rows['order_payments'][0], payment_sequential='2', payment_type='not_defined'),
            dict(rows['order_payments'][0], payment_sequential='3', payment_type='new_code'),
        ])
        counts = profile_synthetic(rows)['additional_checks']['payment_type_counts']
        self.assertEqual(counts, {'credit_card': 1, 'not_defined': 1, 'new_code': 1})


if __name__ == '__main__':
    unittest.main(verbosity=2)
