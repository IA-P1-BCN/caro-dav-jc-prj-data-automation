"""Probe only for the disposable database created by integration_mysql.py.

David Lafuente (@davidlafuentem), assisted by OpenCode. No shared or real data.
"""

from datetime import datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, '/app/etl')
from src.extraction import ExtractionError, Settings, connect_mysql, extract, load_queries


def main():
    # This guard is necessary but not a security boundary: the orchestrator provides isolation.
    if os.environ.get('T05_DISPOSABLE_FIXTURE') != '1' or os.environ.get('MYSQL_DATABASE') != 't05_fixture':
        raise SystemExit('Only the disposable T05 fixture is allowed.')
    settings = Settings.from_env(os.environ)
    queries = load_queries('/review/queries')
    expected = json.loads(Path('/review/etl/tests/fixtures/results.json').read_text())
    tables = extract(settings, queries)
    actual = {}
    for name, table in tables.items():
        actual[name] = {'columns': list(table.columns), 'rows': [
            [format(value, '.2f') if isinstance(value, Decimal) else
             value.strftime('%Y-%m-%d %H:%M:%S') if isinstance(value, datetime) else value
             for value in row] for row in table.rows]}
    assert actual == expected, 'Native extraction differs from independently authored fixture.'
    assert isinstance(tables['pagos'].rows[0][-1], Decimal)
    assert isinstance(tables['pedidos'].rows[0][4], datetime)
    assert extract(settings, queries) == tables, 'Repeated extraction changed content.'
    assert sum(row[-1] for row in tables['pagos'].rows if row[0] == 'o1') == Decimal('33.00')

    writer = connect_mysql(settings)
    try:
        def mutate(sql):
            cursor = writer.cursor()
            try:
                cursor.execute(sql)
                writer.commit()
            finally:
                cursor.close()

        # A committed write between SELECTs must not leak into an existing read snapshot.
        class InterleavedCursor:
            def __init__(self, real):
                self.real = real
                self.calls = 0

            def execute(self, sql):
                self.calls += 1
                if self.calls == 2:
                    mutate("UPDATE order_payments SET payment_value=14.00 WHERE order_id='o1' AND payment_sequential=1")
                return self.real.execute(sql)

            def __getattr__(self, name):
                return getattr(self.real, name)

        class InterleavedConnection:
            def __init__(self):
                self.real = connect_mysql(settings)

            def cursor(self):
                return InterleavedCursor(self.real.cursor())

            def __getattr__(self, name):
                return getattr(self.real, name)

        assert extract(settings, queries, lambda _: InterleavedConnection()) == tables
        newer = extract(settings, queries)
        assert sum(row[-1] for row in newer['pagos'].rows if row[0] == 'o1') == Decimal('34.00')
        mutate("UPDATE order_payments SET payment_value=13.00 WHERE order_id='o1' AND payment_sequential=1")

        # A real server must enforce the transaction's read-only flag.
        reader = connect_mysql(settings)
        try:
            reader.start_transaction(isolation_level='REPEATABLE READ', consistent_snapshot=True, readonly=True)
            cursor = reader.cursor()
            try:
                cursor.execute("UPDATE order_payments SET payment_value=99.00 WHERE order_id='o1'")
            except Exception as error:
                assert getattr(error, 'errno', None) == 1792, 'Expected server READ ONLY rejection.'
            else:
                raise AssertionError('Read-only transaction allowed UPDATE.')
            finally:
                cursor.close()
        finally:
            reader.rollback()
            reader.close()

        broken = dict(queries, articulos='SELECT * FROM t05_missing_table;')
        try:
            extract(settings, broken)
        except ExtractionError as error:
            assert settings.password not in str(error)
        else:
            raise AssertionError('Missing SQL table must fail, not return partial results.')
        assert extract(settings, queries) == tables

        mutate("UPDATE orders SET order_status='shipped' WHERE order_status='delivered'")
        empty = extract(settings, queries)
        assert all(not table.rows and table.columns == tables[name].columns for name, table in empty.items())
        mutate("UPDATE orders SET order_status='delivered' WHERE order_id IN ('o1','o2','o3')")
        assert extract(settings, queries) == tables
    finally:
        writer.rollback()
        writer.close()
    print(json.dumps({'status': 'passed', 'fixture_rows': {name: len(table.rows) for name, table in tables.items()},
                      'checks': ['native-values', 'expected-source-filter', 'repeatability', 'snapshot-concurrent-write',
                                 'read-only-enforced', 'query-failure', 'empty-selection'],
                      'olist_data': False, 'published': False}))


if __name__ == '__main__':
    main()
