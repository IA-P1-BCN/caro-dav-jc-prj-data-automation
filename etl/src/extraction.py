"""Trusted external SQL, native values and one read-only snapshot; no CSV publication.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
import re


DATASETS = ('pedidos', 'articulos', 'pagos')


class ExtractionError(Exception):
    """Only controlled messages may cross the command-line boundary."""


@dataclass(frozen=True)
class Settings:
    database: str
    user: str
    password: str = field(repr=False)
    host: str = 'mysql'
    port: int = 3306
    timeout: int = 10

    @classmethod
    def from_env(cls, env):
        for key in ('MYSQL_DATABASE', 'MYSQL_USER', 'MYSQL_PASSWORD'):
            if not env.get(key) or not env[key].strip():
                raise ExtractionError(f'Falta la variable obligatoria {key}.')
        numbers = {}
        for key, default, upper in (('MYSQL_PORT', '3306', 65535),
                                     ('ETL_TIMEOUT_SECONDS', '10', 300)):
            try:
                value = int(env.get(key, default))
            except (TypeError, ValueError):
                raise ExtractionError(f'{key} debe ser un entero válido.') from None
            if not 1 <= value <= upper:
                raise ExtractionError(f'{key} está fuera del rango permitido.')
            numbers[key] = value
        host = env.get('MYSQL_HOST', 'mysql').strip()
        if not host:
            raise ExtractionError('MYSQL_HOST no puede estar vacío.')
        return cls(database=env['MYSQL_DATABASE'], user=env['MYSQL_USER'],
                   password=env['MYSQL_PASSWORD'], host=host,
                   port=numbers['MYSQL_PORT'], timeout=numbers['ETL_TIMEOUT_SECONDS'])


@dataclass(frozen=True)
class Table:
    columns: tuple
    rows: tuple


def load_queries(directory):
    """T04 owns these files. Conservative shape check, not an SQL security sandbox."""
    queries = {}
    for name in DATASETS:
        try:
            sql = (Path(directory) / f'{name}.sql').read_text(encoding='utf-8')
        except (OSError, UnicodeError):
            raise ExtractionError(f'No se puede leer queries/{name}.sql; comprobar ruta y montaje de consultas.') from None
        # T04's documented interface is a single SELECT, optionally ending in a semicolon.
        shape = re.sub(r'/\*.*?\*/|--[^\n]*', '', sql, flags=re.DOTALL).strip()
        body = shape.removesuffix(';').strip()
        if not re.match(r'^SELECT\b', body, re.IGNORECASE) or ';' in body:
            raise ExtractionError(f'queries/{name}.sql debe contener un único SELECT de confianza.')
        queries[name] = sql  # Execute the original file, never a parallel SQL implementation.
    return queries


def connect_mysql(settings):
    try:
        import mysql.connector
    except ImportError:
        raise ExtractionError('Falta el conector MySQL; instalar etl/requirements.lock.') from None
    try:
        return mysql.connector.connect(
            host=settings.host, port=settings.port, database=settings.database,
            user=settings.user, password=settings.password, autocommit=False,
            connection_timeout=settings.timeout, read_timeout=settings.timeout,
            write_timeout=settings.timeout, use_pure=True, allow_local_infile=False,
        )
    except Exception:
        # Driver messages can contain credentials, hosts, SQL or values. Do not forward them.
        raise ExtractionError('No se pudo conectar a MySQL; revisar configuración y servicio.') from None


def extract(settings, queries, connector=None, *, consume_snapshot=None):
    """All-or-error in memory; optional trusted consumer runs before snapshot closes.

    Existing callers still receive the tables. A consumer receives (connection, tables)
    and controls the returned value. T06 may read independent evidence on that same
    read-only transaction; this module does not implement its quality or publication.
    """
    if set(queries) != set(DATASETS):
        raise ExtractionError('Se requieren las tres consultas externas de T04.')
    connection = None
    cursor = None
    try:
        connection = (connector or connect_mysql)(settings)
        connection.start_transaction(isolation_level='REPEATABLE READ',
                                     consistent_snapshot=True, readonly=True)
        cursor = connection.cursor()
        result = {}
        for name in DATASETS:
            cursor.execute(queries[name])
            if cursor.description is None:
                raise ExtractionError(f'La consulta {name} no devuelve una tabla.')
            columns = tuple(column[0] for column in cursor.description)
            rows = []
            while batch := cursor.fetchmany(1000):
                rows.extend(tuple(row) for row in batch)
            result[name] = Table(columns, tuple(rows))
        return consume_snapshot(connection, result) if consume_snapshot is not None else result
    except ExtractionError:
        raise
    except Exception:
        raise ExtractionError('Extracción fallida; comprobar conexión y consultas. No se publica salida.') from None
    finally:
        if cursor is not None:
            with suppress(Exception):
                cursor.close()
        if connection is not None:
            with suppress(Exception):
                connection.rollback()
            with suppress(Exception):
                connection.close()
