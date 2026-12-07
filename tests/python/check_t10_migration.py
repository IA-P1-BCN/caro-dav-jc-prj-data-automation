"""Isolated real Docker mount regressions for T10 migration; no shared services/data.

David Lafuente (@davidlafuentem), assisted by OpenCode. Builds local images, creates one UUID
volume and a private bind fixture; removes only that volume. Evidence stays ignored locally.
"""

import hashlib
import json
from pathlib import Path
import subprocess
import uuid


ROOT = Path(__file__).resolve().parents[2]
PROBE = '''
import json,os,stat,subprocess,sys
from pathlib import Path
from etl.publication.prepare_output import prepare,probe_access
root=Path('/cases')
def snapshot(path):
    info=path.stat()
    return [info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)]
if sys.argv[1]=='native':
    root.chmod(0o755)
    empty=root/'empty'; empty.mkdir()
    assert 'initialized' in prepare(empty)
    assert snapshot(empty)==[10001,10001,0o700]
    assert probe_access(empty)
    assert 'no permissions changed' in prepare(empty)
    writable=root/'writable'; writable.mkdir()
    generations=writable/'generaciones'; generations.mkdir()
    for path in (writable,generations):
        os.chown(path,20002,10001); path.chmod(0o770)
    marker=generations/'keep'; marker.write_bytes(b'previous-generation')
    os.chown(marker,20002,10001); marker.chmod(0o640)
    before=[snapshot(path) for path in (writable,generations,marker)]
    assert probe_access(writable)
    assert 'no permissions changed' in prepare(writable)
    assert before==[snapshot(path) for path in (writable,generations,marker)]
    assert marker.read_bytes()==b'previous-generation'
    denied=root/'denied'; denied.mkdir(); (denied/'keep').write_bytes(b'preserve')
    os.chown(denied,20002,20002); denied.chmod(0o700)
    before=snapshot(denied)
    assert not probe_access(denied)
    try: prepare(denied)
    except ValueError as error: assert 'not empty' in str(error)
    else: raise AssertionError('Denied nonempty output was accepted')
    assert snapshot(denied)==before and (denied/'keep').read_bytes()==b'preserve'
    assert not list(root.rglob('.t10-access-*'))
    print(json.dumps({'native_empty_bootstrap':True,'native_second_run':True,
      'native_writable_nonmatching_owner_reused':True,'native_denied_nonempty_preserved':True}))
else:
    marker=root/'keep'
    before=snapshot(root)
    accessible=probe_access(root)
    try:
        result=prepare(root)
        assert accessible and 'no permissions changed' in result
    except ValueError as error:
        assert not accessible and 'not empty' in str(error)
    assert snapshot(root)==before and marker.read_bytes()==b'host-created-previous-output'
    assert sorted(p.name for p in root.iterdir())==['keep']
    print(json.dumps({'bind_existing_accessible_to_uid10001':accessible,
                      'bind_existing_content_and_permissions_preserved':True}))
'''


def main():
    identity = uuid.uuid4().hex
    artifacts = ROOT / '.artifacts/t10-migration' / identity
    artifacts.mkdir(parents=True, mode=0o700)
    bind = artifacts / 'host output'
    bind.mkdir()
    (bind / 'keep').write_bytes(b'host-created-previous-output')
    volume = f'olist-t10-migration-{identity}'
    report = {'status': 'failed', 'revision': subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'prepare_output_sha256': hashlib.sha256((ROOT / 'etl/publication/prepare_output.py').read_bytes()).hexdigest()}
    def run(command, label, *, stdin=None, check=True):
        # Reads container output and writes evidence as UTF-8 regardless of the host locale.
        result = subprocess.run(command, cwd=ROOT, input=stdin, text=True, encoding='utf-8',
                                capture_output=True, timeout=600)
        (artifacts / f'{label}.log').write_text(result.stdout + result.stderr, encoding='utf-8')
        if check and result.returncode:
            raise RuntimeError(f'{label} failed; inspect isolated migration evidence')
        return result
    try:
        run(['task', 'etl:build'], 'build')
        run(['docker', 'volume', 'create', '--label', f'olist.t10.migration={identity}', volume], 'create-volume')
        for label, mount in (('native', f'{volume}:/cases'), ('bind', f'{bind}:/cases')):
            result = run(['docker', 'run', '--rm', '-i', '--user', '0:0', '--volume', mount,
                          '--entrypoint', 'python', 'olist-etl:publish', '-B', '-', label], label, stdin=PROBE)
            report[label] = json.loads(result.stdout)
        report['status'] = 'passed'
    finally:
        removed = run(['docker', 'volume', 'rm', volume], 'cleanup', check=False)
        report['volume_removed'] = removed.returncode == 0
        if not report['volume_removed']:
            report['status'] = 'cleanup_failed'
        (artifacts / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(f'T10 migration {report["status"]}; evidence: {artifacts.relative_to(ROOT) / "result.json"}')
        if report['status'] != 'passed':
            raise RuntimeError('Migration verification incomplete; inspect evidence')


if __name__ == '__main__':
    main()
