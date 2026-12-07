"""Initialize an empty local output mount, never recursively change publication data.

David Lafuente (@davidlafuentem), assisted by OpenCode. Explicit root-only bootstrap in Docker;
the actual publisher and reader remain UID/GID 10001. This is not a recovery command.
"""

import argparse
import errno
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def _probe(directory):
    """Child only: exercise real mkdir/write/rename/unlink after dropping root permanently."""
    if os.geteuid() == 0:
        os.setgroups([])
        os.setgid(10001)
        os.setuid(10001)
    if (os.geteuid(), os.getegid()) != (10001, 10001):
        return 3  # Setup/identity failure, never a reason to change permissions.
    try:
        roots = [directory]
        generations = directory / 'generaciones'
        if generations.is_symlink():
            return 3
        if generations.exists():
            roots.append(generations)
        for root in roots:
            with tempfile.TemporaryDirectory(prefix='.t10-access-', dir=root) as temporary:
                path = Path(temporary) / 'probe'
                path.write_bytes(b'isolated permission probe')
                renamed = path.with_name('renamed')
                path.rename(renamed)
                assert renamed.read_bytes() == b'isolated permission probe'
        return 0
    except OSError as error:
        return 2 if error.errno in (errno.EACCES, errno.EPERM, errno.EROFS) else 3


def probe_access(directory):
    result = subprocess.run([sys.executable, '-B', '-c',
                             'from pathlib import Path; import sys; '
                             'from etl.publication.prepare_output import _probe; '
                             'sys.exit(_probe(Path(sys.argv[1])))', str(directory)],
                            capture_output=True, timeout=30)
    if result.returncode not in (0, 2):
        raise RuntimeError('UID 10001 access probe setup failed; no permissions changed.')
    return result.returncode == 0


def prepare(directory):
    root = Path(directory)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Output must be an existing plain directory.')
    if probe_access(root):
        return 'Output already accessible to UID/GID 10001; no permissions changed.'
    if any(root.iterdir()):
        raise ValueError('Output is not empty; ownership/permissions were NOT changed. Coordinate recovery.')
    os.chown(root, 10001, 10001)
    root.chmod(0o700)
    if not probe_access(root):
        raise ValueError('Empty output initialized but still inaccessible to UID 10001; inspect mount semantics.')
    return 'Empty output initialized for UID/GID 10001; no recursive changes.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    try:
        print(prepare(args.directory))
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
        print('Output preparation refused or failed; check mount, ownership and existing data. '
              'No recursive changes are performed.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
