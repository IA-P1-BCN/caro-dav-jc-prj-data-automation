"""Synthetic mount prerequisites, no Docker or database needed.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_container


class SmokeFixtureTests(unittest.TestCase):
    def test_only_three_public_synthetic_queries_are_written(self):
        with tempfile.TemporaryDirectory() as temporary:
            check_container.prepare_query_fixture(temporary)
            files = sorted(Path(temporary).iterdir())
            self.assertEqual([p.name for p in files], ['articulos.sql', 'pagos.sql', 'pedidos.sql'])
            self.assertTrue(all(p.read_text() == 'SELECT 1 AS fixture;\n' for p in files))

    @unittest.skipIf(os.name == 'nt', 'POSIX modes; Linux cross-UID regression runs in Docker')
    def test_private_directory_and_restrictive_umask_do_not_block_container(self):
        with tempfile.TemporaryDirectory() as temporary:
            old = os.umask(0o077)
            try:
                check_container.prepare_query_fixture(temporary)
            finally:
                os.umask(old)
            self.assertEqual(stat.S_IMODE(Path(temporary).stat().st_mode), 0o755)
            for path in Path(temporary).iterdir():
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o444)

    def test_nonfixture_directory_is_rejected_without_changing_permissions_or_content(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            secret = directory / '.env'
            secret.write_text('SYNTHETIC_ONLY=do-not-touch\n')
            secret.chmod(0o600)
            modes = (directory.stat().st_mode, secret.stat().st_mode)
            with self.assertRaisesRegex(ValueError, 'dummy SELECT'):
                check_container.prepare_query_fixture(directory)
            self.assertEqual(secret.read_text(), 'SYNTHETIC_ONLY=do-not-touch\n')
            self.assertEqual((directory.stat().st_mode, secret.stat().st_mode), modes)

    def test_unreadable_fixture_is_diagnosed_before_connection_probe(self):
        missing = subprocess.CompletedProcess([], 1, '', 'Falta MYSQL_DATABASE')
        unreadable = subprocess.CompletedProcess([], 1, '', 'fixture permission denied')
        with patch.object(check_container, 'run', side_effect=[missing, unreadable]) as run:
            with self.assertRaisesRegex(AssertionError, 'Fixture SQL is unreadable before MySQL'):
                check_container.main()
        self.assertEqual(run.call_count, 2)


if __name__ == '__main__':
    unittest.main()
