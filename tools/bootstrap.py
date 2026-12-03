"""Create a worktree-local Python 3.12 environment without global installs.

David Lafuente (@davidlafuentem), assisted by OpenCode. Network access only for pip installation.
"""

import argparse
import subprocess
import sys
import venv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--group', choices=('eda', 'dev'), default='dev')
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise SystemExit('Use Python 3.12 for setup; no interpreter is installed automatically.')
    directory = ROOT / '.venv'
    if directory.is_symlink() or directory.resolve().parent != ROOT:
        raise SystemExit('Refusing a shared/symlinked .venv; use an environment local to this worktree.')
    python = directory / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    if directory.exists():
        if not (directory / 'pyvenv.cfg').is_file() or not python.is_file():
            raise SystemExit('Existing .venv is not a valid environment; it was not overwritten.')
        version = subprocess.check_output(
            [str(python), '-c', 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'],
            text=True,
        ).strip()
        if version != '3.12':
            raise SystemExit('Existing .venv uses another Python version; it was not overwritten.')
    else:
        # Standalone macOS interpreters may locate libpython relative to the real executable.
        # Symlinks on POSIX preserve that location; Windows uses the normal venv launcher.
        venv.EnvBuilder(with_pip=True, symlinks=sys.platform != 'win32').create(directory)
    lock = ROOT / 'requirements' / f'{args.group}.lock'
    if not lock.is_file():
        raise SystemExit(f'Missing requirements/{args.group}.lock; do not guess dependency versions.')
    subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(lock)], check=True, cwd=ROOT)
    subprocess.run([str(python), '-m', 'pip', 'check'], check=True, cwd=ROOT)
    print(f'Environment ready: .venv, Python 3.12, group {args.group}. No global packages installed.')


if __name__ == '__main__':
    main()
