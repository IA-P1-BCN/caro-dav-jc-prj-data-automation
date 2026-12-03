"""T02 isolated notebook execution tests. No Olist, MySQL, Docker or downloads.

David Lafuente (@davidlafuentem), assisted by OpenCode. Only temporary synthetic repositories.
"""

import asyncio
import json
import subprocess

import nbformat
import pytest

from tools.eda_runner import CONTRACT, code_identity, run_notebook, sha256, verify_inputs


@pytest.fixture
def project(tmp_path):
    root = tmp_path / 'project with spaces'
    root.mkdir()
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    # A synthetic local baseline only; never commits to the user's project or any remote.
    subprocess.run(['git', '-C', str(root), '-c', 'user.name=Synthetic fixture',
                    '-c', 'user.email=fixture@example.invalid', '-c', 'commit.gpgsign=false',
                    '-c', f'core.hooksPath={root / ".git/no-hooks"}',
                    'commit', '-q', '--allow-empty', '-m', 'Synthetic baseline'], check=True)
    (root / '.gitignore').write_text('.artifacts/\ndata/raw/\n', encoding='utf-8')
    data = root / 'data/raw'
    data.mkdir(parents=True)
    (data / 'sample.csv').write_text('value\n3\n', encoding='utf-8')
    (root / 'data/SHA256SUMS').write_text(f'{sha256(data / "sample.csv")}  sample.csv\n', encoding='utf-8')
    contract = root / CONTRACT
    contract.parent.mkdir(parents=True)
    contract.write_text('Contrato: versión **1**. Synthetic fixture, not Olist.', encoding='utf-8')
    source = root / 'analysis/olist_eda.ipynb'
    source.parent.mkdir()
    nbformat.write(nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("print(3 + 4)")]), source)
    return root, source, data, root / '.artifacts/eda'


def set_cells(source, *codes):
    document = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(code) for code in codes])
    nbformat.write(document, source)


def record(directory):
    return json.loads((directory / 'run.json').read_text(encoding='utf-8'))


def test_success_preserves_source_inputs_and_embeds_png(project, monkeypatch):
    root, source, data, output = project
    monkeypatch.setenv('MYSQL_PASSWORD', 'synthetic-not-forwarded')
    set_cells(source,
              "import os, sys\nassert 'MYSQL_PASSWORD' not in os.environ\nassert sys.version_info[:2] == (3, 12)",
              "import pandas as pd\nfrom pathlib import Path\nprint(pd.read_csv(Path(os.environ['OLIST_DATA_DIR']) / 'sample.csv')['value'].sum())",
              "import matplotlib.pyplot as plt\nplt.plot([1, 2], [3, 4], marker='o')\nplt.title('Prueba técnica con datos ficticios: no es Olist')\nplt.xlabel('X ficticia')\nplt.ylabel('Y ficticia')\nplt.show()")
    document = nbformat.read(source, as_version=4)
    document.cells.insert(0, nbformat.v4.new_markdown_cell(
        '# Prueba técnica de ejecución, no análisis de Olist\n\n'
        'El CSV ficticio contiene un único valor, **3**. Su suma debe aparecer bajo la segunda '
        'celda de código. La imagen une los puntos inventados **(1, 3)** y **(2, 4)**: '
        'solo comprueba que el PNG queda incrustado, no representa ventas ni un patrón.'))
    nbformat.write(document, source)
    source_before, data_before = sha256(source), sha256(data / 'sample.csv')
    result = run_notebook(*project)
    executed = nbformat.read(result / 'olist_eda.executed.ipynb', as_version=4)
    code_cells = [cell for cell in executed.cells if cell.cell_type == 'code']
    text = ''.join(item.get('text', '') for item in code_cells[1].outputs
                   if item.output_type == 'stream' and item.name == 'stdout')
    assert text.strip() == '3', 'The computed value must be captured in its own cell, not just executed.'
    assert any('image/png' in item.get('data', {}) for cell in executed.cells for item in cell.get('outputs', []))
    assert sha256(source) == source_before and sha256(data / 'sample.csv') == data_before
    metadata = record(result)
    assert metadata['status'] == 'succeeded'
    assert metadata['analytical_validation'] == 'not_assessed'
    assert metadata['contract']['version'] == '1'
    assert metadata['code']['dirty'] is True
    assert metadata['inputs'] == verify_inputs(root, data)
    assert metadata['environment']['python'].startswith('3.12.')
    assert 'synthetic-not-forwarded' not in (result / 'run.json').read_text()


def test_error_stops_later_cells_and_preserves_source(project):
    root, source, data, output = project
    set_cells(source, "raise ValueError('synthetic failure')", "open('should-not-exist', 'w').write('bad')")
    before = sha256(source)
    with pytest.raises(RuntimeError, match='CellExecutionError'):
        run_notebook(*project)
    assert not (root / 'should-not-exist').exists()
    assert sha256(source) == before
    runs = list(output.iterdir())
    assert len(runs) == 1 and record(runs[0])['status'] == 'failed'
    assert not (runs[0] / 'olist_eda.executed.ipynb').exists()


def test_each_run_has_fresh_kernel_and_new_output(project):
    root, source, data, output = project
    set_cells(source, "assert 'left_over' not in globals()\nleft_over = 1\nprint(left_over)")
    first = run_notebook(*project)
    first_bytes = (first / 'olist_eda.executed.ipynb').read_bytes()
    second = run_notebook(*project)
    assert first != second
    assert first_bytes == (first / 'olist_eda.executed.ipynb').read_bytes()
    assert record(first)['code'] == record(second)['code']


def test_stdout_stderr_and_final_cell_are_preserved(project):
    root, source, data, output = project
    set_cells(source, "print('first-cell')", "import sys\nprint('stderr-cell', file=sys.stderr)",
              "print('last-cell')")
    for _ in range(3):
        result = run_notebook(*project)
        executed = nbformat.read(result / 'olist_eda.executed.ipynb', as_version=4)
        for cell, name, expected in zip(executed.cells, ('stdout', 'stderr', 'stdout'),
                                        ('first-cell', 'stderr-cell', 'last-cell')):
            text = ''.join(item.get('text', '') for item in cell.outputs
                           if item.output_type == 'stream' and item.name == name)
            assert text.strip() == expected


def test_output_channel_timeout_cannot_publish_partial_success(project, monkeypatch):
    import tools.eda_runner as runner

    root, source, data, output = project
    set_cells(source, "print('must-not-be-silently-lost')")
    real_client = runner.NotebookClient
    original_poll = real_client._async_poll_output_msg

    async def delayed_output(self, *args, **kwargs):
        # Simulate a delayed output channel, not a slow cell or missing print in user code.
        await asyncio.sleep(2)
        return await original_poll(self, *args, **kwargs)

    def short_output_deadline(*args, **kwargs):
        kwargs['iopub_timeout'] = 1
        return real_client(*args, **kwargs)

    monkeypatch.setattr(real_client, '_async_poll_output_msg', delayed_output)
    monkeypatch.setattr(runner, 'NotebookClient', short_output_deadline)
    before = sha256(source)
    with pytest.raises(RuntimeError, match='CellTimeoutError'):
        run_notebook(*project)
    directory = next(output.iterdir())
    assert record(directory)['status'] == 'failed'
    assert not (directory / 'olist_eda.executed.ipynb').exists()
    assert sha256(source) == before


@pytest.mark.parametrize('operation', ['missing', 'changed'])
def test_bad_input_prevents_kernel_start(project, operation, monkeypatch):
    root, source, data, output = project
    if operation == 'missing':
        (data / 'sample.csv').unlink()
    else:
        (data / 'sample.csv').write_text('changed\n', encoding='utf-8')
    monkeypatch.setattr('tools.eda_runner.AsyncKernelManager', lambda **kwargs: pytest.fail('Kernel must not start'))
    with pytest.raises(ValueError, match='Missing input|hash mismatch'):
        run_notebook(*project)
    assert not output.exists()


def test_nonignored_output_is_rejected(project):
    root, source, data, output = project
    with pytest.raises(ValueError, match='not ignored'):
        run_notebook(root, source, data, root / 'tracked-results')


def test_output_cannot_contain_source(project):
    root, source, data, output = project
    with pytest.raises(ValueError, match='separate from source'):
        run_notebook(root, source, data, source.parent)


def test_snapshot_identity_detects_uncommitted_edits(project):
    root, source, data, output = project
    before = code_identity(root)
    (root / 'uncommitted.py').write_text('changed = True\n', encoding='utf-8')
    after = code_identity(root)
    assert before['revision'] == after['revision']
    assert before['working_tree_sha256'] != after['working_tree_sha256']


def test_empty_manifest_is_rejected(project):
    root, source, data, output = project
    (root / 'data/SHA256SUMS').write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match='No CSV entries'):
        run_notebook(*project)


@pytest.mark.parametrize('tag', ['skip-execution', 'raises-exception'])
def test_tags_cannot_hide_unexecuted_or_failing_cells(project, tag):
    root, source, data, output = project
    document = nbformat.read(source, as_version=4)
    document.cells[0].metadata['tags'] = [tag]
    nbformat.write(document, source)
    with pytest.raises(ValueError, match='tags'):
        run_notebook(*project)
    assert not output.exists()


def test_timeout_is_failure_not_success(project):
    root, source, data, output = project
    set_cells(source, 'import time\ntime.sleep(10)')
    before = sha256(source)
    with pytest.raises(RuntimeError, match='CellTimeoutError'):
        run_notebook(*project, timeout=1)
    assert sha256(source) == before
    assert record(next(output.iterdir()))['status'] == 'failed'


def test_changed_code_is_not_reported_as_reproducible_success(project):
    root, source, data, output = project
    set_cells(source, "from pathlib import Path\nPath('new_code.py').write_text('changed = True')")
    with pytest.raises(RuntimeError, match='ValueError'):
        run_notebook(*project)
    directory = next(output.iterdir())
    assert record(directory)['status'] == 'failed'
    assert not (directory / 'olist_eda.executed.ipynb').exists()


def test_interrupted_execution_is_recorded_as_failed(project, monkeypatch):
    root, source, data, output = project
    before = sha256(source)

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt()

    monkeypatch.setattr('tools.eda_runner.NotebookClient.execute', interrupt)
    with pytest.raises(RuntimeError, match='KeyboardInterrupt'):
        run_notebook(*project)
    assert sha256(source) == before
    assert record(next(output.iterdir()))['status'] == 'failed'
