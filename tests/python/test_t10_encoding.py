"""T10 harness encoding regressions; no Docker, no services, no real data.

Carolay Vásquez (@carovasq), assisted by Claude Code. The harnesses pipe accented Python source
and SQL into containers that read UTF-8, so the host locale must never decide the pipe encoding.
The AST checks bind these regressions to the real helpers: they fail if the explicit encoding is
removed. The behaviour check shows why it is required, under a simulated cp1252 locale.
"""

import ast
import locale
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
HARNESSES = ('tests/python/check_t10_compose.py', 'tests/python/check_t10_migration.py')
ACCENTED = 'Entregas tardías'
READ_STDIN_AS_BYTES = 'import sys; sys.stdout.write(sys.stdin.buffer.read().hex())'


def _dotted(node):
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return f'{node.value.id}.{node.attr}'
    return getattr(node, 'id', '')


def _keyword(call, name):
    return next((word.value for word in call.keywords if word.arg == name), None)


def _calls(node, dotted):
    return [call for call in ast.walk(node)
            if isinstance(call, ast.Call) and _dotted(call.func) == dotted]


def _run_helper(harness):
    tree = ast.parse((ROOT / harness).read_text(encoding='utf-8'))
    helpers = [node for node in ast.walk(tree)
               if isinstance(node, ast.FunctionDef) and node.name == 'run']
    return tree, helpers


def _pipe(encoding):
    """Pipe accented text through the two call shapes and report the bytes the child received."""
    extra = {'encoding': encoding} if encoding else {}
    return subprocess.run([sys.executable, '-I', '-c', READ_STDIN_AS_BYTES], input=ACCENTED,
                          capture_output=True, text=True, timeout=60, **extra).stdout


class HarnessSourceTests(unittest.TestCase):
    def test_run_helper_pipes_and_reads_utf8_explicitly(self):
        for harness in HARNESSES:
            with self.subTest(harness=harness):
                _, helpers = _run_helper(harness)
                self.assertEqual(len(helpers), 1, 'Expected exactly one run() helper')
                calls = _calls(helpers[0], 'subprocess.run')
                self.assertEqual(len(calls), 1, 'Expected exactly one piped subprocess call')
                encoding = _keyword(calls[0], 'encoding')
                self.assertIsInstance(encoding, ast.Constant,
                                      'run() must state its encoding instead of inheriting the host locale')
                self.assertEqual(encoding.value, 'utf-8')

    def test_evidence_and_sources_state_their_encoding(self):
        for harness in HARNESSES:
            tree, _ = _run_helper(harness)
            for dotted in ('write_text', 'read_text'):
                for call in [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                             and isinstance(node.func, ast.Attribute) and node.func.attr == dotted]:
                    with self.subTest(harness=harness, call=dotted, line=call.lineno):
                        encoding = _keyword(call, 'encoding')
                        self.assertIsInstance(encoding, ast.Constant, f'{dotted} must state its encoding')
                        self.assertEqual(encoding.value, 'utf-8')


class LocaleIndependenceTests(unittest.TestCase):
    """Simulates a non-UTF-8 host locale; never depends on the machine actually having one."""

    def setUp(self):
        self.patches = [patch.object(locale, 'getencoding', lambda: 'cp1252'),
                        patch.object(locale, 'getpreferredencoding', lambda do_setlocale=True: 'cp1252')]
        for simulated in self.patches:
            simulated.start()
            self.addCleanup(simulated.stop)
        if _pipe(None) != ACCENTED.encode('cp1252').hex():
            self.skipTest('This interpreter does not resolve pipe encoding through locale')

    def test_explicit_encoding_delivers_utf8_under_a_cp1252_locale(self):
        self.assertEqual(_pipe('utf-8'), ACCENTED.encode('utf-8').hex())

    def test_inherited_locale_makes_a_utf8_reader_reject_accented_source(self):
        # -X utf8=1 stands in for the container runtime, which reads and writes UTF-8.
        reader = [sys.executable, '-I', '-X', 'utf8=1', '-B', '-']
        source = f'label = {ACCENTED!r}\nprint(label)\n'
        inherited = subprocess.run(reader, input=source, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(inherited.returncode, 0, 'cp1252 source must not reach a UTF-8 reader')
        self.assertIn('Non-UTF-8 code', inherited.stdout + inherited.stderr)

        explicit = subprocess.run(reader, input=source, encoding='utf-8',
                                  capture_output=True, text=True, timeout=60)
        self.assertEqual(explicit.returncode, 0, explicit.stderr)
        self.assertEqual(explicit.stdout.strip(), ACCENTED)
