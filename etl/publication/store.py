"""Local-filesystem generations. Not an entry point or a dashboard integration.

David Lafuente (@davidlafuentem), assisted by OpenCode. Storage must be trusted,
on one filesystem, writable only by the publisher; readers require read-only mounts.
"""

from contextlib import contextmanager
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import io
import json
import os
from pathlib import Path
import re
import uuid

from .contract import ROOT, SPEC, load_contract
from .quality import validate


class PublicationError(ValueError):
    pass


class PublisherBusy(PublicationError):
    pass


def _identifier(value):
    if not isinstance(value, str) or re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,127}', value) is None:
        raise PublicationError('Invalid generation identifier.')
    return value


def _plain(path, directory=False):
    if path.is_symlink() or not (path.is_dir() if directory else path.is_file()):
        raise PublicationError('Missing or unsafe publication path.')
    return path


def _write(path, content):
    # Exclusive creation; do not overwrite even abandoned per-run files.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())


def _json(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')


def _cell(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        return value.isoformat(sep=' ', timespec='seconds')
    if isinstance(value, Decimal):
        return format(value, '.2f')
    return str(value)


def _code_hashes():
    paths = sorted(Path(__file__).parent.glob('*.py'))
    paths += [ROOT / 'docs/verification/t01_values.py', SPEC]
    return {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


@contextmanager
def _exclusive(root):
    lock = root / '.publicacion.lock'
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise PublisherBusy('Publisher lock exists; no extraction or activation was started.') from None
    try:
        yield
    finally:
        # A terminated process deliberately leaves a fail-closed lock. No stale timeout.
        lock.rmdir()


def publish(root, producer, *, generation=None, revision=None, dirty=None):
    """producer() returns (native tables, independent SourceReference) under the lock.

    A normal exception before activation leaves the old selector unchanged. Interrupted
    preparations may remain for diagnosis. No generations are automatically deleted.
    Atomic replacement is not a guarantee of persistence through power loss.
    """
    root = _plain(Path(root), directory=True)
    generation = _identifier(generation if generation is not None else uuid.uuid4().hex)
    if revision is not None and (not isinstance(revision, str) or re.fullmatch(r'[a-f0-9]{40,64}', revision) is None):
        raise PublicationError('Revision must be a full Git object identifier or None.')
    if dirty is not None and type(dirty) is not bool:
        raise PublicationError('Dirty state must be boolean or explicitly unknown (None).')
    with _exclusive(root):
        code_hashes = _code_hashes()
        generations = root / 'generaciones'
        generations.mkdir(mode=0o700, exist_ok=True)
        _plain(generations, directory=True)
        destination = generations / generation
        if destination.exists() or destination.is_symlink():
            raise PublicationError('Generation already exists; immutable output was not changed.')
        tables, reference = producer()
        result = validate(tables, reference)
        stage = root / f'.preparacion-{generation}-{uuid.uuid4().hex}'
        stage.mkdir(mode=0o700)
        files = {}
        for dataset, schema in result.contract.schemas.items():
            buffer = io.StringIO(newline='')
            writer = csv.writer(buffer, lineterminator='\n')
            expected = [list(schema.columns), *[[_cell(value) for value in row] for row in result.rows[dataset]]]
            writer.writerows(expected)
            path = stage / schema.filename
            _write(path, buffer.getvalue().encode('utf-8'))
            content = path.read_bytes()
            if list(csv.reader(io.StringIO(content.decode('utf-8'), newline=''), strict=True)) != expected:
                raise PublicationError('Written CSV differs from validated records.')
            files[schema.filename] = {'sha256': hashlib.sha256(content).hexdigest(),
                                     'filas': result.counts[dataset], 'bytes': len(content)}
        manifest = {
            'version': 1, 'id_ejecucion': generation,
            'fecha': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'advertencias': result.warnings, 'archivos': files,
            'totales_brl': {key: None if value is None else format(value, '.2f')
                            for key, value in result.totals.items()},
            'contrato': {'version': result.contract.version, 'sha256': result.contract.sha256},
            'codigo': {'revision': revision, 'cambios_locales': dirty, 'archivos_sha256': code_hashes},
            'origen': {'tipo': reference.kind, 'hashes': reference.hashes,
                       'snapshot': reference.snapshot,
                       'recuentos': reference.counts,
                       'totales_brl': {key: None if value is None else format(value, '.2f')
                                       for key, value in reference.totals.items()},
                       'referencias_rotas': reference.foreign_key_errors},
        }
        _write(stage / '_manifiesto.json', _json(manifest))
        # Verify the finished bundle before making even its directory public.
        _bundle(stage, generation, result.contract)
        if _code_hashes() != code_hashes:
            raise PublicationError('Publication code or contract changed during this run.')
        stage.rename(destination)
        selector = root / f'.selector-{uuid.uuid4().hex}.json'
        _write(selector, _json({'generacion': generation}))
        os.replace(selector, root / 'actual.json')  # Sole activation point, same filesystem.
        return manifest


@dataclass(frozen=True)
class PinnedGeneration:
    generation: str
    manifest: dict
    files: dict[str, bytes]


def _bundle(directory, generation, contract):
    _plain(directory, directory=True)
    manifest = json.loads(_plain(directory / '_manifiesto.json').read_bytes())
    names = {schema.filename for schema in contract.schemas.values()}
    if (manifest['version'] != 1 or manifest['id_ejecucion'] != generation
            or manifest['contrato'] != {'version': contract.version, 'sha256': contract.sha256}
            or set(manifest['archivos']) != names):
        raise PublicationError('Manifest identity, contract or files do not match.')
    files = {}
    for dataset, schema in contract.schemas.items():
        content = _plain(directory / schema.filename).read_bytes()
        evidence = manifest['archivos'][schema.filename]
        rows = list(csv.reader(io.StringIO(content.decode('utf-8'), newline=''), strict=True))
        if (hashlib.sha256(content).hexdigest() != evidence['sha256'] or len(content) != evidence['bytes']
                or not rows or rows[0] != list(schema.columns) or len(rows) - 1 != evidence['filas']
                or any(len(row) != len(schema.columns) for row in rows[1:])):
            raise PublicationError(f'{dataset}: CSV integrity check failed.')
        files[schema.filename] = content
    return PinnedGeneration(generation, manifest, files)


def resolve(root):
    """Read selector once and return a verified pinned bundle, never flat-file fallback.

    Integrity checks detect accidental corruption, not malicious publishers. This helper
    does not replace T07/T08's semantic reader or cache implementation.
    """
    try:
        root = _plain(Path(root), directory=True)
        selector = json.loads(_plain(root / 'actual.json').read_bytes())
        if not isinstance(selector, dict) or set(selector) != {'generacion'}:
            raise PublicationError('Selector must contain only the generation identifier.')
        generation = _identifier(selector['generacion'])
        generations = _plain(root / 'generaciones', directory=True)
        return _bundle(generations / generation, generation, load_contract())
    except (OSError, ValueError, KeyError, TypeError, csv.Error):
        raise PublicationError('No valid generation available; no loose CSV fallback was used.') from None
