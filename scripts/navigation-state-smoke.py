#!/usr/bin/env python3
"""Native scroll reset regression using local pages and gated image responses.

Uses adb reverse, real remote keys and fixture telemetry. No JavaScript injection,
private application files, root, or navigation mode changes are required.
"""
import argparse
import http.server
import json
from pathlib import Path
import re
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
HTML = r'''<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1">
<title>Navigation state fixture</title><style>
html,body{margin:0;background:#14212c;color:white;font:24px sans-serif;overflow-anchor:none}
h1{margin:0;height:90px}#gate{width:32px;height:32px}#before{height:1400px}
#target{height:100px;background:#345}#after{height:2400px}
</style></head><body><h1>Navigation state fixture</h1>__GATE__
<div id=before>Content before anchor</div><div id=target>Anchor target</div><div id=after>Content after anchor</div>
<script>var navigationId=/(?:^|&)navigation=([^&]*)/.exec(location.search.slice(1))[1],
documentId=__DOCUMENT_ID__,reportSequence=0;
function report(){var target=document.getElementById('target').getBoundingClientRect();
var state={navigationId:navigationId,documentId:documentId,reportSequence:++reportSequence,
path:location.pathname,hash:location.hash,readyState:document.readyState,y:Math.round(scrollY),
anchorY:Math.round(target.top),viewportHeight:innerHeight,
documentHeight:Math.max(document.documentElement.scrollHeight,document.body.scrollHeight)};
var x=new XMLHttpRequest();x.open('POST','/metrics');x.send(JSON.stringify(state));}
setInterval(report,160);report();</script></body></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', default='emulator-5584')
    parser.add_argument('--physical-device', action='store_true')
    parser.add_argument('--output-prefix', default='')
    args = parser.parse_args()
    physical = not args.serial.startswith('emulator-')
    if physical and not args.physical_device:
        raise RuntimeError('Physical-device UI testing requires --physical-device')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        raise ValueError('Output prefix must be a safe filename prefix')
    output = ROOT / 'build/device-checks'
    output.mkdir(parents=True, exist_ok=True)
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial]
    latest, reports, gates, gate_requests = {}, [], {}, set()
    lock = threading.Lock()
    navigation_sequence, document_sequence, received_sequence = 0, 0, 0
    result = {'result': 'FAIL', 'serial': args.serial, 'physical_device': physical, 'checks': [],
              'navigation_mode_changed': False, 'samples': [],
              'scope': 'Local WebView fixture; explicit URLs, fragment redirects, gated loading and native Back'}

    def adb(*parts):
        process = subprocess.run(base + list(parts), capture_output=True, timeout=30)
        if process.returncode:
            raise RuntimeError(process.stderr.decode('utf-8', 'replace'))
        return process.stdout

    def key(code):
        adb('shell', 'input', 'keyevent', str(code))

    def focused(timeout=12):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            windows = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
            match = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', windows)
            if match and 'com.lantern.tvbrowser' in match[1] and 'MainActivity' in match[1]:
                return
            time.sleep(.15)
        raise AssertionError('Browser MainActivity has no native window focus')

    def wait_state(navigation, path, ready='complete', since=-1, predicate=lambda s: True, timeout=12):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with lock:
                state = latest.get(navigation, {}).copy()
            if (state.get('path') == path and state.get('readyState') == ready
                    and state.get('receivedSequence', -1) > since and predicate(state)):
                return state
            time.sleep(.05)
        raise AssertionError('Fixture state timeout: ' + json.dumps({'navigation': navigation, 'path': path,
                             'ready': ready, 'since': since, 'last': state}))

    def sample(label, state):
        result['samples'].append({'stage': label, 'metrics': state.copy()})

    def observe(state, predicate, reason, count=4, ready='complete'):
        first_received = state['receivedSequence']
        for _ in range(count):
            state = wait_state(state['navigationId'], state['path'], ready=ready, since=state['receivedSequence'])
        with lock:
            observed = [r for r in reports if r['navigationId'] == state['navigationId']
                        and first_received <= r['receivedSequence'] <= state['receivedSequence']
                        and r['readyState'] == ready]
        if not observed or not all(predicate(r) for r in observed):
            raise AssertionError(reason + ': ' + json.dumps(observed))
        sample(reason, state)
        return state

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            nonlocal received_sequence
            state = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            with lock:
                navigation = state.get('navigationId')
                if navigation in gates:
                    previous = latest.get(navigation, {})
                    if (int(state.get('documentId', 0)) > int(previous.get('documentId', 0))
                            or (state.get('documentId') == previous.get('documentId')
                                and state.get('reportSequence', 0) > previous.get('reportSequence', 0))):
                        received_sequence += 1
                        state['receivedSequence'] = received_sequence
                        latest[navigation] = state
                        reports.append(state)
            self.send_response(204); self.end_headers()

        def do_GET(self):
            nonlocal document_sequence
            parsed = urlsplit(self.path)
            navigation = parse_qs(parsed.query).get('navigation', [''])[0]
            if parsed.path == '/redirect-fragment':
                self.send_response(302)
                self.send_header('Location', '/anchor?navigation=' + navigation + '#target')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', '0'); self.end_headers(); return
            if parsed.path == '/gate.svg':
                with lock:
                    gate_requests.add(navigation); gate = gates.get(navigation)
                if gate is not None:
                    gate.wait(60)
                data = b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" fill="#456"/></svg>'
                content_type = 'image/svg+xml'
            else:
                with lock:
                    document_sequence += 1
                    document_id = str(document_sequence)
                gate_html = ('<img id=gate width=32 height=32 src="/gate.svg?navigation=' + navigation + '">') if parsed.path.startswith('/slow') else ''
                data = HTML.replace('__GATE__', gate_html).replace('__DOCUMENT_ID__', json.dumps(document_id)).encode()
                content_type = 'text/html; charset=utf-8'
            self.send_response(200); self.send_header('Content-Type', content_type)
            self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(data))); self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = str(server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def open_page(path, fragment='', ready='complete', expected_path=None):
        nonlocal navigation_sequence
        with lock:
            navigation_sequence += 1
            navigation = str(navigation_sequence)
            gates[navigation] = threading.Event()
        url = 'http://127.0.0.1:' + port + path + '?navigation=' + navigation + fragment
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', url)
        state = wait_state(navigation, expected_path or path, ready=ready)
        focused()
        state = wait_state(navigation, expected_path or path, ready=ready, since=state['receivedSequence'])
        sample('open ' + path + fragment, state)
        return state

    def scroll_down(state):
        y = state['y']
        minimum = min(state['documentHeight'] - state['viewportHeight'] - y, state['viewportHeight'] * .35)
        if minimum <= 0:
            raise AssertionError('Fixture has no room to test downward scrolling')
        key(93)
        state = wait_state(state['navigationId'], state['path'], ready=state['readyState'], since=state['receivedSequence'],
                           predicate=lambda s: s['y'] - y >= minimum - 1)
        stable_reports = 0
        for _ in range(12):
            previous_y = state['y']
            state = wait_state(state['navigationId'], state['path'], ready=state['readyState'], since=state['receivedSequence'])
            stable_reports = stable_reports + 1 if abs(state['y'] - previous_y) <= 1 else 0
            if stable_reports >= 2:
                break
        else:
            raise AssertionError('Native Page Down did not settle across fresh fixture reports')
        sample('native Page Down', state)
        return state

    def passed(name):
        result['checks'].append(name); print('PASS: ' + name, flush=True)

    def is_top(state):
        return abs(state['y']) <= 1

    def is_anchor(state):
        return state['hash'] == '#target' and state['y'] > 500 and -2 <= state['anchorY'] <= 5

    reverse_added, primary_error = False, None
    try:
        adb('reverse', 'tcp:' + port, 'tcp:' + port); reverse_added = True
        scroll_down(open_page('/old-page'))
        observe(open_page('/fresh-page'), is_top, 'explicit new document starts at top')
        passed('explicit new document starts at top after an already scrolled document')
        observe(open_page('/anchor', fragment='#target'), is_anchor, 'direct fragment anchor preserved')
        passed('explicit fragment navigation preserves target anchor position')
        observe(open_page('/redirect-fragment', expected_path='/anchor'), is_anchor, 'redirect fragment anchor preserved')
        passed('HTTP redirect to a fragment preserves target anchor position')

        slow = open_page('/slow-scroll', ready='interactive')
        slow = observe(slow, is_top, 'slow document initially visible at top', count=2, ready='interactive')
        with lock:
            if slow['navigationId'] not in gate_requests:
                raise AssertionError('Slow resource gate was never requested')
        scrolled = scroll_down(slow); expected_y = scrolled['y']
        with lock:
            gates[slow['navigationId']].set()
        complete = wait_state(slow['navigationId'], '/slow-scroll', since=scrolled['receivedSequence'])
        observe(complete, lambda s: abs(s['y'] - expected_y) <= 2, 'slow resource finish preserves user scroll')
        passed('user scrolling before slow-resource finish is not reset to zero')

        history = scroll_down(open_page('/history-base')); expected_y = history['y']
        slow_history = open_page('/slow-history', ready='interactive')
        observe(slow_history, is_top, 'history destination remains loading', count=2, ready='interactive')
        with lock:
            before_back = received_sequence
        key(4)
        restored = wait_state(history['navigationId'], '/history-base', since=before_back)
        observe(restored, lambda s: abs(s['y'] - expected_y) <= 2, 'Back during loading preserves history scroll')
        with lock:
            gates[slow_history['navigationId']].set()
        passed('Back while an explicit destination is loading restores the previous scroll position')
        result['result'] = 'PASS'
    except Exception as error:
        primary_error = error; result['error'] = str(error)
        try:
            data = adb('exec-out', 'screencap', '-p'); start = data.find(bytes([137,80,78,71,13,10,26,10]))
            if start < 0:
                raise RuntimeError('No failure screenshot PNG')
            screenshot = output / (args.output_prefix + 'navigation-state-failure.png')
            screenshot.write_bytes(data[start:]); result['failure_screenshot'] = screenshot.name
        except Exception as capture_error:
            result['screenshot_error'] = str(capture_error)
        raise
    finally:
        with lock:
            for gate in gates.values():
                gate.set()
            result['last_fixture_states'] = latest.copy()
        cleanup_errors = []
        for label, action in [('remove adb reverse', lambda: adb('reverse', '--remove', 'tcp:' + port) if reverse_added else None),
                              ('stop fixture server', server.shutdown), ('close fixture server', server.server_close)]:
            try:
                action()
            except Exception as error:
                cleanup_errors.append(label + ': ' + str(error))
        if cleanup_errors:
            result['result'] = 'FAIL'; result['cleanup_errors'] = cleanup_errors
        try:
            (output / (args.output_prefix + 'navigation-state-result.json')).write_text(json.dumps(result, indent=2), encoding='utf-8')
        except Exception as error:
            cleanup_errors.append('write report: ' + str(error))
        if cleanup_errors and primary_error is None:
            raise RuntimeError('; '.join(cleanup_errors))


if __name__ == '__main__':
    main()
