"""T06 snapshot evidence unit tests, no MySQL or pending T05 installation needed.

David Lafuente (@davidlafuentem), assisted by OpenCode. Real boundaries are checked
separately by check_t06_mysql.py, not inferred from these simulated cursor results.
"""

from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from etl.publication.contract import ROOT
from etl.publication.mysql_source import CONCEPTS, SOURCE_KEYS, load_checks, read_reference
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

    def test_source_fingerprint_changes_with_source_values(self):
        first = self.read(Connection())
        connection = Connection()
        connection.fingerprint_value = Decimal('2.00')
        second = self.read(connection)
        self.assertNotEqual(first.hashes['orders.mysql'], second.hashes['orders.mysql'])
        self.assertEqual(first.hashes['query.sql'], second.hashes['query.sql'])

    def test_existing_t04_checks_are_rendered_not_reimplemented(self):
        directory = ROOT / 'queries'
        queries = {name: (directory / f'{name}.sql').read_text() for name in ('pedidos', 'articulos', 'pagos')}
        checks, hashes = load_checks(directory, queries)
        self.assertIn('ref AS', checks['reconcile'])
        self.assertNotIn('__PEDIDOS__', checks['blocking'])
        self.assertEqual(set(hashes), {'pedidos.sql', 'articulos.sql', 'pagos.sql', 'blocking.sql', 'reconcile.sql'})
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / 'checks').mkdir()
            (path / 'checks/blocking.sql').write_text('SELECT 1;')
            with self.assertRaisesRegex(QualityError, 'interface changed'):
                load_checks(path, queries)


if __name__ == '__main__':
    unittest.main()
