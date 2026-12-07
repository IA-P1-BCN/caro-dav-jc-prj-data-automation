"""T10 real container/UI review probe, driven by independent aggregate SQL references.

David Lafuente (@davidlafuentem), assisted by OpenCode. No rows or credentials in output.
Executed by check_t10_compose.py via stdin inside its isolated dashboard container.
"""

from datetime import date
import errno
import json
import os
from pathlib import Path
import sys

from streamlit.testing.v1 import AppTest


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
        assert len(app.get('plotly_chart')) == 4
        summaries.append({'selection': reference['label'], 'metrics': observed, 'charts': 4})
    print(json.dumps({'status': 'passed', 'uid': os.geteuid(), 'output_readonly_errno': errno.EROFS,
                      'selections': summaries, 'visual_browser_review': 'not_performed'}))
