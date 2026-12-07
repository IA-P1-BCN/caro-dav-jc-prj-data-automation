"""Independent synthetic acceptance and failure tests for the T06 core.

David Lafuente (@davidlafuentem), assisted by OpenCode. No MySQL or real Olist data.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from etl.publication.contract import ContractError, ROOT, SPEC, load_contract
from etl.publication.quality import QualityError, SourceReference, validate
from etl.publication.store import PublicationError, PublisherBusy, publish, resolve


@dataclass
class Table:
    columns: tuple
    rows: list


def fixture():
    path = ROOT / 'docs/verification/t01_examples.json'
    source = json.loads(path.read_bytes())
    native = {'pedidos': [], 'articulos': [], 'pagos': []}
    def date(raw):
        return datetime.fromisoformat(raw) if raw else None
    for row in source['orders']:
        native['pedidos'].append(dict(zip(load_contract().schemas['pedidos'].columns, (
            row['id'], row['person'], row['state'], 'delivered', date(row['purchase']),
            date(row['actual']), date(row['estimated'])), strict=True)))
    for row in source['items']:
        native['articulos'].append(dict(zip(load_contract().schemas['articulos'].columns, (
            row['order'], row['item'], row['product'], row['seller'], row['category'], row['english'],
            Decimal(row['price']), Decimal(row['freight'])), strict=True)))
    for row in source['payments']:
        native['pagos'].append(dict(zip(load_contract().schemas['pagos'].columns, (
            row['order'], row['sequence'], 'credit_card', row['installments'], Decimal(row['value'])), strict=True)))
    contract = load_contract()
    tables = {name: Table(schema.columns, [list(record[c] for c in schema.columns) for record in native[name]])
              for name, schema in contract.schemas.items()}
    # Hand-calculated T01 acceptance expectations, not calculated from validator output.
    reference = SourceReference({'pedidos': 6, 'articulos': 7, 'pagos': 7}, {
        'articulos.price': Decimal('330.00'), 'articulos.freight_value': Decimal('33.00'),
        'pagos.payment_value': Decimal('297.00')}, 0,
        {'t01_examples.json': hashlib.sha256(path.read_bytes()).hexdigest()}, 'synthetic')
    return tables, reference


def change(tables, dataset, column, value, row=0):
    tables[dataset].rows[row][tables[dataset].columns.index(column)] = value


class QualityTests(unittest.TestCase):
    def test_contract_comes_from_reviewed_t01(self):
        contract = load_contract()
        self.assertEqual(len(contract.states), 27)
        self.assertEqual(contract.schemas['articulos'].keys, ('order_id', 'order_item_id'))
        self.assertEqual(contract.sha256, hashlib.sha256(SPEC.read_bytes()).hexdigest())
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'spec.md'
            original = SPEC.read_text(encoding='utf-8')
            self.assertIn('versión **1**', original)
            modified = original.replace('versión **1**', 'versión **2**')
            self.assertNotEqual(modified, original, 'The fixture must really change the contract version')
            path.write_text(modified, encoding='utf-8')
            self.assertNotEqual(path.read_bytes(), SPEC.read_bytes())
            with self.assertRaises(ContractError):
                load_contract(path)

    def test_legacy_encoding_can_silently_leave_a_negative_fixture_unchanged(self):
        # Reproduce Windows' legacy encoding boundary without relying on this host's locale.
        original = SPEC.read_bytes()
        wrong_text = original.decode('cp1252')
        unchanged = wrong_text.replace('versión **1**', 'versión **2**').encode('cp1252')
        self.assertEqual(unchanged, original)
        corrected = original.decode('utf-8').replace('versión **1**', 'versión **2**').encode('utf-8')
        self.assertNotEqual(corrected, original)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'spec.md'
            path.write_bytes(corrected)
            with self.assertRaisesRegex(ContractError, 'another T01 version'):
                load_contract(path)

    def test_acceptance_preserves_counts_money_and_warnings(self):
        result = validate(*fixture())
        self.assertEqual(result.counts, {'pedidos': 6, 'articulos': 7, 'pagos': 7})
        self.assertEqual(result.totals['pagos.payment_value'], Decimal('297.00'))
        self.assertEqual(result.warnings, {'pedidos_sin_pago': 1, 'pedidos_excluidos_retrasos': 2,
                                         'articulos_sin_categoria': 1, 'articulos_sin_traduccion': 1,
                                         'pagos_cero': 1})

    def test_native_types_and_ranges_block_without_repair(self):
        cases = [('articulos', 'price', Decimal('0.00'), 'greater than zero'),
                 ('articulos', 'price', Decimal('-1.00'), 'greater than zero'),
                 ('articulos', 'price', 10.0, 'expected Decimal'),
                 ('articulos', 'price', Decimal('10.001'), 'precision/notation'),
                 ('articulos', 'price', Decimal('NaN'), 'precision/notation'),
                 ('articulos', 'price', Decimal('Infinity'), 'precision/notation'),
                 ('articulos', 'price', Decimal('1E+2'), 'precision/notation'),
                 ('articulos', 'order_item_id', 0, 'greater than zero'),
                 ('articulos', 'order_item_id', True, 'expected native integer'),
                 ('pagos', 'payment_sequential', -1, 'greater than zero'),
                 ('pagos', 'payment_installments', -1, 'nonnegative'),
                 ('articulos', 'freight_value', Decimal('-1'), 'nonnegative'),
                 ('pagos', 'payment_value', Decimal('-1'), 'nonnegative'),
                 ('pedidos', 'order_id', '', 'required value missing'),
                 ('pedidos', 'order_purchase_timestamp', '2017-01-01 00:00:00', 'native naive datetime'),
                 ('pedidos', 'order_status', 'canceled', 'population or customer state'),
                 ('pedidos', 'customer_state', 'XX', 'population or customer state')]
        for dataset, column, value, message in cases:
            with self.subTest(dataset=dataset, column=column, value=str(value)):
                tables, reference = fixture()
                change(tables, dataset, column, value)
                with self.assertRaisesRegex(QualityError, message):
                    validate(tables, reference)
                self.assertEqual(str(tables[dataset].rows[0][tables[dataset].columns.index(column)]), str(value))

    def test_signed_zero_is_blocked_before_reconciliation_without_normalizing(self):
        for dataset, column in (('articulos', 'freight_value'), ('pagos', 'payment_value')):
            for value in (Decimal('-0'), Decimal('-0.00')):
                with self.subTest(dataset=dataset, column=column, value=str(value)):
                    tables, reference = fixture()
                    change(tables, dataset, column, value)
                    with self.assertRaisesRegex(QualityError, 'nonnegative'):
                        validate(tables, reference)
                    self.assertTrue(tables[dataset].rows[0][tables[dataset].columns.index(column)].is_signed())

    def test_numeric_constraints_are_checked_before_reconciliation(self):
        for dataset, column, value, message in (
            ('articulos', 'price', Decimal('0'), 'greater than zero'),
            ('articulos', 'order_item_id', 0, 'greater than zero'),
            ('pagos', 'payment_installments', -1, 'nonnegative'),
        ):
            tables, reference = fixture()
            change(tables, dataset, column, value)
            with self.assertRaisesRegex(QualityError, message):
                validate(tables, reference)

    def test_duplicate_keys_block_for_each_table(self):
        for name in load_contract().schemas:
            tables, reference = fixture()
            tables[name].rows.append(tables[name].rows[0][:])
            with self.assertRaisesRegex(QualityError, 'duplicate key'):
                validate(tables, reference)

    def test_schema_order_and_width_block(self):
        for mutation in ('order', 'width', 'missing'):
            tables, reference = fixture()
            if mutation == 'order':
                tables['pedidos'].columns = tuple(reversed(tables['pedidos'].columns))
            elif mutation == 'width':
                tables['pedidos'].rows[0].append('extra')
            else:
                del tables['pagos']
            with self.assertRaises(QualityError):
                validate(tables, reference)

    def test_orphan_and_order_without_items_block(self):
        tables, reference = fixture()
        change(tables, 'pagos', 'order_id', 'missing')
        with self.assertRaisesRegex(QualityError, 'absent order'):
            validate(tables, reference)
        tables, reference = fixture()
        change(tables, 'articulos', 'order_id', 'O2', row=3)  # O3 loses its only item; key remains unique.
        change(tables, 'articulos', 'order_item_id', 2, row=3)
        with self.assertRaisesRegex(QualityError, 'no item'):
            validate(tables, reference)

    def test_independent_source_is_required(self):
        tables, reference = fixture()
        for invalid in (None, replace(reference, foreign_key_errors=1),
                        replace(reference, counts={**reference.counts, 'pagos': 8}),
                        replace(reference, totals={**reference.totals, 'pagos.payment_value': Decimal('298')}),
                        replace(reference, hashes={}), replace(reference, hashes={'/private/file.csv': 'a' * 64})):
            with self.assertRaises(QualityError):
                validate(tables, invalid)

    def test_warnings_do_not_drop_records(self):
        tables, reference = fixture()
        change(tables, 'pagos', 'payment_type', 'new_method')
        change(tables, 'pagos', 'payment_installments', 0)
        result = validate(tables, reference)
        self.assertEqual(result.warnings['pagos_tipo_no_definido'], 1)
        self.assertEqual(result.warnings['pagos_con_cuotas_cero'], 1)
        self.assertEqual(result.rows['pagos'][0][2], 'new_method')

    def test_empty_selection_has_headers_and_unknown_totals(self):
        tables, reference = fixture()
        for table in tables.values():
            table.rows.clear()
        reference = replace(reference, counts={key: 0 for key in reference.counts},
                            totals={key: None for key in reference.totals})
        result = validate(tables, reference)
        self.assertTrue(all(value is None for value in result.totals.values()))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='t06 synthetic ')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_first_publication_and_repeated_business_content(self):
        with self.assertRaises(PublicationError):
            resolve(self.root)
        publish(self.root, fixture, generation='one')
        first = resolve(self.root)
        publish(self.root, fixture, generation='two')
        self.assertEqual(resolve(self.root).files, first.files)
        self.assertEqual(first.generation, 'one')
        self.assertTrue((self.root / 'generaciones/one').is_dir())
        self.assertIn(b'297.00', json.dumps(first.manifest).encode())
        self.assertIn(b'10.00,1.00\n', first.files['articulos.csv'])

    def test_failed_validation_preserves_previous(self):
        publish(self.root, fixture, generation='one')
        before = (self.root / 'actual.json').read_bytes()
        def broken():
            tables, reference = fixture()
            change(tables, 'articulos', 'price', Decimal('0'))
            return tables, reference
        with self.assertRaises(QualityError):
            publish(self.root, broken, generation='broken')
        self.assertEqual((self.root / 'actual.json').read_bytes(), before)
        self.assertFalse((self.root / '.publicacion.lock').exists())

    def test_write_and_activation_failures_preserve_previous(self):
        publish(self.root, fixture, generation='one')
        before = resolve(self.root)
        for target in ('_write', 'os.replace'):
            with self.subTest(target=target):
                with patch('etl.publication.store.' + target, side_effect=OSError('synthetic failure')):
                    with self.assertRaises(OSError):
                        publish(self.root, fixture)
                self.assertEqual(resolve(self.root).generation, before.generation)
                self.assertEqual(resolve(self.root).files, before.files)

    def test_lock_excludes_writer_before_producer(self):
        (self.root / '.publicacion.lock').mkdir()
        with patch(__name__ + '.fixture') as producer:
            with self.assertRaises(PublisherBusy):
                publish(self.root, producer)
            producer.assert_not_called()
        self.assertTrue((self.root / '.publicacion.lock').is_dir())

    def test_concurrent_reader_and_second_writer(self):
        publish(self.root, fixture, generation='one')
        entered, release = threading.Event(), threading.Event()
        errors = []
        def producer():
            entered.set()
            if not release.wait(10):
                raise RuntimeError('Test release timed out')
            return fixture()
        def writer():
            try:
                publish(self.root, producer, generation='two')
            except Exception as error:
                errors.append(error)
        thread = threading.Thread(target=writer)
        thread.start()
        try:
            self.assertTrue(entered.wait(10))
            pinned = resolve(self.root)
            self.assertEqual(pinned.generation, 'one')
            with self.assertRaises(PublisherBusy):
                publish(self.root, fixture)
        finally:
            release.set()
            thread.join(15)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(resolve(self.root).generation, 'two')
        self.assertEqual(pinned.generation, 'one')

    def test_generation_is_immutable(self):
        publish(self.root, fixture, generation='one')
        before = resolve(self.root)
        with self.assertRaises(PublicationError):
            publish(self.root, fixture, generation='one')
        self.assertEqual(resolve(self.root).files, before.files)

    def test_interrupted_process_leaves_lock_and_old_generation_then_supervised_recovery(self):
        publish(self.root, fixture, generation='one')
        ready = self.root / 'synthetic-producer-ready'
        code = '''
import sys,time
from pathlib import Path
sys.path.insert(0,sys.argv[3])
from test_t06_publication import fixture
from etl.publication.store import publish
def producer():
    Path(sys.argv[2]).write_text('inside-producer')
    time.sleep(120)
    return fixture()
publish(sys.argv[1],producer,generation='interrupted')
'''
        child = subprocess.Popen([sys.executable, '-B', '-c', code, str(self.root), str(ready),
                                  str(Path(__file__).parent)], cwd=ROOT, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        try:
            deadline = time.monotonic() + 15
            while not ready.exists() and child.poll() is None and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertTrue(ready.exists(), 'Child did not reach producer under the lock')
            self.assertEqual(resolve(self.root).generation, 'one')
            with self.assertRaises(PublisherBusy):
                publish(self.root, fixture)
        finally:
            if child.poll() is None:
                child.kill()
            child.communicate(timeout=20)
        self.assertNotEqual(child.returncode, 0)
        self.assertTrue((self.root / '.publicacion.lock').is_dir())
        self.assertEqual(resolve(self.root).generation, 'one')
        with self.assertRaises(PublisherBusy):
            publish(self.root, fixture)
        # Test-only supervised recovery: the sole other writer is confirmed terminated.
        (self.root / '.publicacion.lock').rmdir()
        publish(self.root, fixture, generation='recovered')
        self.assertEqual(resolve(self.root).generation, 'recovered')

    def test_partial_csv_write_is_not_activated(self):
        from etl.publication.store import _write
        publish(self.root, fixture, generation='one')
        def partial(path, content):
            if path.name == 'articulos.csv':
                _write(path, content[:20])
                raise OSError('Synthetic disk exhaustion')
            _write(path, content)
        with patch('etl.publication.store._write', side_effect=partial):
            with self.assertRaises(OSError):
                publish(self.root, fixture, generation='broken')
        self.assertEqual(resolve(self.root).generation, 'one')

    def test_quoted_text_and_embedded_newlines_round_trip(self):
        tables, reference = fixture()
        change(tables, 'articulos', 'product_category_name', 'ficción, "clásica"\nsegunda línea')
        publish(self.root, lambda: (tables, reference))
        bundle = resolve(self.root)
        self.assertEqual(bundle.manifest['archivos']['articulos.csv']['filas'], 7)
        self.assertIn('ficción, ""clásica""\nsegunda línea'.encode(), bundle.files['articulos.csv'])

    def test_empty_generation_is_publishable(self):
        tables, reference = fixture()
        for table in tables.values():
            table.rows.clear()
        reference = replace(reference, counts={key: 0 for key in reference.counts},
                            totals={key: None for key in reference.totals})
        publish(self.root, lambda: (tables, reference))
        bundle = resolve(self.root)
        self.assertTrue(all(value['filas'] == 0 for value in bundle.manifest['archivos'].values()))

    def test_unsafe_selectors_and_corruption_fail_closed(self):
        publish(self.root, fixture, generation='one')
        for identifier in ('../one', '/one', 'one.csv', '', 'ONE'):
            (self.root / 'actual.json').write_text(json.dumps({'generacion': identifier}))
            with self.assertRaises(PublicationError):
                resolve(self.root)
        (self.root / 'actual.json').write_text('{"generacion":"one"}')
        path = self.root / 'generaciones/one/pagos.csv'
        path.write_bytes(path.read_bytes().replace(b'13.00', b'14.00'))
        with self.assertRaises(PublicationError):
            resolve(self.root)

    def test_symlink_generation_is_rejected(self):
        publish(self.root, fixture, generation='one')
        alias = self.root / 'generaciones/alias'
        try:
            alias.symlink_to(self.root / 'generaciones/one', target_is_directory=True)
        except OSError:
            self.skipTest('Host cannot create symlinks')
        (self.root / 'actual.json').write_text('{"generacion":"alias"}')
        with self.assertRaises(PublicationError):
            resolve(self.root)


if __name__ == '__main__':
    unittest.main()
