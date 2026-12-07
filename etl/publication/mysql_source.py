"""Independent evidence on T05's open snapshot, reusing T04's reference checks.

David Lafuente (@davidlafuentem), assisted by OpenCode. No extraction implementation,
connection ownership, writes, schema changes or credentials in this module.
"""

from contextlib import closing
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

from .quality import QualityError, SourceReference


# Source tables actually used by T04; keys are identifiers from the authoritative DDL.
SOURCE_KEYS = {
    'orders': 'order_id', 'customers': 'customer_id', 'order_items': 'order_id, order_item_id',
    'order_payments': 'order_id, payment_sequential', 'products': 'product_id',
    'sellers': 'seller_id', 'categoria_traduccion': 'product_category_name',
}
CONCEPTS = (
    'pedidos entregados', 'clientes únicos (customer_unique_id)', 'artículos (registros)',
    'importe de productos (SUM price, BRL)', 'flete (SUM freight_value, BRL)',
    'pagos (registros)', 'pedidos con algún pago', 'importe registrado en pagos (SUM payment_value, BRL)',
)


def load_checks(directory, queries):
    checks, hashes = {}, {}
    for name in ('blocking', 'reconcile'):
        raw = (Path(directory) / 'checks' / f'{name}.sql').read_bytes()
        sql = raw.decode('utf-8')
        for dataset, query in queries.items():
            token = f'__{dataset.upper()}__'
            if sql.count(token) != 1:
                raise QualityError('T04 check interface changed; review before publishing.')
            if query.count(';') != 1 or not query.strip().endswith(';'):
                raise QualityError('T04 query must end with a semicolon and no trailing comment for CTE embedding.')
            sql = sql.replace(token, query.strip().removesuffix(';'))
        if re.search(r'__[A-Z0-9_]+__', sql):
            raise QualityError('Unresolved T04 check placeholder.')
        checks[name] = sql
        hashes[f'{name}.sql'] = hashlib.sha256(raw).hexdigest()
    hashes.update({f'{name}.sql': hashlib.sha256(sql.encode('utf-8')).hexdigest()
                   for name, sql in queries.items()})
    return checks, hashes


def _native(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat(sep=' ', timespec='seconds')
    raise QualityError('Unsupported native value in source fingerprint.')


def _fingerprint(cursor, table, keys):
    # Internal allowlist only, never identifiers supplied through environment/CLI.
    cursor.execute(f'SELECT * FROM `{table}` ORDER BY {keys}')
    if not cursor.description:
        raise QualityError('Source fingerprint column metadata is missing.')
    digest = hashlib.sha256()
    digest.update(json.dumps([column[0] for column in cursor.description], separators=(',', ':')).encode())
    digest.update(b'\n')
    while batch := cursor.fetchmany(1000):
        for row in batch:
            digest.update(json.dumps(row, ensure_ascii=False, separators=(',', ':'), default=_native).encode('utf-8'))
            digest.update(b'\n')
    return digest.hexdigest()


def read_reference(connection, checks, hashes):
    """Called exclusively from T05.consume_snapshot; no second transaction/connection."""
    if not connection.in_transaction:
        raise QualityError('Source checks require the still-open extraction transaction.')
    with closing(connection.cursor()) as cursor:
        cursor.execute('SELECT table_name, engine FROM information_schema.tables '
                       'WHERE table_schema = DATABASE() AND table_type = \'BASE TABLE\'')
        engines = dict(cursor.fetchall())
        if any(engines.get(table) != 'InnoDB' for table in SOURCE_KEYS):
            raise QualityError('Every source table must use InnoDB for snapshot reconciliation.')
        cursor.execute('SELECT VERSION()')
        version = cursor.fetchone()[0]
        cursor.execute(checks['blocking'])
        blocking = cursor.fetchall()
        if (tuple(column[0] for column in (cursor.description or ())) != ('comprobacion', 'problemas')
                or not blocking or any(value != 0 for _, value in blocking)):
            raise QualityError('T04 source blocking checks failed; no publication.')
        cursor.execute(checks['reconcile'])
        if tuple(column[0] for column in (cursor.description or ())) != ('concepto', 'salida', 'origen', 'diferencia'):
            raise QualityError('T04 reconciliation interface changed.')
        rows = cursor.fetchall()
        if len(rows) != len(CONCEPTS) or {row[0] for row in rows} != set(CONCEPTS):
            raise QualityError('T04 reconciliation concepts are incomplete or duplicated.')
        origin = {}
        for concept, output, source, difference in rows:
            if (source is None) != (output is None) or output != source or difference not in (0, None):
                raise QualityError('Independent SQL/source reconciliation failed.')
            if source is not None and difference != 0:
                raise QualityError('Missing reconciliation difference for a known source value.')
            origin[concept] = source
        # UNION returns DECIMAL for counts as well: require exact nonnegative integers.
        def count(label):
            value = origin[label]
            if not isinstance(value, (int, Decimal)) or value < 0 or int(value) != value:
                raise QualityError('Invalid independent source count.')
            return int(value)
        counts = {name: count(CONCEPTS[index]) for name, index in (('pedidos', 0), ('articulos', 2), ('pagos', 5))}
        totals = {name: origin[CONCEPTS[index]] for name, index in (
            ('articulos.price', 3), ('articulos.freight_value', 4), ('pagos.payment_value', 7))}
        # Fingerprint source values, not hashes inferred from the extracted output or CSV release.
        fingerprints = dict(hashes)
        for table, keys in SOURCE_KEYS.items():
            fingerprints[f'{table}.mysql'] = _fingerprint(cursor, table, keys)
    return SourceReference(counts, totals, 0, fingerprints, 'mysql', {
        'protocol': 'T05: REPEATABLE READ / consistent_snapshot / readonly',
        'mysql_version': version, 'source_engine': 'InnoDB',
        'fingerprint_format': 'columns-and-ordered-native-rows-jsonl-v1',
    })


def make_producer(settings, queries_directory, *, extraction):
    """Reuse integrated T05; relay only controlled quality failures after snapshot cleanup."""
    queries = extraction.load_queries(queries_directory)
    checks, hashes = load_checks(queries_directory, queries)
    hashes['extraction.py'] = hashlib.sha256(Path(extraction.__file__).read_bytes()).hexdigest()
    def producer():
        failure = None
        def consume(connection, tables):
            nonlocal failure
            try:
                return tables, read_reference(connection, checks, hashes)
            except QualityError as error:
                # T05 deliberately sanitizes callback exceptions. Do not change its API or
                # let driver/system errors through: relay only this controlled T06 error.
                failure = error
                return None
        result = extraction.extract(settings, queries, consume_snapshot=consume)
        if failure is not None:
            raise failure
        return result
    return producer
