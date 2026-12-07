"""T06 controlled CLI diagnostics; synthetic inputs only, no database or shared output.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from etl.publication import __main__ as cli
from etl.publication.contract import ContractError, ROOT
from etl.publication.quality import QualityError
from etl.publication.store import PublicationError, PublisherBusy, publish, resolve
from test_t06_publication import fixture


ENV = {'MYSQL_DATABASE': 'synthetic', 'MYSQL_USER': 'fixture', 'MYSQL_PASSWORD': 'PRIVATE_SECRET'}


class CliTests(unittest.TestCase):
    def invoke(self, directory):
        output, error = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            result = cli.main(['--output-dir', str(directory)])
        return result, output.getvalue(), error.getvalue()

    def test_controlled_errors_explain_failure_and_preserve_previous_generation(self):
        errors = [QualityError('Duplicate key; no row was discarded.'),
                  PublicationError('Generation already exists.'), PublisherBusy('Publisher lock exists.'),
                  ContractError('Unsupported field definition in T01.')]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            publish(root, fixture, generation='previous')
            before = resolve(root)
            for error in errors:
                with self.subTest(error=type(error).__name__), patch.dict(os.environ, ENV, clear=True), \
                     patch.object(cli, 'make_producer', return_value=fixture), \
                     patch.object(cli, 'publish', side_effect=error):
                    code, output, message = self.invoke(root)
                    self.assertEqual(code, 1)
                    self.assertEqual(output, '')
                    self.assertIn(str(error), message)
                    self.assertNotIn(ENV['MYSQL_PASSWORD'], message)
                    self.assertEqual(resolve(root).files, before.files)
                    self.assertEqual(resolve(root).generation, 'previous')

    def test_uncontrolled_errors_do_not_expose_driver_or_system_details(self):
        for error in (OSError('PRIVATE_SECRET /private/path'), RuntimeError('PRIVATE_SECRET SELECT values')):
            with self.subTest(error=type(error).__name__), patch.dict(os.environ, ENV, clear=True), \
                 patch.object(cli, 'make_producer', side_effect=error):
                code, output, message = self.invoke('/synthetic-not-accessed')
                self.assertEqual(code, 1)
                self.assertEqual(output, '')
                self.assertIn('Publicación no completada', message)
                self.assertNotIn('PRIVATE_SECRET', message)
                self.assertNotIn('/private/path', message)

    def test_real_validation_reports_duplicate_and_keeps_previous_generation(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, ENV, clear=True):
            root = Path(temporary)
            publish(root, fixture, generation='previous')
            tables, reference = fixture()
            tables['pagos'].rows.append(tables['pagos'].rows[0][:])
            with patch.object(cli, 'make_producer', return_value=lambda: (tables, reference)):
                code, output, message = self.invoke(root)
            self.assertEqual(code, 1)
            self.assertEqual(output, '')
            self.assertIn('duplicate key', message)
            self.assertEqual(resolve(root).generation, 'previous')

    def test_busy_publisher_explains_reason_before_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / '.publicacion.lock').mkdir()
            with patch.dict(os.environ, ENV, clear=True), patch.object(cli, 'make_producer') as make:
                code, output, message = self.invoke(root)
                make.return_value.assert_not_called()
            self.assertEqual(code, 1)
            self.assertEqual(output, '')
            self.assertIn('Publisher lock exists', message)
            self.assertFalse((root / 'actual.json').exists())

    def test_real_cli_imports_integrated_extraction_without_pythonpath(self):
        env = {key: value for key, value in os.environ.items()
               if key not in ENV and key not in {'PYTHONPATH', 'PYTHONHOME'}}
        result = subprocess.run([sys.executable, '-B', '-m', 'etl.publication', '--output-dir',
                                 '/synthetic-not-accessed'], cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 1)
        self.assertIn('Falta la variable obligatoria MYSQL_DATABASE', result.stderr)
        self.assertNotIn('ModuleNotFoundError', result.stderr)

    def test_successful_cli_prints_summary_only(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, ENV, clear=True), \
             patch.object(cli, 'make_producer', return_value=fixture):
            code, output, message = self.invoke(temporary)
            self.assertEqual(code, 0)
            self.assertEqual(message, '')
            self.assertEqual(json.loads(output)['rows'], {'pedidos': 6, 'articulos': 7, 'pagos': 7})
            self.assertNotIn('PRIVATE_SECRET', output)
