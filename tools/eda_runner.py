"""Run a trusted notebook from a fresh local kernel; no download or database operations.

David Lafuente (@davidlafuentem), assisted by OpenCode. This is not a security sandbox.
"""

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import nbformat
from jupyter_client import AsyncKernelManager
from jupyter_client.kernelspec import KernelSpecManager
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = Path('openspec/changes/define-initial-data-contract/specs/olist-data/spec.md')


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL)


def code_identity(root):
    """Hash the actual non-ignored working tree without recording file contents or absolute paths."""
    digest = hashlib.sha256()
    names = git(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard').split(b'\0')
    for raw in sorted(set(names) - {b''}):
        path = root / os.fsdecode(raw)
        digest.update(raw + b'\0')
        if path.is_file() and not path.is_symlink():
            digest.update(bytes.fromhex(sha256(path)))
        elif path.is_symlink():
            digest.update(os.readlink(path).encode())
        else:
            digest.update(b'<missing>')
    return {
        'revision': git(root, 'rev-parse', 'HEAD').decode().strip(),
        'dirty': bool(git(root, 'status', '--porcelain').strip()),
        'working_tree_sha256': digest.hexdigest(),
    }


def verify_inputs(root, data_dir):
    manifest = root / 'data/SHA256SUMS'
    expected = {}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        digest, name = line.split(maxsplit=1)
        name = name.strip()
        if not name.endswith('.csv'):
            continue
        if Path(name).name != name or not re.fullmatch(r'[0-9a-f]{64}', digest) or name in expected:
            raise ValueError('Invalid or duplicate entry in data/SHA256SUMS')
        expected[name] = digest
    if not expected:
        raise ValueError('No CSV entries in data/SHA256SUMS')
    for name, digest in expected.items():
        path = data_dir / name
        if not path.is_file():
            raise ValueError(f'Missing input {name}; prepare verified originals explicitly, then retry.')
        if sha256(path) != digest:
            raise ValueError(f'Input hash mismatch: {name}; originals were not changed by the runner.')
    return {'manifest_sha256': sha256(manifest), 'csv_sha256': expected}


def contract_identity(root):
    path = root / CONTRACT
    version = re.search(r'versi[oó]n\s+\*\*(\d+)\*\*', path.read_text(encoding='utf-8'))
    if not version:
        raise ValueError('The authoritative contract has no identifiable version.')
    return {'version': version.group(1), 'sha256': sha256(path), 'path': CONTRACT.as_posix()}


def kernel_environment(data_dir, run_dir):
    # Do not load .env or forward API tokens / MySQL passwords to the notebook kernel.
    allowed = ('PATH', 'HOME', 'USERPROFILE', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'TMPDIR',
               'APPDATA', 'LOCALAPPDATA', 'LANG', 'LC_ALL')
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    env.update(OLIST_DATA_DIR=str(data_dir), PYTHONDONTWRITEBYTECODE='1',
               PYTHONUNBUFFERED='1',
               VIRTUAL_ENV=sys.prefix, MPLBACKEND='module://matplotlib_inline.backend_inline',
               MPLCONFIGDIR=str(run_dir / 'matplotlib'), IPYTHONDIR=str(run_dir / 'ipython'),
               JUPYTER_CONFIG_DIR=str(run_dir / 'jupyter_config'), XDG_CACHE_HOME=str(run_dir / 'cache'))
    return env


def run_notebook(root, notebook, data_dir, output_dir, timeout=120):
    root, notebook, data_dir, output_dir = [Path(p).resolve() for p in (root, notebook, data_dir, output_dir)]
    if sys.version_info[:2] != (3, 12):
        raise ValueError('Python 3.12 is required; run with this worktree\'s .venv interpreter.')
    if not notebook.is_file() or not notebook.is_relative_to(root):
        raise ValueError('Notebook source must exist inside this worktree (T11 owns its content).')
    if not output_dir.is_relative_to(root) or notebook.is_relative_to(output_dir):
        raise ValueError('Output must be an ignored directory inside this worktree, separate from source.')
    ignored_probe = output_dir / 'run.json'
    if subprocess.run(['git', '-C', str(root), 'check-ignore', '-q', '--no-index', str(ignored_probe)],
                      capture_output=True).returncode != 0:
        raise ValueError('Output directory is not ignored by Git; refusing to write generated results.')
    if timeout <= 0:
        raise ValueError('Timeout must be positive; unlimited execution is not enabled.')

    inputs = verify_inputs(root, data_dir)
    contract = contract_identity(root)
    source_hash = sha256(notebook)
    document = nbformat.read(notebook, as_version=4)
    # Old saved outputs must not masquerade as results of this execution.
    for cell in document.cells:
        if cell.cell_type == 'code':
            if {'skip-execution', 'raises-exception'} & set(cell.metadata.get('tags', [])):
                raise ValueError('Execution-skipping or error-suppression tags are not accepted.')
            cell.outputs = []
            cell.execution_count = None
    document.metadata.pop('widgets', None)
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    run_dir = output_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    record = {
        'run_id': run_id, 'started_utc': datetime.now(timezone.utc).isoformat(), 'status': 'running',
        'code': code_identity(root), 'contract': contract, 'inputs': inputs,
        'notebook': {'path': notebook.relative_to(root).as_posix(), 'source_sha256': source_hash},
        'environment': {'python': sys.version.split()[0], 'platform': sys.platform,
                        'packages': dict(sorted((d.metadata['Name'], d.version)
                                               for d in importlib.metadata.distributions()))},
        'analytical_validation': 'not_assessed',
    }
    metadata_file = run_dir / 'run.json'
    metadata_file.write_text(json.dumps(record, indent=2), encoding='utf-8')
    try:
        with tempfile.TemporaryDirectory(prefix='olist-eda-kernel-') as temporary:
            kernels = Path(temporary)
            spec = kernels / 't02-eda'
            spec.mkdir()
            (spec / 'kernel.json').write_text(json.dumps({
                'argv': [sys.executable, '-u', '-m', 'ipykernel_launcher', '-f', '{connection_file}'],
                'display_name': 'Worktree-local EDA', 'language': 'python',
            }), encoding='utf-8')
            manager = AsyncKernelManager(kernel_name='t02-eda', connection_file=str(run_dir / 'connection.json'),
                                         kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(kernels)]))
            # Cell completion alone is insufficient: never silently accept an output-channel timeout.
            client = NotebookClient(document, km=manager, timeout=timeout, allow_errors=False,
                                    force_raise_errors=True, raise_on_iopub_timeout=True, iopub_timeout=30,
                                    resources={'metadata': {'path': str(root)}})
            # Async channels keep per-cell timeouts effective; explicitly clean an externally supplied KM.
            client.execute(cleanup_kc=True, env=kernel_environment(data_dir, run_dir), cwd=str(root))
        if sha256(notebook) != source_hash:
            raise ValueError('Notebook source changed during execution; do not overwrite unsaved work.')
        if verify_inputs(root, data_dir) != inputs:
            raise ValueError('Input identity changed during execution.')
        if code_identity(root) != record['code']:
            raise ValueError('Code changed during execution; retry on a stable worktree.')
        nbformat.write(document, run_dir / 'olist_eda.executed.ipynb')
        record['status'] = 'succeeded'
    except (Exception, KeyboardInterrupt) as error:
        record['status'] = 'failed'
        # Do not persist arbitrary exception text/cell outputs which could contain private data.
        record['error_type'] = type(error).__name__
        raise RuntimeError(f'Notebook execution failed ({type(error).__name__}); see ignored run metadata.') from None
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        metadata_file.write_text(json.dumps(record, indent=2), encoding='utf-8')
    return run_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--notebook', type=Path, default=ROOT / 'analysis/olist_eda.ipynb')
    parser.add_argument('--data-dir', type=Path,
                        default=Path(os.environ.get('OLIST_DATA_DIR', ROOT / 'data/raw')))
    parser.add_argument('--output-dir', type=Path, default=ROOT / '.artifacts/eda')
    parser.add_argument('--timeout', type=int, default=120, help='Maximum seconds per cell')
    args = parser.parse_args()
    try:
        directory = run_notebook(ROOT, args.notebook, args.data_dir, args.output_dir, args.timeout)
    except (ValueError, RuntimeError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from None
    print(f'Execution succeeded: {directory.relative_to(ROOT).as_posix()}')
    print('Technical success only; reconcile results and review outputs before promoting to source.')


if __name__ == '__main__':
    main()
