"""Acceptance examples only; not an ETL or dashboard implementation.

David Lafuente (@davidlafuentem), assisted by OpenCode. Python standard library.
Run with python3 -B: no network, databases, Docker or bytecode-cache writes.
"""

import copy
import json
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from t01_values import format_money, read_money


def require(condition, message):
    if not condition:
        raise ValueError(message)


def percent(numerator, denominator):
    if denominator == 0:
        return None
    value = Decimal(numerator) * 100 / Decimal(denominator)
    return str(value.quantize(Decimal('.01'), rounding=ROUND_HALF_UP))


def check_keys(rows, fields):
    keys = [tuple(row[field] for field in fields) for row in rows]
    require(all(all(value is not None and value != '' for value in key) for key in keys),
            f'Missing key: {fields}')
    require(len(keys) == len(set(keys)), f'Duplicate key: {fields}')


def evaluate(data, case):
    start = datetime.fromisoformat(case['start'])
    end = datetime.fromisoformat(case['end']) + timedelta(days=1)
    require(start < end, 'Invalid date interval')
    selected = [r for r in data['orders'] if start <= datetime.fromisoformat(r['purchase']) < end
                and (case['states'] is None or r['state'] in case['states'])]
    ids = {r['id'] for r in selected}
    people = Counter(r['person'] for r in selected)
    payments = [r for r in data['payments'] if r['order'] in ids]
    items = [r for r in data['items'] if r['order'] in ids]
    paid_orders = {r['order'] for r in payments}
    valid, late = 0, 0
    for row in selected:
        if row['actual'] is None or row['estimated'] is None:
            continue
        actual = datetime.fromisoformat(row['actual'])
        estimated = datetime.fromisoformat(row['estimated'])
        purchase = datetime.fromisoformat(row['purchase'])
        if actual < purchase or estimated.date() < purchase.date():
            continue
        valid += 1
        late += actual.date() > estimated.date()
    def money(rows, field):
        values = []
        for index, row in enumerate(rows, start=1):
            value = read_money(row[field], f'example order={row["order"]}, record={index}, field={field}')
            require(value > 0 if field == 'price' else value >= 0, f'Invalid sign for {field}')
            values.append(value)
        return format_money(sum(values, Decimal('0.00')))

    return {
        'orders': len(ids), 'people': len(people),
        'repeat_percent': percent(sum(n >= 2 for n in people.values()), len(people)),
        # Missing payments are allowed with coverage; zero is meaningful only if records exist.
        'payments': money(payments, 'value') if payments else None,
        'missing_payment_orders': len(ids - paid_orders),
        'late_percent': percent(late, valid), 'excluded_dates': len(ids) - valid,
        # A selected order without items violates the contract (checked by ETL, not this oracle).
        'products': money(items, 'price') if selected else None,
        'freight': money(items, 'freight') if selected else None,
    }


def main():
    data = json.loads(Path(__file__).with_name('t01_examples.json').read_text(encoding='utf-8'))
    check_keys(data['orders'], ('id',))
    check_keys(data['items'], ('order', 'item'))
    check_keys(data['payments'], ('order', 'sequence'))
    ids = {r['id'] for r in data['orders']}
    require(all(r['order'] in ids for r in data['items'] + data['payments']), 'Orphan record')
    for case in data['cases']:
        actual = evaluate(data, case)
        require(actual == case['expected'], f"{case['name']}: {actual} != {case['expected']}")
        print(f"PASS {case['name']}: {actual}")

    # Show why this particular direct join is wrong, without changing its inputs.
    items = [r for r in data['items'] if r['order'] == 'O1']
    payments = [r for r in data['payments'] if r['order'] == 'O1']
    correct = sum(Decimal(r['value']) for r in payments)
    naive = sum(Decimal(p['value']) for _ in items for p in payments)
    require(correct == Decimal('33.00') and naive == Decimal('66.00'), 'Join example failed')
    print('PASS direct-join counterexample: correct 33.00 BRL, wrong 66.00 BRL')

    # Negative test: fail on the same composite key, not on a repeated product.
    bad = copy.deepcopy(data['items'])
    bad.append(dict(bad[0]))
    try:
        check_keys(bad, ('order', 'item'))
    except ValueError:
        print('PASS duplicate composite key rejected in memory; no rows deleted')
    else:
        raise ValueError('Duplicate key unexpectedly accepted')

    # Zero exists and is not the same as absence. No source fixture is modified.
    zero = copy.deepcopy(data)
    zero['payments'] = [r for r in zero['payments'] if r['order'] == 'O3' and r['sequence'] == 1]
    rj = next(c for c in data['cases'] if c['name'] == 'rj_missing_date')
    require(evaluate(zero, rj)['payments'] == '0.00', 'Zero confused with missing payment')
    invalid = dict(rj, start='2017-02-28', end='2017-01-01')
    try:
        evaluate(data, invalid)
    except ValueError:
        print('PASS invalid interval rejected; zero payment distinguished from absence')
    else:
        raise ValueError('Invalid interval unexpectedly accepted')
    print(f'OK: {len(data["cases"])} acceptance scenarios + 3 targeted checks. Not an ETL integration test.')


if __name__ == '__main__':
    main()
