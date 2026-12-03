"""T05 diagnostic CLI. David Lafuente (@davidlafuentem), assisted by OpenCode."""

import argparse
import json
import os
from pathlib import Path
import sys

from src.extraction import ExtractionError, Settings, extract, load_queries


def main(argv=None):
    parser = argparse.ArgumentParser(description='Extrae en memoria, sin validar/publicar CSV (T05).')
    parser.add_argument('--queries-dir', type=Path, default=Path(__file__).resolve().parents[1] / 'queries')
    args = parser.parse_args(argv)
    try:
        settings = Settings.from_env(os.environ)
        queries = load_queries(args.queries_dir)
        tables = extract(settings, queries)
    except ExtractionError as error:
        print(f'ERROR T05: {error}', file=sys.stderr)
        return 1
    print(json.dumps({'status': 'extracted_not_validated',
                      'published': False,
                      'rows': {name: len(table.rows) for name, table in tables.items()}}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
