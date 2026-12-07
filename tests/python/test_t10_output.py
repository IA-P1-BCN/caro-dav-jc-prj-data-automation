"""T10 empty-mount bootstrap refusals; no real ownership or database changes.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from etl.publication.prepare_output import prepare


class OutputTests(unittest.TestCase):
    def test_nonempty_wrong_owner_is_not_changed(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True) as chown:
            root = Path(temporary)
            (root / 'keep').write_bytes(b'previous-generation')
            with self.assertRaisesRegex(ValueError, 'not empty'):
                prepare(root)
            chown.assert_not_called()
            self.assertEqual((root / 'keep').read_bytes(), b'previous-generation')

    def test_only_empty_root_is_initialized_without_recursive_operations(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True) as chown, \
             patch.object(Path, 'chmod') as chmod:
            root = Path(temporary)
            prepare(root)
            chown.assert_called_once_with(root, 10001, 10001)
            chmod.assert_called_once_with(0o700)

    def test_prepared_directory_is_unchanged(self):
        info = SimpleNamespace(st_uid=10001, st_gid=10001, st_mode=stat.S_IFDIR | 0o700)
        with patch.object(Path, 'stat', return_value=info), patch('os.chown', create=True) as chown, \
             patch.object(Path, 'chmod') as chmod:
            self.assertIn('no permissions changed', prepare('/synthetic-only'))
            chown.assert_not_called()
            chmod.assert_not_called()

    def test_file_cannot_be_initialized_as_output(self):
        with tempfile.TemporaryDirectory() as temporary, patch('os.chown', create=True) as chown:
            path = Path(temporary) / 'not-a-directory'
            path.write_bytes(b'preserve')
            with self.assertRaisesRegex(ValueError, 'plain directory'):
                prepare(path)
            chown.assert_not_called()
