"""T06 snapshot evidence unit tests, no MySQL or pending T05 installation needed.

David Lafuente (@davidlafuentem), assisted by OpenCode. Real boundaries are checked
separately by check_t06_mysql.py, not inferred from these simulated cursor results.
"""

from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from etl.src import extraction
from etl.publication.contract import ROOT
from etl.publication.mysql_source import CONCEPTS, SOURCE_KEYS, load_checks, make_producer, read_reference
from etl.publication.quality import QualityError


class Cursor:
    def __init__(self, owner):
        self.owner = owner
        self.closed = False

    def execute(self, sql):
        self.owner.executed.append(sql)
        if 'information_schema.tables' in sql:
            self.remaining = [(name, self.owner.engine) for name in SOURCE_KEYS]
        elif sql == 'SELECT VERSION()':
            self.remaining = [('8.4.synthetic',)]
        elif sql == 'blocking':
            self.description = [('comprobacion',), ('problemas',)]
            self.remaining = self.owner.blocking[:]
        elif sql == 'reconcile':
            self.description = [(key,) for key in ('concepto', 'salida', 'origen', 'diferencia')]
            self.remaining = self.owner.reconciliation[:]
        else:
            self.description = [('id',), ('value',)]
            self.remaining = [('synthetic', self.owner.fingerprint_value)]
        if sql == self.owner.missing_metadata_for:
            self.description = self.owner.missing_metadata

    def fetchall(self):
        result, self.remaining = self.remaining, []
        return result

    def fetchone(self):
        return self.remaining.pop(0)

    def fetchmany(self, size):
        result, self.remaining = self.remaining[:size], self.remaining[size:]
        return result

    def close(self):
        self.closed = True


class Connection:
    in_transaction = True
    engine = 'InnoDB'
    fingerprint_value = Decimal('1.00')
    missing_metadata_for = None
    missing_metadata = None

    def __init__(self):
        self.blocking = [('synthetic blocking check', 0)]
        numbers = ['6', '5', '7', '330.00', '33.00', '7', '5', '297.00']
        self.reconciliation = [(name, Decimal(value), Decimal(value), Decimal(0))
                               for name, value in zip(CONCEPTS, numbers, strict=True)]
        self.executed = []
        self.reader = Cursor(self)

    def cursor(self):
        return self.reader


class SourceTests(unittest.TestCase):
    def test_mysql_initialization_does_not_inherit_python_client_host_setting(self):
        from check_t06_mysql import MYSQL_SERVER_ENV, environment_flags
        flags = environment_flags(MYSQL_SERVER_ENV)
        self.assertNotIn('MYSQL_HOST', flags)
        self.assertNotIn('PYTHONPATH', flags)
        self.assertEqual(flags, ['-e', 'MYSQL_ROOT_PASSWORD', '-e', 'MYSQL_PASSWORD',
                                 '-e', 'MYSQL_USER', '-e', 'MYSQL_DATABASE'])

    def read(self, connection):
        return read_reference(connection, {'blocking': 'blocking', 'reconcile': 'reconcile'},
                              {'query.sql': 'a' * 64})

    def test_native_reference_uses_independent_source_column(self):
        connection = Connection()
        reference = self.read(connection)
        self.assertEqual(reference.kind, 'mysql')
        self.assertEqual(reference.counts, {'pedidos': 6, 'articulos': 7, 'pagos': 7})
        self.assertEqual(reference.totals['pagos.payment_value'], Decimal('297.00'))
        self.assertEqual(reference.snapshot['source_engine'], 'InnoDB')
        self.assertEqual(len(reference.hashes), 8)  # One supplied hash plus seven source fingerprints.
        self.assertTrue(connection.reader.closed)
        self.assertTrue(all(not sql.startswith(('UPDATE', 'INSERT', 'DELETE')) for sql in connection.executed))

    def test_checks_cannot_run_after_transaction_closed(self):
        connection = Connection()
        connection.in_transaction = False
        with self.assertRaisesRegex(QualityError, 'still-open'):
            self.read(connection)
        self.assertEqual(connection.executed, [])

    def test_nontransactional_engine_blocks(self):
        connection = Connection()
        connection.engine = 'MyISAM'
        with self.assertRaisesRegex(QualityError, 'InnoDB'):
            self.read(connection)
        self.assertTrue(connection.reader.closed)

    def test_source_blockers_and_missing_checks_are_not_accepted(self):
        for records in ([], [('source error', 1)]):
            connection = Connection()
            connection.blocking = records
            with self.assertRaisesRegex(QualityError, 'blocking checks failed'):
                self.read(connection)

    def test_reconciliation_failure_and_null_mismatch_block(self):
        for record in ((CONCEPTS[7], Decimal('296'), Decimal('297'), Decimal('-1')),
                       (CONCEPTS[7], None, Decimal('297'), None),
                       (CONCEPTS[7], Decimal('297'), Decimal('297'), None)):
            connection = Connection()
            connection.reconciliation[-1] = record
            with self.assertRaises(QualityError):
                self.read(connection)

    def test_missing_or_duplicate_concepts_block(self):
        for duplicate in (True, False):
            connection = Connection()
            connection.reconciliation.pop()
            if duplicate:
                connection.reconciliation.append(connection.reconciliation[0])
            with self.assertRaisesRegex(QualityError, 'incomplete or duplicated'):
                self.read(connection)

    def test_fractional_count_blocks_instead_of_truncating(self):
        connection = Connection()
        connection.reconciliation[0] = (CONCEPTS[0], Decimal('6.1'), Decimal('6.1'), Decimal(0))
        with self.assertRaisesRegex(QualityError, 'count'):
            self.read(connection)

    def test_empty_population_and_null_sums_are_preserved(self):
        connection = Connection()
        connection.reconciliation = [(name, Decimal(0), Decimal(0), Decimal(0)) if index not in (3, 4, 7)
                                     else (name, None, None, None) for index, name in enumerate(CONCEPTS)]
        reference = self.read(connection)
        self.assertEqual(reference.counts, {'pedidos': 0, 'articulos': 0, 'pagos': 0})
        self.assertTrue(all(value is None for value in reference.totals.values()))
        self.assertTrue(connection.reader.closed)

    def test_missing_cursor_metadata_has_a_controlled_reason(self):
        for sql, message in (('blocking', 'blocking checks failed'), ('reconcile', 'interface changed'),
                             ('SELECT * FROM `orders` ORDER BY order_id', 'column metadata is missing')):
            for metadata in (None, []):
                with self.subTest(sql=sql, metadata=metadata):
                    connection = Connection()
                    connection.missing_metadata_for = sql
                    connection.missing_metadata = metadata
                    with self.assertRaisesRegex(QualityError, message):
                        self.read(connection)
                    self.assertTrue(connection.reader.closed)

    def test_controlled_callback_error_survives_t05_and_snapshot_is_cleaned(self):
        connection = MagicMock()
        connection.cursor.return_value.description = [('synthetic',)]
        connection.cursor.return_value.fetchmany.return_value = []
        settings = extraction.Settings('synthetic', 'fixture', 'not-a-real-password')
        with patch.object(extraction, 'connect_mysql', return_value=connection), \
             patch('etl.publication.mysql_source.read_reference', side_effect=QualityError('Synthetic source blocker.')):
            producer = make_producer(settings, ROOT / 'queries', extraction=extraction)
            with self.assertRaisesRegex(QualityError, '^Synthetic source blocker\\.$'):
                producer()
        connection.rollback.assert_called_once()
        connection.close.assert_called_once()
        connection.cursor.return_value.close.assert_called_once()

    def test_uncontrolled_callback_failure_is_still_sanitized_by_t05(self):
        connection = MagicMock()
        connection.cursor.return_value.description = [('synthetic',)]
        connection.cursor.return_value.fetchmany.return_value = []
        settings = extraction.Settings('synthetic', 'fixture', 'not-a-real-password')
        with patch.object(extraction, 'connect_mysql', return_value=connection), \
             patch('etl.publication.mysql_source.read_reference', side_effect=RuntimeError('PRIVATE_SECRET')):
            producer = make_producer(settings, ROOT / 'queries', extraction=extraction)
            with self.assertRaisesRegex(extraction.ExtractionError, '^Extracción fallida;') as caught:
                producer()
        self.assertNotIn('PRIVATE_SECRET', str(caught.exception))
        connection.rollback.assert_called_once()
        connection.close.assert_called_once()

    def test_source_hash_keys_are_relative_to_this_revision(self):
        from check_t06_mysql import source_hashes
        paths = [ROOT / 'etl/src/extraction.py', ROOT / 'etl/publication/quality.py']
        hashes = source_hashes(ROOT, paths)
        self.assertEqual(set(hashes), {'etl/src/extraction.py', 'etl/publication/quality.py'})

    def test_source_fingerprint_changes_with_source_values(self):
        first = self.read(Connection())
        connection = Connection()
        connection.fingerprint_value = Decimal('2.00')
        second = self.read(connection)
        self.assertNotEqual(first.hashes['orders.mysql'], second.hashes['orders.mysql'])
        self.assertEqual(first.hashes['query.sql'], second.hashes['query.sql'])

    def test_existing_t04_checks_are_rendered_not_reimplemented(self):
        directory = ROOT / 'queries'
        queries = {name: (directory / f'{name}.sql').read_text(encoding='utf-8')
                   for name in ('pedidos', 'articulos', 'pagos')}
        checks, hashes = load_checks(directory, queries)
        self.assertIn('ref AS', checks['reconcile'])
        self.assertNotIn('__PEDIDOS__', checks['blocking'])
        self.assertEqual(set(hashes), {'pedidos.sql', 'articulos.sql', 'pagos.sql', 'blocking.sql', 'reconcile.sql'})
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / 'checks').mkdir()
            (path / 'checks/blocking.sql').write_text('SELECT 1;', encoding='utf-8')
            with self.assertRaisesRegex(QualityError, 'interface changed'):
                load_checks(path, queries)

    def test_residual_placeholder_with_digits_or_underscores_is_rejected(self):
        queries = {name: 'SELECT 1;' for name in ('pedidos', 'articulos', 'pagos')}
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / 'checks').mkdir()
            for token in ('__UNKNOWN2__', '__UNKNOWN_FIELD__'):
                (path / 'checks/blocking.sql').write_text(
                    '__PEDIDOS__ __ARTICULOS__ __PAGOS__ ' + token, encoding='utf-8')
                with self.assertRaisesRegex(QualityError, 'Unresolved T04'):
                    load_checks(path, queries)

    def test_trailing_sql_comment_is_rejected_before_rendering_or_execution(self):
        for suffix in (' -- categoría de ejemplo', ' -- categoría con ;', '\n/* categoría */'):
            with self.subTest(suffix=suffix):
                queries = {name: 'SELECT 1;' for name in ('pedidos', 'articulos', 'pagos')}
                queries['articulos'] += suffix
                with self.assertRaisesRegex(QualityError, 'semicolon and no trailing comment'):
                    load_checks(ROOT / 'queries', queries)


if __name__ == '__main__':
    unittest.main()
