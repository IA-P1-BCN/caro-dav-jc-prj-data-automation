"""Read-only real Olist publication probe in an explicitly disposable server.

David Lafuente (@davidlafuentem), assisted by OpenCode. Only aggregate evidence leaves
the container. Published CSVs exist only in this probe's private temporary filesystem.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from etl.publication.store import resolve
from etl.src import extraction


def main():
    assert os.environ.get('T06_OLIST_DISPOSABLE') == '1'
    assert os.environ['MYSQL_DATABASE'] == 't06_fixture'
    assert os.geteuid() == 10001
    assert 'MYSQL_ROOT_PASSWORD' not in os.environ
    assert str(Path(extraction.__file__)).startswith('/app/etl/src/')
    assert str(Path(sys.modules[resolve.__module__].__file__)).startswith('/app/etl/publication/')
    reference = json.loads(Path('/review/docs/evidence/olist-profile.json').read_bytes())
    expected_counts = dict(zip(('pedidos', 'articulos', 'pagos'), (
        reference['population']['delivered_orders'], reference['population']['delivered_item_rows'],
        reference['population']['delivered_payment_rows']), strict=True))
    expected_totals = dict(zip(('articulos.price', 'articulos.freight_value', 'pagos.payment_value'),
                              (reference['delivered_totals'][key] for key in ('products', 'freight', 'payments')),
                              strict=True))
    with tempfile.TemporaryDirectory(prefix='t06 real olist publication ') as temporary:
        summaries = []
        first_files = first_source = None
        for _ in range(2):
            cli = subprocess.run([sys.executable, '-B', '-m', 'etl.publication', '--queries-dir', '/queries',
                                  '--output-dir', temporary], capture_output=True, text=True, timeout=600)
            assert cli.returncode == 0, cli.stderr  # Controlled error only; never export raw rows.
            summary = json.loads(cli.stdout)
            assert summary['status'] == 'published' and summary['rows'] == expected_counts
            bundle = resolve(temporary)
            assert bundle.manifest['totales_brl'] == expected_totals
            assert bundle.manifest['advertencias']['pedidos_sin_pago'] == reference['population']['delivered_without_payments']
            assert os.environ['MYSQL_PASSWORD'] not in json.dumps(bundle.manifest)
            observed_files = {name: info['sha256'] for name, info in bundle.manifest['archivos'].items()}
            if first_files is None:
                first_files, first_source = observed_files, bundle.manifest['origen']['hashes']
            else:
                assert observed_files == first_files
                assert bundle.manifest['origen']['hashes'] == first_source
            summaries.append(summary)
        assert summaries[0]['generation'] != summaries[1]['generation']
        assert (Path(temporary) / 'generaciones' / summaries[0]['generation']).is_dir()
        print(json.dumps({'status': 'passed', 'real_olist': True, 'rows': expected_counts,
                          'totals_brl': expected_totals, 'csv_sha256': first_files,
                          'source_sha256': first_source, 'warnings': bundle.manifest['advertencias'],
                          'snapshot': bundle.manifest['origen']['snapshot'],
                          'code': bundle.manifest['codigo'], 'same_business_content_twice': True,
                          'previous_generation_retained': True, 'writer_uid': 10001,
                          'publication_storage': 'private temporary container filesystem'}))


if __name__ == '__main__':
    main()
