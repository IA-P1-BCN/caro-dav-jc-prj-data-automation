"""Portable Task entry point for local Python checks (no database).

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

import argparse
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('check', choices=('test', 'lint', 'manual'))
    parser.add_argument('--local-env', action='store_true', help='Use this worktree\'s .venv (for CI)')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    python = str(root / '.venv' / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')) \
        if args.local_env else sys.executable
    if args.check == 'test':
        commands = [
            [python, '-B', 'docs/verification/check_t01_examples.py'],
            [python, '-B', '-m', 'pytest', '-p', 'no:cacheprovider'],
        ]
    elif args.check == 'manual':
        # A fresh UUID avoids pytest cleaning an earlier review folder via --basetemp.
        destination = root / '.artifacts' / f'manual-review-{uuid.uuid4().hex}'
        if destination.exists():
            raise SystemExit('Refusing to reuse a manual-review directory.')
        test = 'tests/python/test_eda_runner.py'
        commands = [[python, '-B', '-m', 'pytest', '-p', 'no:cacheprovider', '-q',
                     f'{test}::test_success_preserves_source_inputs_and_embeds_png',
                     f'{test}::test_error_stops_later_cells_and_preserves_source',
                     '--basetemp', str(destination)]]
        print(f'Manual-review fixtures: {destination.relative_to(root).as_posix()}', flush=True)
    else:
        # Each component opts itself into the shared checks; do not rewrite other components.
        commands = [[python, '-m', 'ruff', 'check', '--no-cache',
                     'tools', 'tests/python', 'etl', 'dashboard']]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', MPLBACKEND='Agg', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    for command in commands:
        subprocess.run(command, cwd=root, env=env, check=True)
    if args.check == 'manual':
        for path in sorted(destination.rglob('run.json')):
            state = json.loads(path.read_text(encoding='utf-8'))['status']
            print(f'{state}: {path.relative_to(root).as_posix()}')
        print('Open the successful executed notebook and compare with its synthetic source; no Olist used.')


if __name__ == '__main__':
    main()
