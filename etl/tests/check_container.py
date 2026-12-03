"""Local Docker smoke checks. No database, credentials, network or output volume.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


def run(*arguments, env=None):
    return subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--read-only',
                           *arguments], capture_output=True, text=True, timeout=30, env=env)


def main():
    image = 'olist-etl:t05-local'
    missing = run(image)
    assert missing.returncode == 1 and 'MYSQL_DATABASE' in missing.stderr, missing.stderr
    assert 'Traceback' not in missing.stderr
    with tempfile.TemporaryDirectory(prefix='t05 queries with spaces ') as temporary:
        for name in ('pedidos', 'articulos', 'pagos'):
            (Path(temporary) / f'{name}.sql').write_text('SELECT 1 AS fixture;\n', encoding='utf-8')
        env = dict(os.environ, MYSQL_DATABASE='fixture', MYSQL_USER='fixture',
                   MYSQL_PASSWORD='synthetic-no-server')
        unreachable = run('-v', f'{temporary}:/app/queries:ro',
                          '-e', 'MYSQL_DATABASE', '-e', 'MYSQL_USER', '-e', 'MYSQL_PASSWORD',
                          '-e', 'MYSQL_HOST=127.0.0.1', '-e', 'MYSQL_PORT=1',
                          '-e', 'ETL_TIMEOUT_SECONDS=2', image, env=env)
        assert unreachable.returncode == 1, unreachable.stdout
        assert 'No se pudo conectar a MySQL' in unreachable.stderr, unreachable.stderr
        assert 'synthetic-no-server' not in unreachable.stderr
        assert 'Traceback' not in unreachable.stderr
    # Ensure the actual driver accepts our options: a redacted CLI error alone could mask
    # an invalid keyword rather than the intended refused connection.
    probe = run('--entrypoint', 'python', image, '-B', '-c', '''
import sys
sys.path.insert(0, '/app/etl')
import mysql.connector
from src.extraction import ExtractionError, Settings, connect_mysql
original = mysql.connector.connect
def checked_connection(**kwargs):
    try:
        return original(**kwargs)
    except mysql.connector.Error as error:
        assert error.errno == 2003, error.errno
        print('driver-options-valid; connection-refused=2003')
        raise
mysql.connector.connect = checked_connection
try:
    connect_mysql(Settings(database='fixture', user='fixture', password='synthetic',
                           host='127.0.0.1', port=1, timeout=2))
except ExtractionError:
    pass
else:
    raise AssertionError('Unexpected database connection')
''')
    assert probe.returncode == 0 and 'connection-refused=2003' in probe.stdout, probe.stderr
    info = run('--entrypoint', 'python', image, '-B', '-c',
               'import json,sys,mysql.connector; print(json.dumps({"python":sys.version.split()[0],'
               '"connector":mysql.connector.__version__}))')
    assert info.returncode == 0, info.stderr
    runtime = json.loads(info.stdout)
    # The lock is the version authority, not a second version constant in the test.
    lock = (Path(__file__).resolve().parents[1] / 'requirements.lock').read_text(encoding='utf-8')
    expected_driver = re.search(r'^mysql-connector-python==([^\s]+)', lock, re.MULTILINE)
    assert expected_driver and runtime['connector'] == expected_driver.group(1), 'Image differs from ETL lock.'
    assert runtime['python'].startswith('3.12.'), 'ETL image must use Python 3.12.'
    print(json.dumps({'checks': ['missing-config', 'isolated-refused-connection', 'driver-options'],
                      'runtime': runtime, 'lock_version_matches': True, 'real_mysql_integration': 'not_run'}))


if __name__ == '__main__':
    main()
