"""Synthetic-only real MySQL probe. Never point at a shared or existing database.

David Lafuente (@davidlafuentem), assisted by OpenCode. Requires disposable harness marker;
the writer account below mutates ONLY the synthetic database owned by that harness.
"""

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from src import extraction

from etl.publication.mysql_source import load_checks, make_producer, read_reference
from etl.publication.store import publish, resolve


def main():
    assert os.environ.get('T06_DISPOSABLE_FIXTURE') == '1'
    assert os.environ['MYSQL_DATABASE'] == 't06_fixture'
    assert os.geteuid() == 10001
    settings = extraction.Settings.from_env(os.environ)
    admin = replace(settings, user='root', password=os.environ['MYSQL_ROOT_PASSWORD'])
    queries_dir = Path('/review/queries')
    queries = extraction.load_queries(queries_dir)
    checks, hashes = load_checks(queries_dir, queries)

    def write(sql):
        connection = extraction.connect_mysql(admin)
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql)
            connection.commit()
        finally:
            connection.close()

    # Prove the runtime account really is SELECT-only, not just a declared setting.
    import mysql.connector
    connection = extraction.connect_mysql(settings)
    try:
        with connection.cursor() as cursor:
            try:
                cursor.execute("UPDATE order_payments SET payment_value=payment_value WHERE order_id='o1'")
            except mysql.connector.Error as error:
                assert error.errno == 1142, error.errno
            else:
                raise AssertionError('Runtime account unexpectedly allowed a write')
    finally:
        connection.rollback()
        connection.close()

    # Privileged synthetic account distinguishes transaction-readonly from privilege denial.
    def readonly(active, tables):
        with active.cursor() as cursor:
            try:
                cursor.execute("UPDATE order_payments SET payment_value=payment_value WHERE order_id='o1'")
            except mysql.connector.Error as error:
                assert error.errno == 1792, error.errno
            else:
                raise AssertionError('Read-only transaction unexpectedly allowed DML')
        return True
    assert extraction.extract(admin, queries, consume_snapshot=readonly)

    producer = make_producer(settings, queries_dir, extraction=extraction)
    with tempfile.TemporaryDirectory(prefix='t06 mysql output ') as directory:
        root = Path(directory)
        first = publish(root, producer, generation='first')
        assert {name: info['filas'] for name, info in first['archivos'].items()} == {
            'pedidos.csv': 3, 'articulos.csv': 4, 'pagos.csv': 3}
        assert first['totales_brl'] == {'articulos.price': '42.00', 'articulos.freight_value': '3.00',
                                       'pagos.payment_value': '33.00'}
        original = resolve(root)
        publish(root, producer, generation='repeat')
        assert resolve(root).files == original.files
        assert resolve(root).manifest['origen']['hashes'] == original.manifest['origen']['hashes']

        # A concurrent committed mutation must be invisible to the already-open snapshot.
        def snapshot_producer():
            def consume(active, tables):
                write("UPDATE order_payments SET payment_value=14.00 WHERE order_id='o1' AND payment_sequential=1")
                reference = read_reference(active, checks, hashes)
                assert reference.totals['pagos.payment_value'] == Decimal('33.00')
                return tables, reference
            return extraction.extract(settings, queries, consume_snapshot=consume)
        try:
            publish(root, snapshot_producer, generation='snapshot')
            assert resolve(root).files == original.files
            fresh_tables, fresh_reference = producer()
            assert fresh_reference.totals['pagos.payment_value'] == Decimal('34.00')
        finally:
            write("UPDATE order_payments SET payment_value=13.00 WHERE order_id='o1' AND payment_sequential=1")
        selector = (root / 'actual.json').read_bytes()

        def must_preserve(callback, expected):
            observed = []
            def observe(*arguments):
                try:
                    return read_reference(*arguments)
                except ValueError as error:
                    observed.append(str(error))
                    raise
            with patch('etl.publication.mysql_source.read_reference', side_effect=observe):
                try:
                    publish(root, callback)
                except extraction.ExtractionError:
                    pass
                else:
                    raise AssertionError('Invalid source unexpectedly activated')
            assert observed == [expected], observed  # Not an arbitrary setup/connection failure.
            assert (root / 'actual.json').read_bytes() == selector
            assert resolve(root).files == original.files

        # Independent reference catches a query that silently drops legitimate payments.
        broken_queries = dict(queries)
        broken_queries['pagos'] = ('SELECT * FROM (' + queries['pagos'].strip().removesuffix(';') +
                                   ") AS broken WHERE order_id <> 'o1'")
        broken_checks, broken_hashes = load_checks(queries_dir, broken_queries)
        def missing_payments():
            from etl.publication import mysql_source
            return extraction.extract(settings, broken_queries, consume_snapshot=lambda active, tables:
                                      (tables, mysql_source.read_reference(active, broken_checks, broken_hashes)))
        must_preserve(missing_payments, 'Independent SQL/source reconciliation failed.')
        try:
            write("UPDATE order_payments SET payment_value=-1 WHERE order_id='o1' AND payment_sequential=1")
            must_preserve(producer, 'T04 source blocking checks failed; no publication.')
        finally:
            write("UPDATE order_payments SET payment_value=13 WHERE order_id='o1' AND payment_sequential=1")
        try:
            write("UPDATE order_items SET seller_id='missing-seller' WHERE order_id='o1' AND order_item_id=1")
            must_preserve(producer, 'T04 source blocking checks failed; no publication.')
        finally:
            write("UPDATE order_items SET seller_id='s1' WHERE order_id='o1' AND order_item_id=1")

        # Real entry point, same read-only credentials, no shell or secret arguments.
        cli = subprocess.run([sys.executable, '-B', '-m', 'etl.publication', '--output-dir', str(root)],
                             capture_output=True, text=True, timeout=60)
        assert cli.returncode == 0, cli.stderr
        assert json.loads(cli.stdout)['status'] == 'published'
        assert resolve(root).files == original.files
        assert not any(secret in cli.stdout + cli.stderr for secret in (settings.password, admin.password))
    print(json.dumps({'status': 'passed', 'rows': {'pedidos': 3, 'articulos': 4, 'pagos': 3},
                      'totals_brl': {'products': '42.00', 'freight': '3.00', 'payments': '33.00'},
                      'same_snapshot_concurrent_commit': True, 'repeatable_csv': True,
                      'runtime_write_denied_errno': 1142, 'readonly_transaction_errno': 1792,
                      'dropped_payment_query_blocked': True, 'negative_and_orphan_blocked': True,
                      'previous_generation_preserved': True, 'cli_published': True, 'writer_uid': 10001}))


if __name__ == '__main__':
    main()
