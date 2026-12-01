#!/usr/bin/env python3
"""Native tab lifecycle regression for explicitly disposable local emulator tabs.

Requires --disposable-fixture-tabs. Only an actual Android emulator is accepted;
all existing native tab labels must describe localhost pages or empty new tabs.
The test never writes private app files or seeds preferences, touches a physical
device, or navigates an original tab. It creates two local fixture tabs, switches
them, closes/restores one, and closes only its own appended tabs in cleanup.
The original live-tab count/selection are restored. The recently-closed slot is
intentionally replaced by a QA tab and this irreversible UI detail is reported.
"""
import argparse
import hashlib
import http.server
import json
from pathlib import Path
import re
import subprocess
import threading
import time
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
OUT = ROOT / 'build/device-checks'


def parse_tab_label(label):
    """Return native index, selection marker, title and authority; never log it."""
    match = re.fullmatch(r'([●○]) (\d+)  ([\s\S]*)', label)
    if not match or '\n' not in match[3]:
        raise AssertionError('Native tab label structure changed')
    title, authority = match[3].rsplit('\n', 1)
    return {'index': int(match[2]) - 1, 'selected': match[1] == '●',
            'title': title, 'authority': authority}


def local_fixture_tab(tab):
    authority = tab['authority']
    if not authority:
        return tab['title'] == '新标签页'
    if not re.fullmatch(r'(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?', authority, re.I):
        return False
    try:
        parsed = urlsplit('http://' + authority)
        return parsed.hostname in ('127.0.0.1', 'localhost') and (parsed.port is None or 1 <= parsed.port <= 65535)
    except ValueError:
        return False


def safe_ui_observation(nodes):
    """Native structure only; never retain tab titles, URLs or field contents."""
    def title_label(text):
        if text in ('浏览工具', '浏览工具 · 全部工具', '浏览工具 · 网页与窗口'):
            return text
        if re.fullmatch(r'标签页 · [1-8] / 8', text):
            return text
        return 'other dialog (text omitted)'
    titles = [title_label(n.get('text', '')) for n in nodes
              if n.get('resource-id', '').endswith('/alertTitle')]
    focus = [n for n in nodes if n.get('focused') == 'true']
    return {'dialog_titles': titles,
            'focus': [{'class': n.get('class'), 'bounds': n.get('bounds'),
                       'resource_id': n.get('resource-id'),
                       'text_present': bool(n.get('text'))} for n in focus]}


def native_list_rows(nodes):
    """Return visible native list labels, independent of row focus/selection."""
    lists = [n for n in nodes if n.get('resource-id', '').endswith('/select_dialog_listview')]
    if len(lists) != 1:
        raise AssertionError('Expected exactly one native dialog ListView')
    return [n for n in lists[0].iter('node') if n is not lists[0] and n.get('text')
            and (n.get('resource-id', '').endswith('/text1') or
                 n.get('class') in ('android.widget.TextView', 'android.widget.CheckedTextView'))]


def safe_tab_rows(nodes):
    rows = [parse_tab_label(n.get('text', '')) for n in native_list_rows(nodes)
            if re.match(r'[●○] \d+  ', n.get('text', ''))]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--disposable-fixture-tabs', action='store_true',
                        help='Allow the emulator recently-closed slot to become a QA fixture tab')
    parser.add_argument('--output-prefix', default='')
    args = parser.parse_args()
    if not args.disposable_fixture_tabs:
        raise RuntimeError('Explicit --disposable-fixture-tabs is required; recently-closed data changes')
    if not args.serial.startswith('emulator-'):
        raise RuntimeError('Tab lifecycle smoke is restricted to an actual emulator')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        raise ValueError('Output prefix must be a filename prefix')
    OUT.mkdir(parents=True, exist_ok=True)
    base = [str(ADB), '-s', args.serial]
    run = 'qa-tabs-' + hashlib.sha256(str(time.time_ns()).encode()).hexdigest()[:10]
    result = {'serial': args.serial, 'result': 'FAIL', 'checks': [],
              'disposable_fixture_tabs': True, 'recently_closed_slot_changed': False,
              'coverage_limits': ['local emulator fixture only; no physical device or public websites',
                                  'recently-closed slot intentionally becomes a QA fixture tab',
                                  'inactive tabs preserve browser state; this is not simultaneous video playback']}
    current_state, lock = {}, threading.Lock()
    sequence = [0]
    baseline = None
    reverse_added = False
    verified_emulator = False
    created_slots = set()
    last_nodes = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): pass

        def do_GET(self):
            case = self.path.rsplit('/', 1)[-1]
            if self.path not in ('/' + run + '/a', '/' + run + '/b'):
                self.send_error(404)
                return
            body = ('<!doctype html><meta charset="utf-8"><meta name="viewport" '
                    'content="width=device-width,initial-scale=1"><title>' + run + ' ' + case.upper() + '</title>'
                    '<style>body{margin:0;background:#152734;color:white;font:26px sans-serif}'
                    'main{height:5000px;padding:30px;box-sizing:border-box}</style><main><h1>Local tab ' + case.upper() + '</h1>'
                    '<p>Independent document and scroll-state fixture</p></main><script>'
                    'var sequence=0,documentId=String(Date.now())+"-"+String(Math.random());'
                    'function report(){var x=new XMLHttpRequest();x.open("POST","/metrics");'
                    'x.send(JSON.stringify({run:' + json.dumps(run) + ',path:location.pathname,'
                    'y:window.pageYOffset,ready:document.readyState,sequence:++sequence,documentId:documentId}));}'
                    'setInterval(report,120);report();</script>').encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if self.path != '/metrics' or not 0 < length <= 2048:
                    self.send_error(400)
                    return
                data = json.loads(self.rfile.read(length))
                if data.get('run') != run or data.get('path') not in ('/' + run + '/a', '/' + run + '/b'):
                    self.send_error(400)
                    return
                with lock:
                    sequence[0] += 1
                    current_state.clear()
                    current_state.update(data, observation=sequence[0], received=time.monotonic())
                self.send_response(204)
                self.end_headers()
            except (ValueError, OSError, TypeError):
                self.send_error(400)

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = server.server_address[1]
    fixture = 'http://127.0.0.1:' + str(port) + '/' + run
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def adb(*parts):
        completed = subprocess.run(base + list(parts), capture_output=True, timeout=35)
        if completed.returncode:
            raise RuntimeError('ADB operation failed: ' + ' '.join(parts[:2]))
        return completed.stdout

    def key(code, count=1):
        adb('shell', 'input', 'keyevent', *([str(code)] * count))

    def ui():
        nonlocal last_nodes
        for _ in range(4):
            adb('shell', 'uiautomator', 'dump', '--compressed', '/sdcard/tabs-smoke-qa.xml')
            raw = adb('exec-out', 'cat', '/sdcard/tabs-smoke-qa.xml')
            try:
                last_nodes = list(ET.fromstring(raw).iter('node'))
                return last_nodes
            except ET.ParseError:
                time.sleep(.25)
        raise AssertionError('Native hierarchy did not become readable')

    def focused(nodes=None):
        nodes = ui() if nodes is None else nodes
        choices = [n for n in nodes if n.get('focused') == 'true' and n.get('text')]
        if not choices:
            choices = [n for n in nodes if n.get('selected') == 'true' and n.get('text')]
        return choices[-1] if choices else None

    def wait_window():
        end = time.monotonic() + 12
        while time.monotonic() < end:
            windows = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
            current = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', windows)
            if current and 'com.lantern.tvbrowser' in current[1] and 'MainActivity' in current[1]: return
            time.sleep(.25)
        raise AssertionError('Browser did not acquire the native window')

    def failure_diagnostics():
        result['failure_substage'] = result.get('substage')
        result['failure_native_ui'] = safe_ui_observation(last_nodes)
        try:
            windows = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
            current = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', windows)
            browser_focused = bool(current and 'com.lantern.tvbrowser' in current[1]
                                   and 'MainActivity' in current[1])
            result['failure_browser_window_focused'] = browser_focused
            unsafe_dialog = any(title == 'other dialog (text omitted)' for title in
                                result['failure_native_ui']['dialog_titles'])
            # Never capture before the disposable localhost baseline is accepted,
            # outside our browser, or when a credential editor appears.
            has_password = any(n.get('password') == 'true' for n in last_nodes)
            if baseline is not None and created_slots and browser_focused and not unsafe_dialog and not has_password:
                path = OUT / (args.output_prefix + 'tabs-failure.png')
                png = adb('exec-out', 'screencap', '-p')
                if not png.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])):
                    raise AssertionError('Screenshot output is not PNG')
                path.write_bytes(png)
                result['failure_screenshot'] = path.name
            else:
                result['failure_screenshot_skipped'] = 'unverified baseline, unrelated window/dialog, or credential field'
        except Exception as error:
            result['failure_diagnostic_error'] = type(error).__name__

    def observe_transition(expected_title=None, dismissed=False):
        """Observe one already-issued action; never resend confirmation/menu."""
        started = time.monotonic()
        history = []
        while True:
            nodes = ui()
            observation = safe_ui_observation(nodes)
            if not history or observation != history[-1]:
                history.append(observation)
            titles = [n.get('text', '') for n in nodes
                      if n.get('resource-id', '').endswith('/alertTitle')]
            ready = (not titles) if dismissed else any(
                re.fullmatch(expected_title, title) for title in titles)
            if ready:
                result.setdefault('native_transition_observations', []).append({
                    'stage': result.get('stage'), 'substage': result.get('substage'),
                    'expected': 'dialog dismissed' if dismissed else expected_title,
                    'elapsed_seconds': round(time.monotonic() - started, 2),
                    'observations': history[-6:]})
                return nodes
            if time.monotonic() - started >= 12:
                result.setdefault('native_transition_observations', []).append({
                    'stage': result.get('stage'), 'substage': result.get('substage'),
                    'expected': 'dialog dismissed' if dismissed else expected_title,
                    'timed_out': True, 'observations': history[-6:]})
                raise AssertionError('Native transition timed out waiting for ' +
                                     ('dialog dismissal' if dismissed else expected_title))
            time.sleep(.15)

    def choose(index, expected=None, activate=True, next_title=None):
        trace = {'stage': result.get('stage'), 'substage': result.get('substage'),
                 'requested_index': index, 'steps': []}
        result.setdefault('native_row_focus_observations', []).append(trace)
        previous = None
        scan_direction = 20
        for _ in range(36):
            nodes = ui()
            rows = native_list_rows(nodes)
            is_tabs = any(re.fullmatch(r'标签页 · [1-8] / 8', n.get('text', ''))
                          for n in nodes if n.get('resource-id', '').endswith('/alertTitle'))
            def matches(row):
                text = row.get('text', '')
                if expected is not None:
                    return text.startswith(expected)
                if not is_tabs:
                    raise AssertionError('Native command target requires a known label')
                if index < 3:
                    return text.startswith(('＋ 新标签页', '关闭当前标签', '恢复最近关闭')[index])
                return bool(re.match(r'[●○] ' + str(index - 2) + r'  ', text))
            targets = [n for n in rows if matches(n)]
            if len(targets) > 1:
                raise AssertionError('Native list target is ambiguous')
            active = [n for n in rows if n.get('focused') == 'true']
            if not active:
                active = [n for n in rows if n.get('selected') == 'true']
            if len(active) > 1:
                raise AssertionError('Native list focus is ambiguous')
            current = active[0] if active else None
            text = '' if current is None else current.get('text', '')
            marker = re.match(r'[●○] (\d+)  ', text)
            signature = None if current is None else (text, current.get('bounds'))
            step = {'visible_tab_indices': [r['index'] for r in safe_tab_rows(nodes)],
                    'focused_tab_index': int(marker[1]) - 1 if marker else None,
                    'focused_row_bounds': None if current is None else current.get('bounds'),
                    'target_visible': bool(targets)}
            trace['steps'].append(step)
            if current is not None and matches(current):
                label = text
                break
            if current is None:
                direction = 20
            elif targets:
                current_box = list(map(int, re.findall(r'\d+', current.get('bounds', ''))))
                target_box = list(map(int, re.findall(r'\d+', targets[0].get('bounds', ''))))
                if len(current_box) != 4 or len(target_box) != 4:
                    raise AssertionError('Native row focus bounds missing')
                direction = 20 if target_box[1] > current_box[1] else 19
            else:
                if signature == previous:
                    scan_direction = 19 if scan_direction == 20 else 20
                direction = scan_direction
            step['direction'] = direction
            previous = signature
            key(direction)
        else:
            raise AssertionError('Observed D-pad navigation did not reach the native target row')
        if activate:
            key(23)
            if next_title is not None:
                observe_transition(expected_title=next_title)
            else:
                observe_transition(dismissed=True)
        return label

    def dismiss_dialogs():
        for _ in range(4):
            if not any(n.get('resource-id', '').endswith('/alertTitle') for n in ui()): return
            key(4)
            observe_transition(dismissed=True)
        raise AssertionError('Native dialog could not be dismissed')

    def tab_state():
        result['substage'] = 'dismiss prior dialog before reading tabs'
        dismiss_dialogs()
        wait_window()
        result['substage'] = 'open tools menu once and observe title'
        key(82)
        nodes = observe_transition(expected_title='浏览工具')
        result['substage'] = 'open web-and-window group once and observe title'
        choose(0, '网页与窗口', next_title='浏览工具 · 网页与窗口')
        result['substage'] = 'open tab manager once and observe count title'
        choose(5, '标签页管理', next_title=r'标签页 · [1-8] / 8')
        nodes = last_nodes
        title = next((n.get('text', '') for n in nodes if n.get('text', '').startswith('标签页 · ')), '')
        match = re.search(r'· (\d+) / 8', title)
        if not match or not 1 <= int(match[1]) <= 8: raise AssertionError('Tab count could not be read')
        count = int(match[1])
        rows = safe_tab_rows(nodes)
        result.setdefault('native_tab_snapshot_observations', []).append({
            'stage': result.get('stage'), 'count': count,
            'visible_indices': [row['index'] for row in rows],
            'selected_indices': [row['index'] for row in rows if row['selected']]})
        if [row['index'] for row in rows] != list(range(count)):
            raise AssertionError('Native tab row indices do not match the count')
        selected = [i for i, row in enumerate(rows) if row['selected']]
        if len(selected) != 1: raise AssertionError('Native selected tab is ambiguous')
        return {'rows': rows, 'selected': selected[0], 'count': count}

    def passed(label):
        result['checks'].append(label)
        print('PASS: ' + label, flush=True)

    def page(case, since, expected_y=None, minimum_y=None, stable_seconds=None):
        expected_path = '/' + run + '/' + case
        stable_seconds = (1.2 if minimum_y is not None else 0) if stable_seconds is None else stable_seconds
        observed = -1
        consecutive = 0
        stable_started = None
        stable_key = None
        stable_samples = 0
        stable_duration = 0
        received_reports = 0
        samples = []
        end = time.monotonic() + 12
        while time.monotonic() < end:
            with lock: state = current_state.copy()
            if state.get('observation', -1) != observed:
                observed = state.get('observation', -1)
                received_reports += 1
                safe_case = next((value for value in ('a', 'b')
                                  if state.get('path') == '/' + run + '/' + value), 'unknown')
                ready = state.get('ready')
                samples.append({'case': safe_case,
                                'ready': ready if ready in ('loading', 'interactive', 'complete') else 'unknown',
                                'y': state.get('y') if isinstance(state.get('y'), (int, float)) else None,
                                'age_seconds': round(max(0, time.monotonic() - state.get('received', 0)), 3),
                                'received_after_action': state.get('received', 0) >= since})
                samples = samples[-12:]
                valid = (state.get('received', 0) >= since and state.get('path') == expected_path
                         and state.get('ready') == 'complete'
                         and (expected_y is None or abs(state.get('y', -10000) - expected_y) <= 8)
                         and (minimum_y is None or state.get('y', -10000) > minimum_y))
                consecutive = consecutive + 1 if valid else 0
                key = (state.get('documentId'), state.get('y'))
                if valid and state.get('documentId'):
                    if key != stable_key:
                        stable_key = key
                        stable_started = state['received']
                        stable_samples = 0
                    stable_samples += 1
                    stable_duration = state['received'] - stable_started
                else:
                    stable_key = stable_started = None
                    stable_samples = 0
                    stable_duration = 0
                if consecutive >= 3 and stable_duration >= stable_seconds and (stable_seconds == 0 or stable_samples >= 3):
                    result.setdefault('page_observations', []).append({
                        'case': case, 'y': state['y'], 'document_id': state.get('documentId'),
                        'fresh_reports': consecutive,
                        'required_stability_seconds': stable_seconds,
                        'stable_duration_seconds': round(stable_duration, 3),
                        'stable_samples': stable_samples})
                    return state
            time.sleep(.12)
        with lock:
            latest = current_state.copy()
        result.setdefault('page_failures', []).append({
            'stage': result.get('stage'), 'expected_case': case,
            'expected_y': expected_y, 'minimum_y': minimum_y,
            'required_stability_seconds': stable_seconds,
            'last_stable_duration_seconds': round(stable_duration, 3),
            'last_stable_samples': stable_samples,
            'received_reports': received_reports, 'last_consecutive_valid': consecutive,
            'latest_report_age_seconds': (round(max(0, time.monotonic() - latest['received']), 3)
                                          if 'received' in latest else None),
            'recent_samples': samples})
        raise AssertionError('Fixture ' + case.upper() + ' did not produce three fresh expected page/scroll reports')

    def open_fixture(case):
        started = time.monotonic()
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', fixture + '/' + case)
        wait_window()
        return page(case, started, 0)

    def advance_page(case, before, ordinal, minimum_y=None):
        """One real key action, then a fresh stable forward-position snapshot."""
        result['substage'] = 'advance fixture ' + case.upper() + ' page action ' + str(ordinal)
        threshold = max(before['y'], minimum_y if minimum_y is not None else before['y'])
        started = time.monotonic()
        key(93)
        after = page(case, started, minimum_y=threshold)
        observation = {'case': case, 'action_ordinal': ordinal,
                       'before_y': before['y'], 'after_y': after['y'],
                       'required_minimum_y': threshold,
                       'same_document': after.get('documentId') == before.get('documentId')}
        result.setdefault('scroll_action_observations', []).append(observation)
        if not observation['same_document']:
            raise AssertionError('Fixture document changed during a serial page action')
        if after['y'] <= before['y']:
            raise AssertionError('Serial page action did not move its fixture forward')
        return after

    def switch(index, case, expected_y=None, leaving=None):
        snapshot = tab_state()
        if index >= snapshot['count']: raise AssertionError('Requested fixture tab missing')
        row = snapshot['rows'][index]
        if row['title'] != run + ' ' + case.upper() or not local_fixture_tab(row):
            raise AssertionError('Refusing to switch a fixture slot that is no longer owned by this test')
        if leaving is not None:
            # Assert the immutable baseline again immediately before selecting
            # another tab. Never replace it with whatever the page reports now.
            page(leaving[0], time.monotonic(), leaving[1], stable_seconds=1.2)
        started = time.monotonic()
        choose(index + 3)
        return page(case, started, expected_y)

    def close_current_fixture(case):
        snapshot = tab_state()
        selected = snapshot['selected']
        row = snapshot['rows'][selected]
        if selected < baseline['count'] or row['title'] != run + ' ' + case.upper() or not local_fixture_tab(row):
            raise AssertionError('Refusing to close a tab not owned by this run')
        result['recently_closed_slot_close_requested'] = True
        choose(1, '关闭当前标签')

    try:
        if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != b'1':
            raise AssertionError('Device is not an actual emulator; no tab operation was attempted')
        verified_emulator = True
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity')
        wait_window()
        result['stage'] = 'validate disposable local-only baseline'
        baseline = tab_state()
        if not all(local_fixture_tab(row) for row in baseline['rows']):
            baseline = None
            raise AssertionError('Existing non-local or non-empty-new tab detected; no tab was created or closed')
        if baseline['count'] > 6:
            baseline = None
            raise AssertionError('Two free fixture tab slots are required; no existing tab was closed')
        result['original_tab_count'] = baseline['count']
        result['original_selected_index'] = baseline['selected']
        passed('all original native tabs are localhost fixtures or empty new tabs with two free slots')
        key(4)
        adb('reverse', 'tcp:' + str(port), 'tcp:' + str(port))
        reverse_added = True
        crash_before = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')

        for offset, case in enumerate(('a', 'b')):
            result['stage'] = 'create fixture tab ' + case.upper()
            snapshot = tab_state()
            if snapshot['count'] != baseline['count'] + offset: raise AssertionError('Unexpected tab count before creating a fixture')
            expected_index = baseline['count'] + offset
            created_slots.add(expected_index)
            choose(0, '＋ 新标签页')
            snapshot = tab_state()
            if snapshot['count'] != expected_index + 1 or snapshot['selected'] != expected_index:
                raise AssertionError('New native tab did not append and become selected')
            key(4)
            open_fixture(case)
            passed('new native tab ' + case.upper() + ' appends, becomes selected and loads its independent local document')

        result['stage'] = 'switch and preserve independent tab scroll positions'
        a_origin = switch(baseline['count'], 'a', 0)
        a_state = advance_page('a', a_origin, 1, minimum_y=100)
        a_y = a_state['y']
        b_state = switch(baseline['count'] + 1, 'b', 0, leaving=('a', a_y))
        result['fixture_b_required_y_greater_than'] = a_y + 50
        # Back-to-back keyevents can overlap WebView's native paging animation.
        # Wait for each independent action's settled report before the next key.
        # At least two actions are required; a smaller viewport may need up to
        # four real serial actions to establish a distinct restoration baseline.
        for ordinal in range(1, 5):
            b_state = advance_page('b', b_state, ordinal)
            if ordinal >= 2 and b_state['y'] > a_y + 50:
                break
        else:
            raise AssertionError('Four stable serial B page actions did not exceed fixture A by 50 pixels')
        b_y = b_state['y']
        switch(baseline['count'], 'a', a_y, leaving=('b', b_y))
        switch(baseline['count'] + 1, 'b', b_y, leaving=('a', a_y))
        passed('switching native tabs restores their distinct local documents and independent scroll positions')

        result['stage'] = 'close and reopen fixture B'
        close_current_fixture('b')
        snapshot = tab_state()
        if snapshot['count'] != baseline['count'] + 1 or snapshot['selected'] != baseline['count']:
            raise AssertionError('Closing B did not leave A selected with the expected live-tab count')
        result['recently_closed_slot_changed'] = True
        result['recently_closed_qa_case'] = 'B'
        page('a', time.monotonic(), a_y)
        passed('closing fixture B preserves fixture A and all original live tabs')
        label = choose(2, activate=False)
        if label != '恢复最近关闭': raise AssertionError('Recently-closed tab action is unavailable after closing B')
        started = time.monotonic()
        choose(2, '恢复最近关闭')
        page('b', started, b_y)
        snapshot = tab_state()
        if snapshot['count'] != baseline['count'] + 2 or snapshot['selected'] != baseline['count'] + 1:
            raise AssertionError('Reopened B did not restore the expected live-tab count/selection')
        key(4)
        passed('restore recently closed reopens fixture B with its local URL and scroll state')
        crash_after = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')
        result['browser_crash_count_before'] = crash_before
        result['browser_crash_count_after'] = crash_after
        if crash_after != crash_before:
            raise AssertionError('Browser crash entries changed during native tab lifecycle regression')
        passed('native tab lifecycle creates no new browser crash entry')
        result['result'] = 'PASS'
    except Exception as error:
        result['failure_stage'] = result.get('stage')
        result['error'] = str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__
        if verified_emulator:
            failure_diagnostics()
    finally:
        cleanup_errors = []
        if baseline is not None:
            try:
                snapshot = tab_state()
                if not baseline['count'] <= snapshot['count'] <= baseline['count'] + 2:
                    raise AssertionError('Unexpected live-tab count; refusing cleanup closes')
                for index in range(baseline['count'], snapshot['count']):
                    row = snapshot['rows'][index]
                    owned = (index in created_slots and local_fixture_tab(row)
                             and (row['title'] in (run + ' A', run + ' B')
                                  or row['title'] == '新标签页' and not row['authority']))
                    if not owned: raise AssertionError('Non-owned extra tab detected; refusing cleanup closes')
                # Remove A first so the final recently-closed entry is B when
                # both QA tabs remain. Original tabs are never closed.
                while snapshot['count'] > baseline['count']:
                    index = baseline['count']
                    row = snapshot['rows'][index]
                    choose(index + 3)
                    snapshot = tab_state()
                    if snapshot['selected'] != index: raise AssertionError('Cleanup did not select the owned fixture slot')
                    previous_count = snapshot['count']
                    result['recently_closed_slot_close_requested'] = True
                    choose(1, '关闭当前标签')
                    snapshot = tab_state()
                    if snapshot['count'] != previous_count - 1: raise AssertionError('Cleanup close did not remove exactly one owned fixture tab')
                    result['recently_closed_slot_changed'] = True
                    result['recently_closed_qa_case'] = 'A' if row['title'] == run + ' A' else 'B' if row['title'] == run + ' B' else 'empty QA tab'
                if snapshot['selected'] != baseline['selected']:
                    choose(baseline['selected'] + 3)
                    snapshot = tab_state()
                if snapshot['count'] != baseline['count'] or snapshot['selected'] != baseline['selected']:
                    raise AssertionError('Original live-tab count/selection not restored')
                if [r['authority'] for r in snapshot['rows']] != [r['authority'] for r in baseline['rows']]:
                    raise AssertionError('Original live-tab authorities changed')
                key(4)
                result['original_live_tab_count_restored'] = True
                result['original_selection_restored'] = True
                passed('owned QA tabs close and original live-tab count, order of authorities and selection are restored')
            except Exception:
                cleanup_errors.append('close only owned QA tabs and restore original live-tab count/selection')
        elif verified_emulator:
            try: dismiss_dialogs()
            except Exception: cleanup_errors.append('dismiss validation dialog')
        if reverse_added:
            try: adb('reverse', '--remove', 'tcp:' + str(port))
            except Exception: cleanup_errors.append('remove fixture adb reverse')
        for label, fn in [('remove temporary UI dump', lambda: adb('shell', 'rm', '-f', '/sdcard/tabs-smoke-qa.xml') if verified_emulator else None),
                          ('stop local fixture', server.shutdown), ('close local fixture', server.server_close)]:
            try: fn()
            except Exception: cleanup_errors.append(label)
        if cleanup_errors:
            result['cleanup_errors'] = cleanup_errors
            result['result'] = 'FAIL'
        (OUT / (args.output_prefix + 'tabs-result.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'result': result['result'], 'checks': len(result['checks']),
                          'recently_closed_slot_changed': result['recently_closed_slot_changed'],
                          'recently_closed_qa_case': result.get('recently_closed_qa_case'),
                          'cleanup_errors': cleanup_errors}, ensure_ascii=False), flush=True)
    if result['result'] != 'PASS': raise SystemExit(1)


if __name__ == '__main__':
    main()
