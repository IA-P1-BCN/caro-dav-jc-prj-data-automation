"""T10 empty-mount bootstrap refusals; no real ownership or database changes.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from etl.publication.prepare_output import prepare, probe_access


class OutputTests(unittest.TestCase):
    def test_nonempty_wrong_owner_is_not_changed(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True) as chown, \
             patch('etl.publication.prepare_output.probe_access', return_value=False):
            root = Path(temporary)
            (root / 'keep').write_bytes(b'previous-generation')
            with self.assertRaisesRegex(ValueError, 'not empty'):
                prepare(root)
            chown.assert_not_called()
            self.assertEqual((root / 'keep').read_bytes(), b'previous-generation')

    def test_only_empty_root_is_initialized_without_recursive_operations(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True) as chown, \
             patch.object(Path, 'chmod') as chmod, \
             patch('etl.publication.prepare_output.probe_access', side_effect=[False, True]):
            root = Path(temporary)
            prepare(root)
            chown.assert_called_once_with(root, 10001, 10001)
            chmod.assert_called_once_with(0o700)

    def test_prepared_directory_is_unchanged(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True) as chown, \
             patch.object(Path, 'chmod') as chmod, \
             patch('etl.publication.prepare_output.probe_access', return_value=True):
            root = Path(temporary)
            (root / 'keep').write_bytes(b'previous-generation')
            self.assertIn('no permissions changed', prepare(root))
            chown.assert_not_called()
            chmod.assert_not_called()
            self.assertEqual((root / 'keep').read_bytes(), b'previous-generation')

    def test_setup_failure_is_not_treated_as_denied_access(self):
        with patch('subprocess.run') as run:
            run.return_value.returncode = 3
            with self.assertRaisesRegex(RuntimeError, 'setup failed'):
                probe_access('/synthetic-only')

    def test_failed_post_bootstrap_probe_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True), \
             patch.object(Path, 'chmod'), \
             patch('etl.publication.prepare_output.probe_access', return_value=False):
            with self.assertRaisesRegex(ValueError, 'still inaccessible'):
                prepare(temporary)

    def test_file_cannot_be_initialized_as_output(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True) as chown:
            path = Path(temporary) / 'not-a-directory'
            path.write_bytes(b'preserve')
            with self.assertRaisesRegex(ValueError, 'plain directory'):
                prepare(path)
            chown.assert_not_called()
