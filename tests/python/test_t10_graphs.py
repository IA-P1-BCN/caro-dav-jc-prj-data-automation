"""Sensitivity of T10's graph checker; fabricated series, no database or real identifiers.

David Lafuente (@davidlafuentem), assisted by OpenCode. Expected values are independent fixtures.
"""

from copy import deepcopy
import hashlib
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from probe_t10_dashboard import check_graphs


class Page:
    exception = []

    def __init__(self):
        self.dimension = 'vendedores'
        self.specs = [
            {'data': [{'name': 'Una compra', 'y': [2]}, {'name': 'Dos o más', 'y': [1]}]},
            {'data': [{'y': ['São Paulo *'], 'x': [10.00]}]},
            {'data': [{'x': ['2017-01-01', '2017-02-01', '2017-03-01'], 'y': [2, 0, 1]}]},
        ]
        self.rankings = {'vendedores': {'data': [{'y': ['synthetic1', 'synthetic2'], 'x': [10, 20]}]},
                         'categorias': {'data': [{'y': ['alpha', 'beta'], 'x': [15, 30]}]}}

    def get(self, kind):
        assert kind == 'plotly_chart'
        return [SimpleNamespace(proto=SimpleNamespace(spec=json.dumps(spec)))
                for spec in self.specs + [self.rankings[self.dimension]]]

    def radio(self, *, key):
        assert key == 'dimension'
        def set_value(value):
            self.dimension = value
            return self
        return SimpleNamespace(value=self.dimension, set_value=set_value)

    def run(self):
        return self


EXPECTED = {'people': {'Una compra': 2, 'Dos o más': 1}, 'states': [['SP', '10.00']],
            'months': [['2017-01', 2], ['2017-03', 1]], 'calendar': ['2017-01', '2017-03'],
            'sellers': [[hashlib.sha256(key.encode()).hexdigest(), str(value), rank]
                        for key, value, rank in (('synthetic1', 10, 2), ('synthetic2', 20, 1))],
            'categories': [['alpha', '15.00', 2], ['beta', '30.00', 1]]}


class GraphCheckerTests(unittest.TestCase):
    def setUp(self):
        self.labels = patch.dict('sys.modules', {'config': SimpleNamespace(ESTADOS_BRASIL={'SP': 'São Paulo'})})
        self.labels.start()
        self.addCleanup(self.labels.stop)
        self.page, self.expected = Page(), deepcopy(EXPECTED)

    def test_correct_series_including_zero_month_and_both_rankings_pass(self):
        check_graphs(self.page, self.expected)
        self.assertEqual(self.page.dimension, 'categorias')

    def test_wrong_customer_series_fails_for_that_reason(self):
        self.page.specs[0]['data'][0]['y'] = [99]
        with self.assertRaisesRegex(AssertionError, 'Customer series'):
            check_graphs(self.page, self.expected)

    def test_wrong_geography_amount_fails_for_that_reason(self):
        self.page.specs[1]['data'][0]['x'] = [11.00]
        with self.assertRaisesRegex(AssertionError, 'Geography series'):
            check_graphs(self.page, self.expected)

    def test_missing_zero_month_fails_for_that_reason(self):
        self.page.specs[2]['data'][0] = {'x': ['2017-01-01', '2017-03-01'], 'y': [2, 1]}
        with self.assertRaisesRegex(AssertionError, 'Monthly series'):
            check_graphs(self.page, self.expected)

    def test_wrong_seller_amount_fails_for_that_reason(self):
        self.page.rankings['vendedores']['data'][0]['x'][0] = 9
        with self.assertRaisesRegex(AssertionError, 'vendedores ranking differs'):
            check_graphs(self.page, self.expected)

    def test_wrong_category_amount_fails_after_switching_dimension(self):
        self.page.rankings['categorias']['data'][0]['x'][0] = 14
        with self.assertRaisesRegex(AssertionError, 'categorias ranking differs'):
            check_graphs(self.page, self.expected)

    def test_seller_tie_in_wrong_key_order_fails(self):
        self.page.rankings['vendedores']['data'][0] = {'y': ['synthetic1', 'synthetic2'], 'x': [10, 10]}
        self.expected['sellers'] = [[hashlib.sha256(key.encode()).hexdigest(), '10.00', rank]
                                    for key, rank in (('synthetic1', 1), ('synthetic2', 2))]
        with self.assertRaisesRegex(AssertionError, 'vendedores ranking differs'):
            check_graphs(self.page, self.expected)

    def test_missing_category_not_last_in_tie_fails(self):
        self.page.rankings['categorias']['data'][0] = {'y': ['alpha', 'Sin categoría'], 'x': [10, 10]}
        self.expected['categories'] = [['Sin categoría', '10.00', 2], ['alpha', '10.00', 1]]
        with self.assertRaisesRegex(AssertionError, 'categorias ranking differs'):
            check_graphs(self.page, self.expected)

    def test_correct_ties_and_missing_category_pass(self):
        self.page.rankings['vendedores']['data'][0] = {'y': ['synthetic2', 'synthetic1'], 'x': [10, 10]}
        self.expected['sellers'] = [[hashlib.sha256(key.encode()).hexdigest(), '10.00', rank]
                                    for key, rank in (('synthetic1', 1), ('synthetic2', 2))]
        self.page.rankings['categorias']['data'][0] = {'y': ['Sin categoría', 'alpha'], 'x': [10, 10]}
        self.expected['categories'] = [['Sin categoría', '10.00', 2], ['alpha', '10.00', 1]]
        check_graphs(self.page, self.expected)
