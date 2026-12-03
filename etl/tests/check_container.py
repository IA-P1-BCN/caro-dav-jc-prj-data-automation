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


def prepare_query_fixture(directory):
    """Only public dummy SQL; never relax permissions of real queries or secrets.

    mkdtemp is 0700 and a restrictive umask can create 0600 files. A different
    container UID cannot read them on native Linux, even with a read-only mount.
    """
    directory = Path(directory)
    names = {f'{name}.sql' for name in ('pedidos', 'articulos', 'pagos')}
    sql = 'SELECT 1 AS fixture;\n'
    if directory.is_symlink() or any(
        path.is_symlink() or not path.is_file() or path.name not in names
        or path.read_text(encoding='utf-8') != sql for path in directory.iterdir()
    ):
        raise ValueError('Only a disposable directory containing dummy SELECT fixtures is allowed.')
    directory.chmod(0o755)
    for name in sorted(names):
        path = directory / name
        if not path.exists():
            path.write_text(sql, encoding='utf-8')
        path.chmod(0o444)


def check_native_permissions(image, uid, gid):
    """Use a Linux tmpfs, not a Docker Desktop bind, to exercise cross-UID permissions."""
    probe = run('--tmpfs', '/tmp:rw,noexec,nosuid,size=32m', '--user', '0:0',
                '-v', f'{Path(__file__).resolve()}:/review/check_container.py:ro',
                '--entrypoint', 'python', image, '-B', '-c', '''
import json, os, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, '/review')
from check_container import prepare_query_fixture
uid, gid = map(int, sys.argv[1:])
assert uid != 0
with tempfile.TemporaryDirectory(prefix='t05-native-permissions-') as temporary:
    directory = Path(temporary)
    # Private, root-owned fixture reproduces the owner/reader mismatch without
    # touching host files, secrets, database or production container privileges.
    path = directory / 'pedidos.sql'
    path.write_text('SELECT 1 AS fixture;\\n')
    path.chmod(0o600)
    code = "import sys; from pathlib import Path\\ntry: Path(sys.argv[1]).read_text()\\nexcept PermissionError: sys.exit(13)"
    def read():
        return subprocess.run([sys.executable, '-B', '-c', code, str(path)],
                              user=uid, group=gid, extra_groups=[], capture_output=True)
    assert read().returncode == 13, 'Private fixture must be inaccessible to another UID.'
    prepare_query_fixture(directory)
    assert read().returncode == 0, 'Public dummy SQL must be readable by the runtime UID.'
print(json.dumps({'native_linux_cross_uid': 'passed', 'reader_uid': uid}))
''', str(uid), str(gid))
    assert probe.returncode == 0, 'Native Linux fixture permission regression failed: ' + probe.stderr
    return json.loads(probe.stdout)


def main():
    image = 'olist-etl:t05-local'
    missing = run(image)
    assert missing.returncode == 1 and 'MYSQL_DATABASE' in missing.stderr, missing.stderr
    assert 'Traceback' not in missing.stderr
    with tempfile.TemporaryDirectory(prefix='t05 queries with spaces ') as temporary:
        prepare_query_fixture(temporary)
        readable = run('-v', f'{temporary}:/app/queries:ro', '--entrypoint', 'python',
                       image, '-B', '-c', '''
import json, os, sys
sys.path.insert(0, '/app/etl')
from src.extraction import load_queries
queries = load_queries('/app/queries')
assert os.geteuid() != 0, 'The ETL runtime must remain unprivileged.'
assert all(sql == 'SELECT 1 AS fixture;\\n' for sql in queries.values())
print(json.dumps({'fixture_sql_readable': True, 'uid': os.geteuid(), 'gid': os.getegid()}))
''')
        assert readable.returncode == 0, 'Fixture SQL is unreadable before MySQL connection: ' + readable.stderr
        runtime_user = json.loads(readable.stdout)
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
    permissions = check_native_permissions(image, runtime_user['uid'], runtime_user['gid'])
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
    print(json.dumps({'checks': ['missing-config', 'readable-fixture-sql-as-nonroot',
                                 'isolated-refused-connection', 'driver-options'],
                      'runtime': runtime, 'runtime_uid': runtime_user['uid'],
                      'permissions': permissions, 'lock_version_matches': True,
                      'real_mysql_integration': 'not_run'}))


if __name__ == '__main__':
    main()
