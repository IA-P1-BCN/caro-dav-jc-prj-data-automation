"""Build and test assembled T02/T04/T05 with disposable synthetic MySQL, never Compose.

David Lafuente (@davidlafuentem), assisted by OpenCode.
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
    parser.add_argument('--project', type=Path, required=True,
                        help='Project sources mounted read-only; only a new synthetic database is written')
    args = parser.parse_args()
    project = args.project.resolve()
    required = ['queries/pedidos.sql', 'queries/articulos.sql', 'queries/pagos.sql',
                'scripts/queries.sh', 'tools/bootstrap.py', 'etl/tests/fixtures/mysql-seed.sql',
                'etl/tests/probe_mysql.py', 'etl/tests/integration_mysql.py']
    for name in required:
        if not (project / name).is_file():
            raise SystemExit(f'Incomplete integration copy: missing {name}')
    schemas = sorted((project / 'db/schema').glob('*.sql'))
    if not schemas:
        raise SystemExit('Missing authoritative MySQL schemas.')
    inputs = required + ['compose.yaml', 'etl/Dockerfile', 'etl/requirements.lock', 'etl/main.py',
                         'etl/src/extraction.py', 'etl/tests/fixtures/results.json', 'scripts/lib.sh',
                         'requirements/dev.lock', 'pyproject.toml',
                         'openspec/changes/define-initial-data-contract/specs/olist-data/spec.md']
    inputs += [str(path.relative_to(project)) for path in schemas]
    inputs += [str(path.relative_to(project)) for path in (project / 'queries/checks').glob('*.sql')]

    def input_hashes():
        return {name: hashlib.sha256((project / name).read_bytes()).hexdigest()
                for name in sorted(set(inputs))}

    hashes_before = input_hashes()
    # Read the authoritative Compose image but never execute its services or load .env.
    image = re.search(r'^\s+image:\s+(mysql:[^\s#]+)', (project / 'compose.yaml').read_text(), re.MULTILINE)
    if image is None:
        raise SystemExit('Cannot identify the MySQL image from Compose.')
    mysql_image = image.group(1)
    identity = uuid.uuid4().hex
    network = f't05-check-{identity}'
    database = f't05-mysql-{identity}'
    etl_image = f'olist-etl:t05-check-{identity}'
    reports = project / '.artifacts' / 't05-integration' / identity
    reports.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, MYSQL_ROOT_PASSWORD=secrets.token_hex(24), MYSQL_PASSWORD=secrets.token_hex(24),
               MYSQL_USER='fixture', MYSQL_DATABASE='t05_fixture')
    credentials = ('MYSQL_ROOT_PASSWORD', 'MYSQL_PASSWORD', 'MYSQL_USER', 'MYSQL_DATABASE')

    def run(arguments, *, stdin=None, timeout=180, label=None, check=True):
        result = subprocess.run(arguments, input=stdin, env=env, capture_output=True, text=True, timeout=timeout)
        text = result.stdout + result.stderr
        for key in ('MYSQL_ROOT_PASSWORD', 'MYSQL_PASSWORD'):
            text = text.replace(env[key], '[redacted]')
        if label:
            (reports / f'{label}.log').write_text(text, encoding='utf-8')
        if check and result.returncode:
            raise RuntimeError(f'{label or arguments[0]} failed; inspect redacted report {reports}')
        return result

    env_flags = [part for key in credentials for part in ('-e', key)]
    clients = []

    def client_flags(label):
        # A timed-out `docker run --rm` may still leave a client running. Name it
        # before starting so finally can remove only this run's own resources.
        name = f't05-{label}-{identity}'
        clients.append(name)
        return ['--name', name, '--label', f'olist.t05.run={identity}']

    created_network = False
    created_database = False
    result = {'status': 'failed', 'mysql_image': mysql_image, 'etl_image': etl_image,
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'code': {'revision': subprocess.check_output(
                  ['git', '-C', str(project), 'rev-parse', 'HEAD'], text=True).strip(),
                       'dirty': bool(subprocess.check_output(
                           ['git', '-C', str(project), 'status', '--porcelain'], text=True).strip())},
              'input_sha256': hashes_before, 'compose_services_started': False,
              'olist_data': False, 'published': False,
              'resources': {'network': network, 'container': database, 'clients': clients}}
    try:
        run(['docker', 'build', '-t', etl_image, str(project / 'etl')], label='build', timeout=240)
        created_network = True
        run(['docker', 'network', 'create', '--internal', network], label='network')
        # Track the attempt before docker run: a timeout can leave a created container.
        created_database = True
        run(['docker', 'run', '-d', '--name', database, '--network', network, '--network-alias', 'mysql',
             '--mount', 'type=tmpfs,destination=/var/lib/mysql,tmpfs-size=536870912',
             *env_flags, mysql_image], label='mysql-start', timeout=240)
        ready_command = ['docker', 'exec', database, 'sh', '-c',
                         'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h127.0.0.1 -u "$MYSQL_USER" '
                         '-D "$MYSQL_DATABASE" --batch --skip-column-names -e "SELECT 1"']
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            ready = run(ready_command, check=False, timeout=15)
            if ready.returncode == 0 and ready.stdout.strip() == '1':
                break
            time.sleep(2)
        else:
            run(['docker', 'logs', database], label='mysql-startup')
            raise RuntimeError('Disposable MySQL did not become ready.')
        version_command = ready_command[:-1] + [ready_command[-1].replace('SELECT 1', 'SELECT VERSION()')]
        result['mysql_server_version'] = run(version_command).stdout.strip()
        result['image_ids'] = {name: run(['docker', 'image', 'inspect', '--format', '{{.Id}}', name]).stdout.strip()
                               for name in (mysql_image, etl_image)}
        sql = '\n'.join(path.read_text(encoding='utf-8') for path in schemas)
        sql += '\n' + (project / 'etl/tests/fixtures/mysql-seed.sql').read_text(encoding='utf-8')
        run(['docker', 'exec', '-i', database, 'sh', '-c',
             'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot --default-character-set=utf8mb4 "$MYSQL_DATABASE"'],
            stdin=sql, label='seed')
        run(['docker', 'run', '--rm', *client_flags('queries'), '--network', network, '--read-only',
             '-v', f'{project}:/review:ro', *env_flags, '--entrypoint', 'bash', mysql_image,
             '/review/scripts/queries.sh', 'check'], label='t04-checks')
        probe = run(['docker', 'run', '--rm', *client_flags('probe'), '--network', network, '--read-only',
                     '-v', f'{project}:/review:ro', *env_flags, '-e', 'T05_DISPOSABLE_FIXTURE=1',
                     '--entrypoint', 'python', etl_image, '-B', '/review/etl/tests/probe_mysql.py'], label='probe')
        result['probe'] = json.loads(probe.stdout)
        cli = run(['docker', 'run', '--rm', *client_flags('cli'), '--network', network, '--read-only',
                   '-v', f'{project / "queries"}:/app/queries:ro', *env_flags, etl_image], label='cli')
        report = json.loads(cli.stdout)
        assert report == {'status': 'extracted_not_validated', 'published': False,
                          'rows': {'pedidos': 3, 'articulos': 4, 'pagos': 3}}, report
        result['cli'] = report
        if input_hashes() != hashes_before:
            raise RuntimeError('Integration sources changed during the test; repeat on stable inputs.')
        result['status'] = 'passed'
    finally:
        cleanup = []
        for name in clients:
            exists = run(['docker', 'container', 'inspect', '--format', '{{.Id}}', name], check=False)
            if exists.returncode == 0:
                cleanup.append(run(['docker', 'rm', '-fv', name], check=False,
                                   label=f'cleanup-{name}').returncode == 0)
        if created_database:
            exists = run(['docker', 'container', 'inspect', '--format', '{{.Id}}', database], check=False)
            if exists.returncode == 0:
                cleanup.append(run(['docker', 'rm', '-fv', database], check=False,
                                   label='cleanup-mysql').returncode == 0)
        if created_network:
            exists = run(['docker', 'network', 'inspect', '--format', '{{.Id}}', network], check=False)
            if exists.returncode == 0:
                cleanup.append(run(['docker', 'network', 'rm', network], check=False,
                                   label='cleanup-network').returncode == 0)
        # A successful remove or an already absent object must be confirmed. A
        # daemon/permission failure is not proof of absence.
        remaining = run(['docker', 'ps', '-aq', '--filter', f'name={identity}'], check=False)
        networks = run(['docker', 'network', 'ls', '-q', '--filter', f'name={network}'], check=False)
        cleanup.extend([remaining.returncode == 0 and not remaining.stdout.strip(),
                        networks.returncode == 0 and not networks.stdout.strip()])
        result['temporary_resources_removed'] = all(cleanup)
        if not result['temporary_resources_removed']:
            result['status'] = 'cleanup_failed'
        result['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (reports / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(f'Integration {result["status"]}; report: {reports / "result.json"}')
        if not result['temporary_resources_removed']:
            raise RuntimeError('Temporary resource cleanup incomplete; inspect the report before retrying.')


if __name__ == '__main__':
    main()
