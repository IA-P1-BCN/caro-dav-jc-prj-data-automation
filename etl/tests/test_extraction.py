"""T05 isolated adapter tests, not SQL/MySQL validation.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import main
from src.extraction import DATASETS, ExtractionError, Settings, connect_mysql, extract, load_queries


ENV = {'MYSQL_DATABASE': 'synthetic', 'MYSQL_USER': 'fixture', 'MYSQL_PASSWORD': 'secret-test-only'}
ETL = Path(__file__).resolve().parents[1]


def fixture_results():
    """Simulate native driver values; never inferred from production extraction code."""
    result = json.loads((ETL / 'tests/fixtures/results.json').read_text(encoding='utf-8'))
    for table in result.values():
        for row in table['rows']:
            for index, name in enumerate(table['columns']):
                if name in ('price', 'freight_value', 'payment_value'):
                    row[index] = Decimal(row[index])
                elif name.startswith('order_') and name.endswith(('timestamp', 'date')) and row[index]:
                    row[index] = datetime.fromisoformat(row[index])
    return result


class FakeCursor:
    def __init__(self, data, fail_at=None):
        self.data = data
        self.fail_at = fail_at
        self.executed = []
        self.closed = False

    def execute(self, sql):
        self.executed.append(sql)
        name = next(name for name in DATASETS if name in sql)
        if name == self.fail_at:
            raise RuntimeError('secret-test-only SQL values must never reach the user')
        table = self.data[name]
        self.description = [(column,) for column in table['columns']]
        self.remaining = list(table['rows'])

    def fetchmany(self, size):
        batch, self.remaining = self.remaining[:size], self.remaining[size:]
        return batch

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, data=None, fail_at=None):
        self.reader = FakeCursor(data if data is not None else fixture_results(), fail_at)
        self.closed = False
        self.rolled_back = False

    def start_transaction(self, **kwargs):
        self.transaction = kwargs

    def cursor(self):
        return self.reader

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings.from_env(ENV)
        self.temporary = tempfile.TemporaryDirectory(prefix='t05-fixture-')
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        # Test-only queries identify canned results; they do not implement T04 SQL.
        for name in DATASETS:
            (self.directory / f'{name}.sql').write_text(f'-- fixture\nSELECT * FROM {name};\n', encoding='utf-8')
        self.queries = load_queries(self.directory)

    def test_internal_hostname_and_secret_repr(self):
        self.assertEqual(self.settings.host, 'mysql')
        self.assertEqual(self.settings.port, 3306)
        self.assertNotIn(ENV['MYSQL_PASSWORD'], repr(self.settings))

    def test_required_configuration(self):
        for key in ENV:
            with self.subTest(key=key):
                env = dict(ENV)
                env.pop(key)
                with self.assertRaisesRegex(ExtractionError, key):
                    Settings.from_env(env)

    def test_numeric_configuration_never_echoes_value(self):
        for key, value in (('MYSQL_PORT', 'secret-test-only'), ('MYSQL_PORT', '0'),
                           ('MYSQL_PORT', '65536'), ('ETL_TIMEOUT_SECONDS', '301'),
                           ('ETL_TIMEOUT_SECONDS', '0'), ('MYSQL_HOST', ' ')):
            with self.subTest(key=key, value=value):
                with self.assertRaises(ExtractionError) as caught:
                    Settings.from_env(dict(ENV, **{key: value}))
                self.assertNotIn('secret-test-only', str(caught.exception))

    def test_all_queries_loaded_verbatim_and_missing_file_blocks(self):
        for name in DATASETS:
            self.assertEqual(self.queries[name], (self.directory / f'{name}.sql').read_text())
        (self.directory / 'pagos.sql').unlink()
        with self.assertRaisesRegex(ExtractionError, 'pagos.sql'):
            load_queries(self.directory)

    def test_nonselect_and_multiple_statements_rejected(self):
        for sql in ('', 'DELETE FROM orders;', 'SELECT 1; SELECT 2;', '/* comment */'):
            with self.subTest(sql=sql):
                (self.directory / 'pagos.sql').write_text(sql)
                with self.assertRaises(ExtractionError):
                    load_queries(self.directory)

    def test_native_values_and_one_readonly_snapshot(self):
        connection = FakeConnection()
        tables = extract(self.settings, self.queries, lambda _: connection)
        self.assertEqual(connection.transaction, {'isolation_level': 'REPEATABLE READ',
                                                  'consistent_snapshot': True, 'readonly': True})
        self.assertEqual(connection.reader.executed, list(self.queries.values()))
        self.assertIsInstance(tables['pagos'].rows[0][-1], Decimal)
        self.assertIsInstance(tables['pedidos'].rows[0][4], datetime)
        self.assertIsNone(tables['pedidos'].rows[1][5])
        self.assertIsNone(tables['articulos'].rows[2][4])
        self.assertEqual(tables['articulos'].rows[0][2], tables['articulos'].rows[1][2])
        self.assertTrue(connection.reader.closed and connection.rolled_back and connection.closed)
        self.assertEqual(list(self.directory.glob('*.csv')), [])

    def test_two_items_two_payments_independent_manual_totals(self):
        tables = extract(self.settings, self.queries, lambda _: FakeConnection())
        items = [row for row in tables['articulos'].rows if row[0] == 'o1']
        payments = [row for row in tables['pagos'].rows if row[0] == 'o1']
        self.assertEqual(len(items), 2)
        self.assertEqual(len(payments), 2)
        self.assertEqual(sum(row[-2] for row in items), Decimal('30.00'))
        self.assertEqual(sum(row[-1] for row in items), Decimal('3.00'))
        self.assertEqual(sum(row[-1] for row in payments), Decimal('33.00'))
        self.assertEqual(sum(payment[-1] for item in items for payment in payments), Decimal('66.00'))
        self.assertEqual(payments[0][-2], 3)  # Installments must not multiply payment_value.

    def test_snapshot_consumer_runs_before_close_without_another_connection(self):
        connection = FakeConnection()
        def consume(active, tables):
            self.assertIs(active, connection)
            self.assertFalse(active.closed or active.rolled_back)
            self.assertEqual(active.transaction['isolation_level'], 'REPEATABLE READ')
            self.assertTrue(active.transaction['consistent_snapshot'] and active.transaction['readonly'])
            return tables, 'independent-reference-fixture'
        with patch('src.extraction.connect_mysql', return_value=connection) as connect:
            tables, evidence = extract(self.settings, self.queries, consume_snapshot=consume)
            connect.assert_called_once_with(self.settings)
        self.assertEqual(evidence, 'independent-reference-fixture')
        self.assertEqual(len(tables['pedidos'].rows), 3)
        self.assertTrue(connection.closed and connection.rolled_back)

    def test_snapshot_consumer_failure_closes_and_hides_driver_details(self):
        connection = FakeConnection()
        def consume(active, tables):
            raise RuntimeError('secret-test-only source failure')
        with self.assertRaises(ExtractionError) as caught:
            extract(self.settings, self.queries, lambda _: connection, consume_snapshot=consume)
        self.assertNotIn('secret-test-only', str(caught.exception))
        self.assertTrue(connection.closed and connection.rolled_back and connection.reader.closed)

    def test_missing_and_zero_payments_remain_distinct(self):
        tables = extract(self.settings, self.queries, lambda _: FakeConnection())
        self.assertEqual(len(tables['pedidos'].rows), 3)
        self.assertFalse(any(row[0] == 'o2' for row in tables['pagos'].rows))
        self.assertEqual(tables['pagos'].rows[-1][-1], Decimal('0.00'))

    def test_fixture_has_nondelivered_context_without_claiming_sql_validation(self):
        source = json.loads((ETL / 'tests/fixtures/source-orders.json').read_text())
        self.assertEqual({row['order_status'] for row in source}, {'delivered', 'canceled', 'processing'})
        tables = extract(self.settings, self.queries, lambda _: FakeConnection())
        self.assertEqual({row[0] for row in tables['pedidos'].rows}, {'o1', 'o2', 'o3'})
        # Canned adapter results only. T04 integration must verify this filtering in real SQL.

    def test_empty_selection_preserves_columns(self):
        data = fixture_results()
        for table in data.values():
            table['rows'] = []
        tables = extract(self.settings, self.queries, lambda _: FakeConnection(data))
        self.assertTrue(all(not table.rows and table.columns for table in tables.values()))

    def test_multiple_batches(self):
        data = fixture_results()
        data['pedidos']['rows'] *= 400  # Mechanical batching test, not valid business data.
        tables = extract(self.settings, self.queries, lambda _: FakeConnection(data))
        self.assertEqual(len(tables['pedidos'].rows), 1200)

    def test_failure_does_not_return_partial_result_and_closes(self):
        connection = FakeConnection(fail_at='articulos')
        with self.assertRaises(ExtractionError) as caught:
            extract(self.settings, self.queries, lambda _: connection)
        self.assertNotIn('secret-test-only', str(caught.exception))
        self.assertEqual(len(connection.reader.executed), 2)
        self.assertTrue(connection.closed and connection.rolled_back and connection.reader.closed)

    def test_snapshot_failure_closes(self):
        connection = FakeConnection()
        with patch.object(connection, 'start_transaction', side_effect=RuntimeError('secret-test-only')):
            with self.assertRaises(ExtractionError):
                extract(self.settings, self.queries, lambda _: connection)
        self.assertTrue(connection.closed)

    def test_missing_dataset_never_connects(self):
        with self.assertRaises(ExtractionError), patch('src.extraction.connect_mysql') as connect:
            extract(self.settings, {})
        connect.assert_not_called()

    def test_driver_options_and_connection_failure_redacted(self):
        connector = types.ModuleType('mysql.connector')
        connector.connect = unittest.mock.Mock(return_value=object())
        mysql = types.ModuleType('mysql')
        mysql.connector = connector
        with patch.dict(sys.modules, {'mysql': mysql, 'mysql.connector': connector}):
            connect_mysql(self.settings)
            options = connector.connect.call_args.kwargs
            self.assertEqual(options['host'], 'mysql')
            self.assertEqual(options['connection_timeout'], 10)
            self.assertEqual(options['read_timeout'], 10)
            self.assertFalse(options['allow_local_infile'])
            connector.connect.side_effect = RuntimeError('secret-test-only')
            with self.assertRaises(ExtractionError) as caught:
                connect_mysql(self.settings)
            self.assertNotIn('secret-test-only', str(caught.exception))

    def test_missing_driver_is_a_controlled_error(self):
        with patch.dict(sys.modules, {'mysql': None, 'mysql.connector': None}):
            with self.assertRaisesRegex(ExtractionError, 'Falta el conector MySQL'):
                connect_mysql(self.settings)

    def test_query_without_table_aborts_and_closes(self):
        connection = FakeConnection()
        execute = connection.reader.execute

        def no_table(sql):
            execute(sql)
            connection.reader.description = None

        with patch.object(connection.reader, 'execute', side_effect=no_table):
            with self.assertRaisesRegex(ExtractionError, 'no devuelve una tabla'):
                extract(self.settings, self.queries, lambda _: connection)
        self.assertEqual(len(connection.reader.executed), 1)
        self.assertTrue(connection.closed and connection.rolled_back and connection.reader.closed)

    def test_cli_summary_does_not_claim_validated_or_published(self):
        stdout = io.StringIO()
        tables = extract(self.settings, self.queries, lambda _: FakeConnection())
        with patch.dict(os.environ, ENV, clear=True), patch('main.extract', return_value=tables), redirect_stdout(stdout):
            self.assertEqual(main(['--queries-dir', str(self.directory)]), 0)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report['status'], 'extracted_not_validated')
        self.assertFalse(report['published'])
        self.assertEqual(report['rows'], {'pedidos': 3, 'articulos': 4, 'pagos': 3})

    def test_cli_missing_configuration_real_process(self):
        env = {key: value for key, value in os.environ.items() if not key.startswith(('MYSQL_', 'ETL_'))}
        process = subprocess.run([sys.executable, '-B', str(ETL / 'main.py')], env=env,
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual(process.returncode, 1)
        self.assertIn('MYSQL_DATABASE', process.stderr)
        self.assertNotIn('Traceback', process.stderr)

    def test_cli_error_hides_driver_details(self):
        stderr = io.StringIO()
        with patch.dict(os.environ, ENV, clear=True), patch('main.extract', side_effect=ExtractionError('Extracción fallida.')), redirect_stderr(stderr):
            self.assertEqual(main(['--queries-dir', str(self.directory)]), 1)
        self.assertNotIn(ENV['MYSQL_PASSWORD'], stderr.getvalue())


if __name__ == '__main__':
    unittest.main()
