"""Isolated Docker MySQL integration of pending T05 source and T06, no Compose.

David Lafuente (@davidlafuentem), assisted by OpenCode. Creates only per-run synthetic
resources and redacted ignored evidence; no original CSVs, shared output or permanent account.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
import uuid


MYSQL_SERVER_ENV = ('MYSQL_ROOT_PASSWORD', 'MYSQL_PASSWORD', 'MYSQL_USER', 'MYSQL_DATABASE')


def environment_flags(keys):
    return [part for key in keys for part in ('-e', key)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extraction-project', type=Path, required=True)
    parser.add_argument('--data-dir', type=Path, help='Explicit real-Olist mode; existing verified originals, read-only')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    dependency = args.extraction_project.resolve()
    data_dir = args.data_dir.resolve() if args.data_dir else None
    original_hashes = None
    if data_dir:
        import sys
        sys.path.insert(0, str(root / 'tools'))
        from eda_runner import verify_inputs
        original_hashes = verify_inputs(root, data_dir)['csv_sha256']
        if len(original_hashes) != 9:
            raise SystemExit('Real integration requires all nine verified original CSVs.')
    required = ('etl/src/extraction.py', 'etl/tests/fixtures/mysql-seed.sql')
    for name in required:
        if not (dependency / name).is_file():
            raise SystemExit('Missing T05 dependency; pass its verified worktree explicitly.')
    import re
    image = re.search(r'^\s+image:\s+(mysql:[^\s#]+)', (root / 'compose.yaml').read_text(), re.MULTILINE).group(1)
    identity = uuid.uuid4().hex
    network, database, client, importer = (f't06-{label}-{identity}' for label in ('network', 'mysql', 'probe', 'import'))
    reports = root / '.artifacts/t06-mysql' / identity
    reports.mkdir(parents=True, mode=0o700)
    env = dict(os.environ, MYSQL_ROOT_PASSWORD=secrets.token_hex(24), MYSQL_PASSWORD=secrets.token_hex(24),
               MYSQL_USER='fixture', MYSQL_DATABASE='t06_fixture', MYSQL_HOST='mysql',
               ETL_TIMEOUT_SECONDS='120', PYTHONPATH='/review:/dependency', T06_DISPOSABLE_FIXTURE='1')
    env['T06_OLIST_DISPOSABLE'] = '1'
    flags = [part for key in ('MYSQL_ROOT_PASSWORD', 'MYSQL_PASSWORD', 'MYSQL_USER', 'MYSQL_DATABASE',
                              'MYSQL_HOST', 'ETL_TIMEOUT_SECONDS', 'PYTHONPATH', 'T06_DISPOSABLE_FIXTURE')
             for part in ('-e', key)]
    server_flags = environment_flags(MYSQL_SERVER_ENV)
    def run(arguments, *, stdin=None, timeout=180, check=True, label=None):
        process = subprocess.run(arguments, input=stdin, env=env, capture_output=True, text=True, timeout=timeout)
        text = process.stdout + process.stderr
        for key in ('MYSQL_ROOT_PASSWORD', 'MYSQL_PASSWORD'):
            text = text.replace(env[key], '[redacted]')
        if label:
            (reports / f'{label}.log').write_text(text)
        if check and process.returncode:
            raise RuntimeError(f'{label or arguments[0]} failed; inspect redacted T06 evidence.')
        return process
    sources = list((root / 'etl/publication').glob('*.py')) + list((root / 'queries').rglob('*.sql'))
    sources += list((root / 'db/schema').glob('*.sql')) + [dependency / name for name in required]
    sources += [Path(__file__), root / 'tests/python/probe_t06_mysql.py']
    if data_dir:
        sources += [root / 'tests/python/probe_t06_olist.py', root / 'etl/publication/Dockerfile',
                    root / 'scripts/import-olist.sh', root / 'scripts/lib.sh', root / 'data/SHA256SUMS']
    def hashes():
        return {('t05/' + str(path.relative_to(dependency)) if path.is_relative_to(dependency)
                 else str(path.relative_to(root))): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    before = hashes()
    result = {'status': 'failed', 'run': identity, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'mysql_image': image, 'sources_sha256': before, 'real_olist': bool(data_dir),
              'original_csv_sha256': original_hashes,
              'compose_started': False, 'resources': {'network': network, 'database': database, 'client': client}}
    network_attempted = database_attempted = client_attempted = import_attempted = False
    try:
        run(['docker', 'image', 'inspect', image])
        run(['docker', 'image', 'inspect', 'olist-etl:t05-local'])
        publication_image = f'olist-etl:t06-check-{identity}'
        if data_dir:
            run(['docker', 'build', '--build-context', f'extraction={dependency / "etl"}',
                 '-f', str(root / 'etl/publication/Dockerfile'), '-t', publication_image, str(root)],
                label='publication-build', timeout=300)
        network_attempted = True
        run(['docker', 'network', 'create', '--internal', network])
        database_attempted = True
        run(['docker', 'run', '-d', '--name', database, '--network', network, '--network-alias', 'mysql',
             '--mount', f'type=tmpfs,destination=/var/lib/mysql,tmpfs-size={2147483648 if data_dir else 536870912}',
             '-v', f'{root / "db/init"}:/docker-entrypoint-initdb.d:ro',
             *server_flags, image, '--local-infile=1', '--character-set-server=utf8mb4',
             '--collation-server=utf8mb4_0900_ai_ci'], label='mysql-start')
        ready = ['docker', 'exec', database, 'sh', '-c',
                 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h127.0.0.1 -u"$MYSQL_USER" -D"$MYSQL_DATABASE" '
                 '--batch --skip-column-names -e "SELECT 1"']
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            process = run(ready, check=False, timeout=15)
            if process.returncode == 0 and process.stdout.strip() == '1':
                break
            running = run(['docker', 'inspect', '--format', '{{.State.Running}}', database], check=False)
            if running.returncode == 0 and running.stdout.strip() == 'false':
                run(ready, check=False, timeout=15, label='readiness-failure')
                run(['docker', 'logs', database], check=False, label='mysql-startup-failure')
                raise RuntimeError('Isolated MySQL stopped during initialization; inspect startup evidence.')
            time.sleep(2)
        else:
            run(ready, check=False, timeout=15, label='readiness-failure')
            run(['docker', 'logs', database], check=False, label='mysql-startup-failure')
            raise RuntimeError('Isolated MySQL did not become ready; inspect startup/readiness evidence.')
        if data_dir:
            import_attempted = True
            run(['docker', 'run', '--rm', '--name', importer, '--network', network, '--read-only',
                 '-v', f'{data_dir}:/data/raw:ro', '-v', f'{root / "data/SHA256SUMS"}:/data/SHA256SUMS:ro',
                 '-v', f'{root / "db"}:/db:ro', '-v', f'{root / "scripts"}:/scripts:ro',
                 *server_flags, '--entrypoint', 'bash', image, '/scripts/import-olist.sh'], label='import', timeout=900)
            sql = ''
        else:
            sql = '\n'.join(path.read_text() for path in sorted((root / 'db/schema').glob('*.sql')))
            sql += '\n' + (dependency / 'etl/tests/fixtures/mysql-seed.sql').read_text()
        sql += "\nREVOKE ALL PRIVILEGES, GRANT OPTION FROM 'fixture'@'%';\nGRANT SELECT ON t06_fixture.* TO 'fixture'@'%';\n"
        run(['docker', 'exec', '-i', database, 'sh', '-c',
             'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot --default-character-set=utf8mb4 "$MYSQL_DATABASE"'],
            stdin=sql, label='seed')
        client_attempted = True
        runtime_flags = flags
        if data_dir:
            runtime_keys = ('MYSQL_PASSWORD', 'MYSQL_USER', 'MYSQL_DATABASE', 'MYSQL_HOST',
                            'ETL_TIMEOUT_SECONDS', 'T06_OLIST_DISPOSABLE')
            runtime_flags = [part for key in runtime_keys for part in ('-e', key)]
        probe = run(['docker', 'run', '--rm', '--name', client, '--network', network, '--read-only',
                     '--tmpfs', f'/tmp:rw,noexec,nosuid,size={"512m" if data_dir else "64m"}', '-v', f'{root}:/review:ro',
                     '-v', f'{root / "queries"}:/queries:ro',
                     '-v', f'{dependency / "etl/src"}:/dependency/src:ro', '--workdir', '/app' if data_dir else '/review',
                     *runtime_flags, '--entrypoint', 'python', publication_image if data_dir else 'olist-etl:t05-local', '-B',
                     f'/review/tests/python/probe_t06_{"olist" if data_dir else "mysql"}.py'], label='probe', timeout=1500)
        result['probe'] = json.loads(probe.stdout)
        assert result['probe']['status'] == 'passed'
        assert hashes() == before, 'Sources changed during integration'
        if data_dir:
            assert verify_inputs(root, data_dir)['csv_sha256'] == original_hashes, 'Original inputs changed'
            result['publication_image'] = run(['docker', 'image', 'inspect', '--format', '{{.Id}}', publication_image]).stdout.strip()
        result['status'] = 'passed'
    finally:
        cleanup = []
        for name, attempted in ((client, client_attempted), (importer, import_attempted), (database, database_attempted)):
            if attempted:
                found = run(['docker', 'ps', '-aq', '--filter', f'name=^/{name}$'], check=False)
                cleanup.append(found.returncode == 0)
                if found.returncode == 0 and found.stdout.strip():
                    cleanup.append(run(['docker', 'rm', '-fv', name], check=False).returncode == 0)
                remaining = run(['docker', 'ps', '-aq', '--filter', f'name=^/{name}$'], check=False)
                cleanup.append(remaining.returncode == 0 and not remaining.stdout.strip())
        if network_attempted:
            found = run(['docker', 'network', 'ls', '-q', '--filter', f'name=^{network}$'], check=False)
            cleanup.append(found.returncode == 0)
            if found.returncode == 0 and found.stdout.strip():
                cleanup.append(run(['docker', 'network', 'rm', network], check=False).returncode == 0)
            remaining = run(['docker', 'network', 'ls', '-q', '--filter', f'name=^{network}$'], check=False)
            cleanup.append(remaining.returncode == 0 and not remaining.stdout.strip())
        result['resources_removed'] = all(cleanup)
        if not result['resources_removed']:
            result['status'] = 'cleanup_failed'
        result['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (reports / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
        print(f'T06 MySQL {result["status"]}; evidence: {reports.relative_to(root) / "result.json"}')
        if not result['resources_removed']:
            raise RuntimeError('Isolated T06 resources not confirmed removed; inspect evidence.')


if __name__ == '__main__':
    main()
