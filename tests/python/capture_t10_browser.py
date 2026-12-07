"""Capture the real T10 page only after UI readiness, using existing Chrome and Tornado.

David Lafuente (@davidlafuentem), assisted by OpenCode. Isolated profile and loopback DevTools;
never attaches to the user's browser, disables its sandbox, or installs a browser/dependencies.
"""

import asyncio
import base64
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from tornado.websocket import websocket_connect


def capture(browser, directory, url):
    directory = Path(directory)
    profile = directory / 'isolated browser profile'
    flags = [str(browser), '--headless=new', '--no-first-run', '--no-default-browser-check',
             '--disable-background-networking', '--disable-sync', '--disable-extensions',
             '--disable-component-update', f'--user-data-dir={profile}',
             '--remote-debugging-port=0', '--window-size=1600,1800', 'about:blank']
    with (directory / 'browser-capture.log').open('w', encoding='utf-8') as log:
        process = subprocess.Popen(flags, stdout=log, stderr=log, start_new_session=os.name != 'nt')
        try:
            async def visit():
                deadline = time.monotonic() + 30
                port_file = profile / 'DevToolsActivePort'
                while not port_file.is_file():
                    if process.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError('Isolated Chrome did not expose its loopback debugging endpoint')
                    await asyncio.sleep(.1)
                port, endpoint = port_file.read_text(encoding='utf-8').splitlines()[:2]
                connection = await websocket_connect(f'ws://127.0.0.1:{port}{endpoint}')
                identity = 0
                async def call(method, params=None, session=None):
                    nonlocal identity
                    identity += 1
                    message = {'id': identity, 'method': method, 'params': params or {}}
                    if session:
                        message['sessionId'] = session
                    await connection.write_message(json.dumps(message))
                    while True:
                        raw = await asyncio.wait_for(connection.read_message(), timeout=30)
                        if raw is None:
                            raise RuntimeError('Isolated browser connection closed before capture')
                        reply = json.loads(raw)
                        if reply.get('id') == identity:
                            if 'error' in reply:
                                raise RuntimeError(f'Isolated browser command failed: {method}')
                            return reply.get('result', {})
                try:
                    target = await call('Target.createTarget', {'url': 'about:blank'})
                    session = (await call('Target.attachToTarget', {'targetId': target['targetId'],
                                                                  'flatten': True}))['sessionId']
                    await call('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1800,
                                                                      'deviceScaleFactor': 1, 'mobile': False}, session)
                    await call('Page.navigate', {'url': url}, session)
                    deadline = time.monotonic() + 180
                    expression = ('document.querySelectorAll(\'[data-testid="stMetricValue"]\').length === 5'
                                  ' && document.querySelectorAll(".js-plotly-plot").length === 4')
                    while True:
                        result = await call('Runtime.evaluate', {'expression': expression, 'returnByValue': True}, session)
                        if result.get('result', {}).get('value') is True:
                            break
                        if time.monotonic() >= deadline:
                            raise RuntimeError('Real UI never reached five metrics and four rendered Plotly graphs')
                        await asyncio.sleep(.25)
                    image = await call('Page.captureScreenshot', {'format': 'png'}, session)
                    (directory / 'dashboard.png').write_bytes(base64.b64decode(image['data']))
                    version = await call('Browser.getVersion')
                    return {'capture': 'dashboard.png', 'readiness': '5 metrics / 4 rendered Plotly graphs',
                            'browser': version['product'], 'profile': 'isolated',
                            'visual_review': 'pending_image_inspection'}
                finally:
                    connection.close()
            return asyncio.run(visit())
        finally:
            if process.poll() is None:
                if os.name == 'nt':
                    process.terminate()
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    if os.name == 'nt':
                        process.kill()
                    else:
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=15)
