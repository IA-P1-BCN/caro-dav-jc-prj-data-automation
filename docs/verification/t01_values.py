"""Shared value checks for T01 diagnostics, not production ETL validation.

David Lafuente (@davidlafuentem), assisted by OpenCode. No I/O or rounding repairs.
"""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def read_money(raw, location):
    if not isinstance(raw, str) or not raw:
        raise ValueError(f'{location}: missing monetary value')
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValueError(f'{location}: invalid monetary value') from None
    if not value.is_finite():
        raise ValueError(f'{location}: monetary value must be finite')
    if value.as_tuple().exponent < -2:
        raise ValueError(f'{location}: more than two decimal places; rounding is not a repair')
    if re.fullmatch(r'-?[0-9]+(?:\.[0-9]{1,2})?', raw) is None:
        raise ValueError(f'{location}: expected decimal notation without separators or exponent')
    return value


def format_money(value):
    return format(value.quantize(Decimal('.01'), rounding=ROUND_HALF_UP), '.2f')


def read_installments(raw, location):
    if not isinstance(raw, str) or re.fullmatch(r'[0-9]+', raw) is None:
        raise ValueError(f'{location}: expected a nonnegative integer for installments')
    return int(raw)
