"""T06 operational entry point; requires the T05 snapshot-consumer interface.

David Lafuente (@davidlafuentem), assisted by OpenCode. Credentials only from environment.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from .contract import ROOT
from .mysql_source import make_producer
from .store import publish


def code_identity():
    try:
        revision = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'],
                                           stderr=subprocess.DEVNULL, text=True).strip()
        dirty = bool(subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain'],
                                            stderr=subprocess.DEVNULL, text=True).strip())
    except (OSError, subprocess.SubprocessError):
        revision, dirty = None, None
    return revision, dirty


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queries-dir', type=Path, default=ROOT / 'queries')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        # T05 owns this module; supplied on PYTHONPATH until integration, never copied here.
        from src import extraction
        settings = extraction.Settings.from_env(os.environ)
        producer = make_producer(settings, args.queries_dir, extraction=extraction)
        revision, dirty = code_identity()
        manifest = publish(args.output_dir, producer, revision=revision, dirty=dirty)
        print(json.dumps({'status': 'published', 'generation': manifest['id_ejecucion'],
                          'rows': {Path(name).stem: info['filas'] for name, info in manifest['archivos'].items()}}))
        return 0
    except Exception:
        # Driver/OS errors may contain secrets, paths or values; do not dump a traceback.
        print('Publicación no completada; revisar configuración, dependencia T05, acceso y comprobaciones. '
              'No se activa una preparación parcial.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
