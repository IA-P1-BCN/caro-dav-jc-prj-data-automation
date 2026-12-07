"""T10 isolated Compose review; defaults to synthetic data, real Olist is explicit.

David Lafuente (@davidlafuentem), assisted by OpenCode. Creates only a unique local project,
new credentials, ports and output. Never points at the team's Compose project or base.
"""

import argparse
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import uuid


ROOT = Path(__file__).resolve().parents[2]


def localized(value, *, places=0):
    return f'{Decimal(value):,.{places}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, help='Nine existing verified Olist CSVs; never modified')
    parser.add_argument('--browser', type=Path, help='Optional installed Chrome executable; isolated headless screenshot')
    args = parser.parse_args()
    identity = uuid.uuid4().hex
    project = f'olist-t10-{identity}'
    artifacts = ROOT / '.artifacts/t10-compose' / identity
    artifacts.mkdir(parents=True, mode=0o700)
    data = artifacts / 'source data'
    data.mkdir()
    source_hashes = None
    if args.data_dir:
        sys.path.insert(0, str(ROOT / 'tools'))
        from eda_runner import verify_inputs
        source_hashes = verify_inputs(ROOT, args.data_dir)['csv_sha256']
        (data / 'raw').mkdir()
        for name in source_hashes:
            shutil.copyfile(args.data_dir / name, data / 'raw' / name)
            (data / 'raw' / name).chmod(0o444)
    for name in ('DATASET', 'SHA256SUMS'):
        shutil.copyfile(ROOT / 'data' / name, data / name)
    with socket.socket() as a, socket.socket() as b:
        a.bind(('127.0.0.1', 0))
        b.bind(('127.0.0.1', 0))
        mysql_port, dashboard_port = a.getsockname()[1], b.getsockname()[1]
    env_file = artifacts / 'private environment.env'
    private = {'MYSQL_ROOT_PASSWORD': secrets.token_hex(24), 'MYSQL_PASSWORD': secrets.token_hex(24),
               'MYSQL_ETL_PASSWORD': secrets.token_hex(24), 'MYSQL_USER': 'importer',
               'MYSQL_ETL_USER': 'olist_reader', 'MYSQL_DATABASE': 'olist',
               'MYSQL_HOST_PORT': mysql_port, 'DASHBOARD_HOST_PORT': dashboard_port,
               'OLIST_ENV_FILE': str(env_file), 'OLIST_DATA_ROOT': str(data),
               'OLIST_OUTPUT_DIR': str(artifacts / 'published output'), 'ETL_TIMEOUT_SECONDS': 120,
               'COMPOSE_PROJECT_NAME': project}
    with env_file.open('x', encoding='utf-8') as stream:
        env_file.chmod(0o600)
        stream.write(''.join(f'{key}={json.dumps(str(value))}\n' for key, value in private.items()))
    env = dict(os.environ, OLIST_ENV_FILE=str(env_file))
    # Keep project/path/port interpolation independent from unrelated shell configuration.
    env.update({key: str(value) for key, value in private.items()})
    compose = ['docker', 'compose', '--env-file', str(env_file), '-p', project]
    def run(command, *, label, stdin=None, check=True, timeout=600):
        # Pipes Python source and SQL carrying accents: the encoding is explicit because a
        # non-UTF-8 host locale would otherwise make the container reject its own input.
        process = subprocess.run(command, input=stdin, env=env, cwd=ROOT, capture_output=True,
                                 text=True, encoding='utf-8', timeout=timeout)
        text = process.stdout + process.stderr
        for key in ('MYSQL_ROOT_PASSWORD', 'MYSQL_PASSWORD', 'MYSQL_ETL_PASSWORD'):
            text = text.replace(private[key], '[redacted]')
        (artifacts / f'{label}.log').write_text(text, encoding='utf-8')
        if check and process.returncode:
            raise RuntimeError(f'{label} failed; inspect redacted T10 evidence')
        return process
    def task(name, **kwargs):
        return run(['task', name], label=name.replace(':', '-'), **kwargs)
    def sql(statement, *, admin=False):
        command = ('MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket -uroot' if admin else
                   'MYSQL_PWD="$MYSQL_ETL_PASSWORD" mysql -h127.0.0.1 -u"$MYSQL_ETL_USER"')
        return run([*compose, 'exec', '-T', 'mysql', 'sh', '-c',
                    command + ' --batch --skip-column-names "$MYSQL_DATABASE"'],
                   label='sql-admin' if admin else 'sql-reference', stdin=statement).stdout.strip()
    def bundle():
        code = ('import json;from etl.publication.store import resolve;'
                'b=resolve("/app/output");print(json.dumps({"generation":b.generation,'
                '"files":b.manifest["archivos"],"totals":b.manifest["totales_brl"]}))')
        process = run([*compose, '--profile', 'etl', 'run', '--rm', '--no-deps', '--entrypoint',
                       'python', 'publisher', '-B', '-c', code], label='bundle')
        return json.loads(process.stdout)
    report = {'status': 'failed', 'revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                                                                    text=True).strip(),
              'dirty': bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip()),
              'project': project, 'real_olist': bool(args.data_dir), 'original_csv_sha256': source_hashes,
              'visual_browser_review': 'not_performed', 'windows_review': 'not_performed'}
    sources = ['compose.yaml', 'Taskfile.yml', '.dockerignore', 'scripts/configure-etl-reader.sh',
               'etl/publication/prepare_output.py', 'docs/verification/t10-reference.sql',
               'tests/python/check_t10_compose.py', 'tests/python/probe_t10_dashboard.py',
               'tests/python/capture_t10_browser.py']
    report['sources_sha256'] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources}
    attempted = False
    try:
        attempted = True
        task('env:check')
        configuration = subprocess.run([*compose, '--profile', 'etl', '--profile', 'dashboard',
                                       'config', '--format', 'json'], env=env, cwd=ROOT,
                                      capture_output=True, text=True, encoding='utf-8',
                                      check=True)
        services = json.loads(configuration.stdout)['services']
        assert 'MYSQL_ROOT_PASSWORD' not in services['publisher']['environment']
        assert services['publisher']['environment']['MYSQL_USER'] == private['MYSQL_ETL_USER']
        assert services['publisher']['environment']['MYSQL_HOST'] == 'mysql'
        assert services['dashboard']['environment'] == {'DASHBOARD_DATA_DIR': '/app/output'}
        report['runtime_credentials_whitelisted'] = True
        if args.data_dir:
            task('demo', timeout=1500)  # Actual documented path, reuses only this run's verified copy.
        else:
            task('db:up')
            ddl = '\n'.join(path.read_text(encoding='utf-8') for path in sorted((ROOT / 'db/schema').glob('*.sql')))
            sql(ddl + '\n' + (ROOT / 'etl/tests/fixtures/mysql-seed.sql').read_text(encoding='utf-8'), admin=True)
            task('queries:check')
            task('etl:publish')
        first = bundle()
        task('etl:publish')
        second = bundle()
        assert first['generation'] != second['generation'] and first['files'] == second['files']
        permission_probe = '''import os,json
from etl.src.extraction import Settings,connect_mysql
import mysql.connector
c=connect_mysql(Settings.from_env(os.environ))
try:
    with c.cursor() as cursor:
        try:
            cursor.execute("UPDATE orders SET order_status=order_status WHERE order_id='t10-absent-fixture'")
        except mysql.connector.Error as error:
            assert error.errno == 1142, error.errno
            print(json.dumps({'write_denied_errno':error.errno}))
        else:
            raise AssertionError('Runtime reader unexpectedly allowed UPDATE')
finally:
    c.rollback()
    c.close()
'''
        denied = run([*compose, '--profile', 'etl', 'run', '--rm', '--no-deps', '--entrypoint',
                      'python', 'publisher', '-B', '-'], label='reader-write-denied', stdin=permission_probe)
        report['reader'] = json.loads(denied.stdout)
        task('dashboard:up')
        reference_sql = (ROOT / 'docs/verification/t10-reference.sql').read_text(encoding='utf-8')
        references = []
        labels = ['Pedidos entregados', 'Personas compradoras', 'Repiten compra',
                  'Importe registrado en pagos (BRL)', 'Entregas tardías']
        for name, start, end, state in (('all', None, None, None), ('state-sp', None, None, 'SP'),
                                        ('january-2017', '2017-01-01', '2017-01-31', None),
                                        ('january-2017-sp', '2017-01-01', '2017-01-31', 'SP')):
            values = [f"'{value}'" if value else 'NULL' for value in (start, end, state)]
            row = sql(f'SET @t10_start={values[0]}, @t10_end={values[1]}, @t10_state={values[2]};\n' + reference_sql).split('\t')
            assert len(row) == 6
            metrics = {labels[i]: (('Sin datos' if row[0] == '0' or i != 3 else 'No disponible')
                                  if value == 'NULL' else localized(value, places=2 if i >= 2 else 0)
                                  + (' %' if i in (2, 4) else '')) for i, value in enumerate(row[:5])}
            references.append({'label': name, 'start': start, 'end': end, 'state': state,
                               'metrics': metrics, 'graphs': json.loads(row[5])})
        probe = (ROOT / 'tests/python/probe_t10_dashboard.py').read_text(encoding='utf-8')
        result = run([*compose, 'exec', '-T', 'dashboard', 'python', '-B', '-'], label='dashboard-probe',
                     stdin=probe + '\nmain(' + repr(references) + ')\n')
        report['dashboard'] = json.loads(result.stdout)
        if args.browser:
            from capture_t10_browser import capture
            report['browser_capture'] = capture(args.browser, artifacts, f'http://127.0.0.1:{dashboard_port}')
            report['visual_browser_review'] = 'capture_pending_inspection'
        before_restart = sql('SELECT COUNT(*) FROM orders;')
        run([*compose, '--profile', 'dashboard', 'stop'], label='stop')
        run([*compose, '--profile', 'dashboard', 'up', '-d', '--wait', 'mysql', 'dashboard'], label='restart')
        assert sql('SELECT COUNT(*) FROM orders;') == before_restart
        assert bundle() == second
        if not args.data_dir:
            sql("UPDATE order_payments SET payment_value=-1 WHERE order_id='o1' AND payment_sequential=1;", admin=True)
            failed = run([*compose, '--profile', 'etl', 'run', '--rm', '--no-deps', 'publisher'],
                         label='controlled-negative', check=False)
            assert failed.returncode != 0 and 'T04 source blocking checks failed' in failed.stderr
            assert bundle() == second
            sql("UPDATE order_payments SET payment_value=13 WHERE order_id='o1' AND payment_sequential=1;", admin=True)
            report['synthetic_failure_preserved_previous'] = True
        if args.data_dir:
            assert verify_inputs(ROOT, args.data_dir)['csv_sha256'] == source_hashes
        assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
                   for name, digest in report['sources_sha256'].items()), 'Review source changed during execution'
        report.update(status='passed', publication=second, repeatable_csv=True, restart_preserved_data=True)
    finally:
        if attempted:
            # UUID project created by THIS run only. Never use global prune or the team's project.
            clean = run([*compose, '--profile', 'dashboard', '--profile', 'etl', '--profile', 'tools',
                         'down', '--volumes'], label='cleanup', check=False)
            removed = clean.returncode == 0
            for kind in ('container', 'volume', 'network'):
                found = run(['docker', kind, 'ls', '-aq' if kind == 'container' else '-q',
                             '--filter', f'label=com.docker.compose.project={project}'],
                            label=f'cleanup-{kind}', check=False)
                removed = removed and found.returncode == 0 and not found.stdout.strip()
            report['resources_removed'] = removed
            if not removed:
                report['status'] = 'cleanup_failed'
        (artifacts / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(f'T10 {report["status"]}; evidence: {artifacts.relative_to(ROOT) / "result.json"}')
        if report['status'] == 'cleanup_failed':
            raise RuntimeError('Isolated T10 resources not confirmed removed; inspect evidence')


if __name__ == '__main__':
    main()
