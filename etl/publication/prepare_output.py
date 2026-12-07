"""Initialize an empty local output mount, never recursively change publication data.

David Lafuente (@davidlafuentem), assisted by OpenCode. Explicit root-only bootstrap in Docker;
the actual publisher and reader remain UID/GID 10001. This is not a recovery command.
"""

import argparse
import os
from pathlib import Path
import stat
import sys


def prepare(directory):
    root = Path(directory)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Output must be an existing plain directory.')
    info = root.stat()
    if (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (10001, 10001, 0o700):
        return 'Output already prepared; no permissions changed.'
    if any(root.iterdir()):
        raise ValueError('Output is not empty; ownership/permissions were NOT changed. Coordinate recovery.')
    os.chown(root, 10001, 10001)
    root.chmod(0o700)
    return 'Empty output initialized for UID/GID 10001; no recursive changes.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    try:
        print(prepare(args.directory))
    except (OSError, ValueError):
        print('Output preparation refused or failed; check mount, ownership and existing data. '
              'No recursive changes are performed.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
