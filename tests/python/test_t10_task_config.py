"""Task migration regressions in a private copy, with a dummy Docker (no daemon/network).

David Lafuente (@davidlafuentem), assisted by OpenCode. Requires installed Task on POSIX;
this boundary check is explicitly skipped elsewhere, not represented as a Windows run.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which('docker'), 'Requires Docker Compose CLI only, no daemon')
class ComposeMigrationTests(unittest.TestCase):
    def test_old_environment_can_be_interpolated_without_reader_password(self):
        with tempfile.TemporaryDirectory(prefix='t10-compose-config-') as temporary:
            root = Path(temporary)
            shutil.copyfile(ROOT / 'compose.yaml', root / 'compose.yaml')
            (root / '.env').write_text('MYSQL_DATABASE=olist\nMYSQL_USER=olist\n'
                                     'MYSQL_PASSWORD=fictitious-importer\nMYSQL_ROOT_PASSWORD=fictitious-root\n')
            env = {key: value for key, value in os.environ.items()
                   if not key.startswith(('MYSQL', 'OLIST', 'COMPOSE'))}
            result = subprocess.run(['docker', 'compose', '--env-file', str(root / '.env'),
                                     '-f', str(root / 'compose.yaml'), '--profile', 'etl',
                                     'config', '--format', 'json'], env=env, text=True,
                                    capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, 'Old environment must not break Compose interpolation')
            services = json.loads(result.stdout)['services']
            self.assertEqual(services['publisher']['environment']['MYSQL_PASSWORD'], '')
            self.assertEqual(services['mysql']['environment']['MYSQL_PASSWORD'], 'fictitious-importer')


@unittest.skipUnless(shutil.which('task') and os.name == 'posix', 'Requires installed Task and POSIX dummy executable')
class TaskConfigurationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='t10-task-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in ('Taskfile.yml', '.env.example'):
            shutil.copyfile(ROOT / name, self.root / name)
        self.log = self.root / 'docker-called.json'
        docker = self.root / 'docker'
        docker.write_text('#!/usr/bin/env python3\nimport json,os,sys\n'
                          'from pathlib import Path\n'
                          'Path(os.environ["T10_DUMMY_LOG"]).write_text(json.dumps('
                          '{"args":sys.argv[1:],"env_file":os.environ.get("OLIST_ENV_FILE")}))\n')
        docker.chmod(0o700)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(('MYSQL', 'OLIST', 'COMPOSE'))}
        self.env.update(PATH=str(self.root) + os.pathsep + os.environ['PATH'], T10_DUMMY_LOG=str(self.log))

    def task(self, name, *variables):
        return subprocess.run(['task', name, *variables], cwd=self.root, env=self.env,
                              text=True, capture_output=True, timeout=30)

    def test_cli_selected_file_is_exported_and_passed_to_compose(self):
        path = self.root / 'another private file.env'
        result = self.task('config', f'OLIST_ENV_FILE={path}')
        self.assertEqual(result.returncode, 0, result.stderr)
        called = json.loads(self.log.read_text())
        self.assertEqual(called['env_file'], str(path))
        self.assertEqual(called['args'][:3], ['compose', '--env-file', str(path)])

    def test_exported_selected_file_is_also_supported(self):
        path = self.root / 'exported private file.env'
        self.env['OLIST_ENV_FILE'] = str(path)
        result = self.task('config')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.log.read_text())['env_file'], str(path))

    def test_explicit_task_file_overrides_a_different_exported_file_consistently(self):
        path = self.root / 'cli private file.env'
        self.env['OLIST_ENV_FILE'] = str(self.root / 'old exported file.env')
        result = self.task('config', f'OLIST_ENV_FILE={path}')
        self.assertEqual(result.returncode, 0, result.stderr)
        called = json.loads(self.log.read_text())
        self.assertEqual(called['env_file'], str(path))
        self.assertEqual(called['args'][:3], ['compose', '--env-file', str(path)])

    def test_existing_selected_file_is_never_replaced_by_copy(self):
        selected = self.root / 'existing private file.env'
        selected.write_text('preserve-existing-credentials\n')
        result = self.task('env:copy', f'OLIST_ENV_FILE={selected}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(selected.read_text(), 'preserve-existing-credentials\n')
        self.assertFalse((self.root / '.env').exists())

    def test_override_backs_up_selected_file_and_names_it_in_message(self):
        selected = self.root / 'override private file.env'
        selected.write_text('synthetic-original\n')
        result = self.task('env:override', '--yes', f'OLIST_ENV_FILE={selected}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(selected.read_bytes(), (self.root / '.env.example').read_bytes())
        backups = list(self.root.glob('override private file.env.bak.*'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(), 'synthetic-original\n')
        self.assertIn(str(selected), result.stdout)
        self.assertFalse((self.root / '.env').exists())

    def test_new_demo_stops_before_docker_and_keeps_default_env_untouched(self):
        original = self.root / '.env'
        original.write_text('default-file-must-not-be-used\n')
        selected = self.root / 'new private file.env'
        result = self.task('demo', f'OLIST_ENV_FILE={selected}')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('edit the three example passwords', result.stderr)
        self.assertEqual(selected.read_bytes(), (self.root / '.env.example').read_bytes())
        self.assertEqual(original.read_text(), 'default-file-must-not-be-used\n')
        self.assertFalse(self.log.exists(), 'No Docker/image download may precede the guard')

    def test_configured_file_reaches_validation_container(self):
        selected = self.root / 'configured file.env'
        selected.write_text('MYSQL_ROOT_PASSWORD=fictitious-root\nMYSQL_PASSWORD=fictitious-importer\n'
                            'MYSQL_ETL_PASSWORD=fictitious-reader-not-an-example\n')
        result = self.task('env:check', f'OLIST_ENV_FILE={selected}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.log.read_text())['env_file'], str(selected))
