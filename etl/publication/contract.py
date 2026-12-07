"""Read T01's schema tables rather than maintain another set of column definitions.

David Lafuente (@davidlafuentem), assisted by OpenCode. Supports the reviewed T01 v1 grammar.
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / 'openspec/changes/define-initial-data-contract/specs/olist-data/spec.md'


class ContractError(ValueError):
    pass


@dataclass(frozen=True)
class Field:
    name: str
    kind: str
    nullable: bool
    rule: str


@dataclass(frozen=True)
class Schema:
    filename: str
    fields: tuple[Field, ...]
    keys: tuple[str, ...]

    @property
    def columns(self):
        return tuple(field.name for field in self.fields)


@dataclass(frozen=True)
class Contract:
    schemas: dict[str, Schema]
    states: frozenset[str]
    payment_codes: frozenset[str]
    undefined_payment_code: str
    population: str
    sha256: str
    version: str


def load_contract(path=SPEC):
    source = Path(path).read_bytes()
    text = source.decode('utf-8')
    version = re.search(r'versión \*\*(\d+)\*\*', text)
    if not version or version.group(1) != '1':
        raise ContractError('Review the parser before consuming another T01 version.')
    schemas = {}
    for section in text.split('### Requirement: '):
        name = re.search(r'`([a-z]+\.csv)` SHALL tener una fila por `([^`]+)`', section)
        if not name:
            continue
        fields = []
        for line in section.splitlines():
            if not line.startswith('| ') or line.startswith('| Columna '):
                continue
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            if len(cells) != 4:
                raise ContractError('Unsupported schema table in T01.')
            column, kind, nullable, rule = cells
            if kind not in {'texto', 'fecha-hora', 'entero', 'decimal BRL'} or nullable not in {'Sí', 'No'}:
                raise ContractError('Unsupported field definition in T01.')
            if kind in {'entero', 'decimal BRL'} and not rule.startswith(('Mayor que cero', 'Mayor o igual que cero')):
                raise ContractError('Numeric constraint changed; review rather than omit validation.')
            fields.append(Field(column, kind, nullable == 'Sí', rule))
        keys = tuple(key.strip() for key in name.group(2).strip('()').split(','))
        schema = Schema(name.group(1), tuple(fields), keys)
        if not fields or not set(keys) <= set(schema.columns):
            raise ContractError('Invalid schema/key definition in T01.')
        schemas[Path(schema.filename).stem] = schema
    states = re.search(r'Las siglas UF admitidas son (.*?)\.', text, re.DOTALL)
    codes = re.search(r'Los cinco códigos observados de medio de\s+pago son (.*?)\.', text, re.DOTALL)
    undefined = re.search(r'sustitución; `([^`]+)` y cualquier código', text)
    if len(schemas) != 3 or not states or not codes or not undefined:
        raise ContractError('T01 schema grammar changed; review rather than guess.')
    status = next(field.rule for field in schemas['pedidos'].fields if field.name == 'order_status')
    population = re.fullmatch(r'Exactamente `([^`]+)`', status)
    if not population:
        raise ContractError('Population rule changed; review before publishing.')
    return Contract(schemas, frozenset(re.findall(r'\b[A-Z]{2}\b', states.group(1))),
                    frozenset(re.findall(r'`([^`]+)`', codes.group(1))), undefined.group(1),
                    population.group(1), hashlib.sha256(source).hexdigest(), version.group(1))
