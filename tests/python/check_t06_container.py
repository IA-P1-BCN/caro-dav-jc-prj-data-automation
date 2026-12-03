"""Explicit isolated Docker boundary check, never run automatically by pytest.

David Lafuente (@davidlafuentem), assisted by OpenCode. Uses an already present
T05 image solely as Python 3.12 runtime, no network, build, extraction or database.
"""

import json
from pathlib import Path
import subprocess
import uuid


def main():
    root = Path(__file__).resolve().parents[2]
    image = 'olist-etl:t05-local'
    volume = 't06-synthetic-' + uuid.uuid4().hex

    def command(*args):
        return subprocess.run(args, check=True, capture_output=True, text=True, timeout=90).stdout

    def run(user, mode, code):
        return command('docker', 'run', '--rm', '--network', 'none', '--read-only',
                       '--user', user, '-v', f'{root}:/review:ro', '-v', f'{volume}:/output:{mode}',
                       '--workdir', '/review', '--entrypoint', 'python', image, '-B', '-c', code)

    command('docker', 'image', 'inspect', image)
    command('docker', 'volume', 'create', volume)
    try:
        # Only this disposable synthetic volume is initialized; production paths are not mounted.
        run('0:0', 'rw', "import os; os.chown('/output',10001,10001); os.chmod('/output',0o700)")
        writer = json.loads(run('10001:10001', 'rw', '''
import json, os, sys
from pathlib import Path
sys.path.insert(0, '/review/tests/python')
from test_t06_publication import fixture
from etl.publication.store import publish
assert os.geteuid() == 10001
publish('/output', fixture, generation='boundary')
assert Path('/output/generaciones/boundary/pagos.csv').stat().st_mode & 0o777 == 0o600
print(json.dumps({'writer_uid':os.geteuid(),'generation':'boundary'}))
'''))
        reader = json.loads(run('10001:10001', 'ro', '''
import errno, json, os
from pathlib import Path
from etl.publication.store import resolve
assert os.geteuid() == 10001
bundle=resolve('/output')
assert bundle.generation == 'boundary'
path=Path('/output/generaciones/boundary/pagos.csv')
try:
    with path.open('ab') as stream: stream.write(b'forbidden')
except OSError as error:
    assert error.errno == errno.EROFS, error.errno
else:
    raise AssertionError('Reader mount unexpectedly writable')
assert path.read_bytes() == bundle.files['pagos.csv']
print(json.dumps({'reader_uid':os.geteuid(),'read_only_errno':errno.EROFS,'consistent':True}))
'''))
        print(json.dumps({'writer': writer, 'reader': reader, 'network': 'none'}))
    finally:
        command('docker', 'volume', 'rm', volume)


if __name__ == '__main__':
    main()
