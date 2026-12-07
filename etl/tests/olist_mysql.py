"""Explicit real-Olist test: verified CSVs, isolated MySQL and SELECT-only ETL user.

David Lafuente (@davidlafuentem), assisted by OpenCode. Never starts shared Compose services.
Local reports may contain T04 example order references; keep them ignored and unpublished.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time
import uuid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--data-dir', type=Path, required=True, help='Existing verified originals, mounted read-only')
    args = parser.parse_args()
    project, data_dir = args.project.resolve(), args.data_dir.resolve()

    # Reuse T02's manifest verification rather than a second data-hash policy.
    import sys
    sys.path.insert(0, str(project / 'tools'))
    from eda_runner import verify_inputs
    hashes = verify_inputs(project, data_dir)['csv_sha256']
    if len(hashes) != 9:
        raise SystemExit('This test requires the nine verified originals.')
    identity = uuid.uuid4().hex
    network, database, volume = (f't05-olist-{name}-{identity}' for name in ('network', 'mysql', 'data'))
    etl_image = f'olist-etl:t05-olist-{identity}'
    mysql_image = re.search(r'^\s+image:\s+(mysql:[^\s#]+)',
                            (project / 'compose.yaml').read_text(), re.MULTILINE).group(1)
    reports = project / '.artifacts/t05-olist' / identity
    probe = subprocess.run(['git', '-C', str(project), 'check-ignore', '-q', '--no-index',
                            str(reports / '.env')], capture_output=True)
    if probe.returncode:
        raise SystemExit('Refusing to store test credentials/reports outside ignored paths.')
    reports.mkdir(parents=True, exist_ok=False)
    root_password, import_password, reader_password = (secrets.token_hex(24) for _ in range(3))
    env = dict(os.environ, MYSQL_ROOT_PASSWORD=root_password, MYSQL_DATABASE='olist',
               MYSQL_USER='importer', MYSQL_PASSWORD=import_password)
    secret_file = reports / '.env'
    with open(secret_file, 'x', encoding='utf-8', opener=lambda p, f: os.open(p, f, 0o600)) as stream:
        stream.write(f'MYSQL_DATABASE=olist\nMYSQL_HOST=mysql\nMYSQL_PORT=3306\n'
                     f'MYSQL_USER=etl_read\nMYSQL_PASSWORD={reader_password}\nT05_OLIST_DISPOSABLE=1\n')
    flags = [part for key in ('MYSQL_ROOT_PASSWORD', 'MYSQL_DATABASE', 'MYSQL_USER', 'MYSQL_PASSWORD')
             for part in ('-e', key)]
    sources = ['compose.yaml', 'data/SHA256SUMS', 'docs/evidence/olist-profile.json',
               'etl/Dockerfile', 'etl/requirements.lock', 'etl/main.py', 'etl/src/extraction.py',
               'etl/tests/olist_mysql.py', 'etl/tests/probe_olist.py', 'scripts/import-olist.sh',
               'scripts/lib.sh', 'scripts/queries.sh']
    sources += [str(p.relative_to(project)) for folder in ('queries', 'db')
                for p in (project / folder).rglob('*') if p.is_file()]

    def source_hashes():
        return {name: hashlib.sha256((project / name).read_bytes()).hexdigest() for name in sorted(sources)}

    result = {'status': 'failed', 'run_id': identity, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'olist_data': True, 'published': False, 'compose_services_started': False,
              'data_hashes': hashes, 'source_hashes': source_hashes(),
              'code': {'revision': subprocess.check_output(['git', '-C', str(project), 'rev-parse', 'HEAD'], text=True).strip(),
                       'dirty': bool(subprocess.check_output(['git', '-C', str(project), 'status', '--porcelain']).strip())},
              'resources': {'network': network, 'container': database, 'volume': volume},
              'etl_image': etl_image, 'mysql_image': mysql_image,
              'reader_credentials': 'ignored per-run .env; never recorded in report'}
    clients = []

    def run(arguments, *, stdin=None, timeout=300, label=None, check=True):
        p = subprocess.run(arguments, input=stdin, env=env, capture_output=True, text=True, timeout=timeout)
        text = p.stdout + p.stderr
        for secret in (root_password, import_password, reader_password):
            text = text.replace(secret, '[redacted]')
        if label:
            (reports / f'{label}.log').write_text(text, encoding='utf-8')
        if check and p.returncode:
            raise RuntimeError(f'{label or arguments[0]} failed; inspect ignored, redacted local report.')
        return p

    def client(name):
        value = f't05-olist-{name}-{identity}'
        clients.append(value)
        return ['docker', 'run', '--rm', '--name', value, '--network', network, '--read-only']

    try:
        run(['docker', 'build', '-t', etl_image, str(project / 'etl')], label='build', timeout=600)
        run(['docker', 'network', 'create', '--internal', network], label='network')
        run(['docker', 'volume', 'create', volume], label='volume')
        run(['docker', 'run', '-d', '--name', database, '--network', network, '--network-alias', 'mysql',
             '--mount', f'type=volume,source={volume},destination=/var/lib/mysql',
             '-v', f'{project / "db/init"}:/docker-entrypoint-initdb.d:ro',
             *flags, mysql_image, '--local-infile=1', '--character-set-server=utf8mb4',
             '--collation-server=utf8mb4_0900_ai_ci'], label='mysql-start')
        ready = ['docker', 'exec', database, 'sh', '-c',
                 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h127.0.0.1 -u "$MYSQL_USER" --batch --skip-column-names -e "SELECT 1"']
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            p = run(ready, timeout=15, check=False)
            if p.returncode == 0 and p.stdout.strip() == '1':
                break
            time.sleep(2)
        else:
            raise RuntimeError('Temporary Olist MySQL did not become ready.')
        run(client('import') + ['-v', f'{data_dir}:/data/raw:ro',
            '-v', f'{project / "data/SHA256SUMS"}:/data/SHA256SUMS:ro',
            '-v', f'{project / "db"}:/db:ro', '-v', f'{project / "scripts"}:/scripts:ro',
            *flags, '--entrypoint', 'bash', mysql_image, '/scripts/import-olist.sh'], label='import', timeout=900)
        # Reader provisioning changes only this new disposable server, using stdin,
        # not command-line passwords or changes to shared initialization scripts.
        run(['docker', 'exec', '-i', database, 'sh', '-c',
             'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot'], stdin=(
                 f"CREATE USER 'etl_read'@'%' IDENTIFIED BY '{reader_password}';\n"
                 "GRANT SELECT ON olist.* TO 'etl_read'@'%';\n"), label='create-reader')
        run(client('checks') + ['-v', f'{project}:/review:ro', '--env-file', str(secret_file),
            '--entrypoint', 'bash', mysql_image, '/review/scripts/queries.sh', 'check'], label='t04-checks', timeout=600)
        p = run(client('probe') + ['-v', f'{project}:/review:ro', '--env-file', str(secret_file),
            '--entrypoint', 'python', etl_image, '-B', '/review/etl/tests/probe_olist.py'], label='probe', timeout=600)
        result['probe'] = json.loads(p.stdout)
        p = run(client('cli') + ['-v', f'{project / "queries"}:/app/queries:ro', '--env-file', str(secret_file),
            etl_image], label='cli', timeout=600)
        result['cli'] = json.loads(p.stdout)
        assert result['cli']['status'] == 'extracted_not_validated' and not result['cli']['published']
        assert result['cli']['rows'] == result['probe']['rows']
        # Exercise the actual ETL service and its authorized query mount. Only the
        # per-run network, image, credentials and unused output directory differ;
        # --no-deps prevents Compose from starting mysql/importer/other services.
        output = reports / 'output'
        output.mkdir()
        override = reports / 'compose.test.yaml'
        env_path = json.dumps(str(secret_file))
        override.write_text(
            'services:\n'
            f'  mysql:\n    env_file: !override\n      - {env_path}\n'
            f'  importer:\n    env_file: !override\n      - {env_path}\n'
            f'  etl:\n    image: {json.dumps(etl_image)}\n'
            f'    env_file: !override\n      - {env_path}\n'
            f'    volumes:\n      - type: bind\n        source: {json.dumps(str(output))}\n'
            '        target: /app/output\n'
            f'networks:\n  default:\n    external: true\n    name: {json.dumps(network)}\n',
            encoding='utf-8')
        compose_name = f't05-olist-compose-{identity}'
        clients.append(compose_name)
        p = run(['docker', 'compose', '--project-name', f't05-olist-{identity}',
                 '--project-directory', str(project), '--env-file', str(secret_file),
                 '-f', str(project / 'compose.yaml'), '-f', str(override), '--profile', 'etl',
                 'run', '--rm', '--no-deps', '--pull', 'never', '--name', compose_name, 'etl'],
                label='compose-etl', timeout=600)
        result['isolated_compose_etl'] = json.loads(p.stdout)
        assert result['isolated_compose_etl'] == result['cli'], 'Compose ETL differs from direct CLI.'
        assert not any(output.iterdir()), 'T05 unexpectedly wrote output files.'
        result['isolated_compose_etl_tested'] = True
        result['shared_compose_services_started'] = False
        result['compose_services_started'] = True
        result['compose_override_sha256'] = hashlib.sha256(override.read_bytes()).hexdigest()
        if verify_inputs(project, data_dir)['csv_sha256'] != hashes or source_hashes() != result['source_hashes']:
            raise RuntimeError('Inputs or test sources changed during the Olist test.')
        result['images'] = {name: run(['docker', 'image', 'inspect', '--format', '{{.Id}}', name]).stdout.strip()
                            for name in (mysql_image, etl_image)}
        result['status'] = 'passed'
    finally:
        # Names are UUID-owned by this run; originals are read-only and never removed.
        for name in clients + [database]:
            p = run(['docker', 'container', 'inspect', '--format', '{{.Id}}', name], check=False)
            if p.returncode == 0:
                run(['docker', 'rm', '-fv', name], label=f'cleanup-{name}', check=False)
        for kind, name in [('network', network), ('volume', volume)]:
            p = run(['docker', kind, 'inspect', '--format', '{{.Name}}', name], check=False)
            if p.returncode == 0:
                run(['docker', kind, 'rm', name], label=f'cleanup-{kind}', check=False)
        confirmations = [run(['docker', 'ps', '-aq', '--filter', f'name={identity}'], check=False),
                         run(['docker', 'network', 'ls', '-q', '--filter', f'name={network}'], check=False),
                         run(['docker', 'volume', 'ls', '-q', '--filter', f'name={volume}'], check=False)]
        result['temporary_resources_removed'] = all(p.returncode == 0 and not p.stdout.strip() for p in confirmations)
        if not result['temporary_resources_removed']:
            result['status'] = 'cleanup_failed'
        result['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (reports / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(f'Olist test {result["status"]}; local ignored report: {reports.relative_to(project) / "result.json"}')
        if not result['temporary_resources_removed']:
            raise RuntimeError('Temporary resource cleanup incomplete; inspect only this run UUID.')


if __name__ == '__main__':
    main()
