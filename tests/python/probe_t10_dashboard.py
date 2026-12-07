"""T10 real container/UI review probe, driven by independent aggregate SQL references.

David Lafuente (@davidlafuentem), assisted by OpenCode. No rows or credentials in output.
Executed by check_t10_compose.py via stdin inside its isolated dashboard container.
"""

from datetime import date
from decimal import Decimal
import errno
import hashlib
import json
import os
from pathlib import Path
import sys

from streamlit.testing.v1 import AppTest


def graph_specs(app):
    return [json.loads(element.proto.spec) for element in app.get('plotly_chart')]


def money(value):
    return Decimal(str(value)).quantize(Decimal('0.01'))


def check_graphs(app, expected):
    import config  # Only authoritative display labels, never metric calculations.
    specs = graph_specs(app)
    assert len(specs) == 4
    people = {trace['name']: int(trace['y'][0]) for trace in specs[0]['data']}
    assert people == expected['people'], 'Customer series differs from independent SQL'
    names = {label: uf for uf, label in config.ESTADOS_BRASIL.items()}
    trace = specs[1]['data'][0]
    states = {names[label.removesuffix(' *')]: money(value)
              for label, value in zip(trace['y'], trace['x'], strict=True)}
    assert states == {uf: money(value) for uf, value in expected['states']}, 'Geography series differs from SQL'
    trace = specs[2]['data'][0]
    months = dict(zip([value[:7] for value in trace['x']], map(int, trace['y']), strict=True))
    assert len(months) == len(trace['x']), 'Duplicate month in graph'
    year, month = map(int, expected['calendar'][0].split('-'))
    calendar = []
    while f'{year:04}-{month:02}' <= expected['calendar'][1]:
        calendar.append(f'{year:04}-{month:02}')
        year, month = (year+1, 1) if month == 12 else (year, month+1)
    source_months = dict(expected['months'])
    assert months == {key: source_months.get(key, 0) for key in calendar}, 'Monthly series differs from SQL'
    for dimension, key in (('vendedores', 'sellers'), ('categorias', 'categories')):
        if app.radio(key='dimension').value != dimension:
            app.radio(key='dimension').set_value(dimension).run()
        assert not app.exception
        trace = graph_specs(app)[3]['data'][0]
        labels = [hashlib.sha256(label.encode()).hexdigest() for label in trace['y']] \
            if dimension == 'vendedores' else trace['y']
        actual = [(label, money(value)) for label, value in zip(labels, trace['x'], strict=True)]
        # Plotly displays the top 10 in reverse order. SQL supplies rank explicitly: JSON
        # aggregation order is unspecified, and sorting labels/hashes would hide wrong ties.
        target = [(label, money(value)) for label, value, rank
                  in sorted(expected[key], key=lambda row: row[2], reverse=True)]
        assert actual == target, f'{dimension} ranking differs from SQL, including ties (identifiers not logged)'
        assert list(trace['x']) == sorted(trace['x']), 'Ranking is not ordered'


def main(references):
    # AppTest does not perform Streamlit CLI's script-directory sys.path setup.
    sys.path.insert(0, '/app/dashboard')
    assert os.geteuid() == 10001
    assert not any(key.startswith('MYSQL') for key in os.environ)
    try:
        Path('/app/output/t10-forbidden-write').write_bytes(b'not-allowed')
    except OSError as error:
        assert error.errno == errno.EROFS, error.errno
    else:
        raise AssertionError('Dashboard output mount unexpectedly writable')
    summaries = []
    for reference in references:
        app = AppTest.from_file('/app/dashboard/app.py', default_timeout=180).run()
        assert not app.exception, 'Dashboard failed before filters were available'
        if reference['start']:
            app.date_input[0].set_value((date.fromisoformat(reference['start']),
                                        date.fromisoformat(reference['end'])))
        states = [reference['state']] if reference['state'] else list(app.multiselect[0].options)
        # Options use raw UF values in the widget state; display labels are formatted.
        if not reference['state']:
            states = app.multiselect[0].value
        app.multiselect[0].set_value(states).run()
        assert not app.exception, 'Dashboard raised an exception'
        observed = {element.label: element.value for element in app.metric}
        assert observed == reference['metrics'], (reference['label'], observed, reference['metrics'])
        check_graphs(app, reference['graphs'])
        summaries.append({'selection': reference['label'], 'metrics': observed, 'charts': 4,
                          'graph_series_match_independent_sql': True, 'both_ranking_dimensions_checked': True})
    print(json.dumps({'status': 'passed', 'uid': os.geteuid(), 'output_readonly_errno': errno.EROFS,
                      'selections': summaries, 'visual_browser_review': 'not_performed'}))
