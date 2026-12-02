#!/usr/bin/env python3
"""Homepage/layout/tab/phone native UI smoke checks.

No root, preference writes, DevTools or public websites. Existing shortcuts,
layout and phone sessions are preserved. Tab create/close is excluded because
closing overwrites recently-closed data with no reversible public UI method.
Phone transport is adb forward, not a real Wi-Fi/mobile-browser acceptance test.
Pairing code, address and token remain in memory, never in reports/screenshots.
--only-phone explicitly excludes tabs/layout/shortcut CRUD and inherits no checks.
Physical devices require --physical-device. Start only on the homepage or a
localhost fixture; this flag does not permit replacing an existing public page.
An independent progress JSON records only generated QA markers, phases and counts;
it is not a formal result or proof that generated shortcut candidates were saved.
"""
import argparse
import hashlib
import http.client
import http.server
import json
from pathlib import Path
import re
import subprocess
import threading
import time
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
OUT = ROOT / 'build/device-checks'


def await_exact_native_text(read_editor, previous, expected, observation, *, now=None, sleep=None):
    """Wait at most five seconds for one already-sent update; never resend it.

    Every read must pass the caller's unchanged ownership/focus guard. Only the
    immediately previous legal value may lag behind the exact expected value.
    """
    now, sleep = now or time.monotonic, sleep or time.sleep
    started = now()
    deadline = started + 5
    observation.update({'budget_seconds': 5, 'previous_length': len(previous),
                        'expected_length': len(expected), 'reads': 0,
                        'previous_value_reads': 0, 'observed_length': None,
                        'exact': False, 'guard_failed': False,
                        'unexpected_value': False, 'deadline_exceeded': False,
                        'elapsed_seconds': 0})
    while now() < deadline:
        try:
            observed = read_editor()
        except Exception:
            observation['guard_failed'] = True
            observation['elapsed_seconds'] = round(now() - started, 3)
            raise
        completed = now()
        observation['reads'] += 1
        observation['observed_length'] = len(observed)
        observation['elapsed_seconds'] = round(completed - started, 3)
        if completed >= deadline:
            observation['deadline_exceeded'] = True
            break
        if observed == expected:
            observation['exact'] = True
            return observed
        if observed != previous:
            observation['unexpected_value'] = True
            raise AssertionError('Paced native text has an unexpected value; no save submitted')
        observation['previous_value_reads'] += 1
        remaining = deadline - now()
        if remaining > 0:
            sleep(min(.1, remaining))
    observation['deadline_exceeded'] = True
    raise AssertionError('Paced native text did not reach the exact value within five seconds; no save submitted')


def native_page_nodes(nodes):
    """Exclude WebView/DOM descendants from initial-surface evidence."""
    excluded = {id(child) for node in nodes if node.get('class', '').endswith('WebView')
                for child in node.iter('node')}
    return [node for node in nodes if id(node) not in excluded]


def phone_initial_page(nodes):
    """Capture a unique localhost native address or both native home markers."""
    nodes = native_page_nodes(nodes)
    if any(n.get('resource-id', '').endswith('/alertTitle') for n in nodes):
        raise AssertionError('Existing native dialog preserved; phone-only preflight stopped')
    addresses = [n.get('text', '') for n in nodes if re.match(r'https?://', n.get('text', ''), re.I)]
    if len(addresses) == 1 and urlsplit(addresses[0]).hostname in ('localhost', '127.0.0.1'):
        return {'url': addresses[0]}
    markers = ('管理快捷入口', '调整首页布局')
    if not addresses and all(any(n.get('text') == marker for n in nodes) for marker in markers):
        return {'url': None}
    raise AssertionError('Phone-only preflight requires one localhost native address or both homepage markers')


def await_phone_initial_page(read_ui, original, observations, *, now=None, sleep=None):
    """Confirm the captured native surface twice before a 15-second deadline."""
    now, sleep = now or time.monotonic, sleep or time.sleep
    started = now()
    deadline, consecutive, attempt = started + 15, 0, 0
    while now() < deadline:
        nodes = native_page_nodes(read_ui())
        completed = now()
        attempt += 1
        addresses = [n.get('text', '') for n in nodes if re.match(r'https?://', n.get('text', ''), re.I)]
        dialogs = sum(n.get('resource-id', '').endswith('/alertTitle') for n in nodes)
        markers = sum(any(n.get('text') == marker for n in nodes)
                      for marker in ('管理快捷入口', '调整首页布局'))
        exact = sum(address == original['url'] for address in addresses) if original['url'] else 0
        matched = (addresses == [original['url']] if original['url'] else not addresses and markers == 2)
        in_budget = completed < deadline
        consecutive = consecutive + 1 if matched and not dialogs and in_budget else 0
        observations.append({'attempt': attempt, 'elapsed_seconds': round(completed - started, 3),
                             'native_dialog_count': dialogs, 'native_address_count': len(addresses),
                             'exact_address_matches': exact, 'homepage_marker_matches': markers,
                             'within_budget': in_budget, 'consecutive_matches': consecutive})
        if len(observations) > 32:
            del observations[:-32]
        if not in_budget:
            break
        if consecutive >= 2:
            return
        remaining = deadline - now()
        if remaining > 0:
            sleep(min(.15, remaining))
    raise AssertionError('Phone-only initial page exact read-back timed out')


def progress_snapshot(run, port, checkpoint, stage, sequence, check_count, skip_count,
                      tab_count, shortcut_count, layout_captured, cleanup_in_progress):
    """Build a value-free checkpoint without user URLs, entries or pairing data."""
    if not re.fullmatch(r'qa-[0-9a-f]{10}', run):
        raise ValueError('Invalid generated QA run marker')
    if port is not None and (type(port) is not int or not 1 <= port <= 65535):
        raise ValueError('Invalid loopback fixture port')
    for count in (sequence, check_count, skip_count, tab_count, shortcut_count):
        if count is not None and (type(count) is not int or not 0 <= count <= 10000):
            raise ValueError('Invalid progress count')
    stages = {'started', 'read original tabs', 'read original shortcuts', 'read original layout',
              'change layout', 'verify changed layout', 'restore layout', 'add QA shortcuts',
              'edit QA shortcut', 'reorder QA shortcuts', 'open QA shortcut', 'phone controls',
              'main assertions complete; verifying cleanup'}
    checkpoints = {'started', 'fixture_ready', 'baseline_tabs', 'baseline_shortcuts',
                   'baseline_layout', 'business_pass', 'assertions_failed', 'cleanup_started',
                   'formal_result_written'}
    return {'schema': 'browser-controls-progress-v1', 'qa_run': run,
            'qa_generated_name_candidates': [run + '-A', run + '-B', run + '-Edited'],
            'candidate_rule': 'Verify exact title and owned loopback URL before any recovery deletion',
            'loopback_port': port, 'sequence': sequence,
            'checkpoint': checkpoint if checkpoint in checkpoints else 'other',
            'phase': stage if stage in stages else 'other',
            'phase_semantics': 'Last persisted checkpoint; an in-flight operation may differ',
            'passed_check_count': check_count, 'skipped_check_count': skip_count,
            'baseline_tab_count': tab_count, 'baseline_shortcut_count': shortcut_count,
            'layout_baseline_captured': bool(layout_captured),
            'cleanup_in_progress': bool(cleanup_in_progress),
            'formal_result_written': checkpoint == 'formal_result_written'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--physical-device', action='store_true',
                        help='Explicitly allow native UI testing on a physical device')
    parser.add_argument('--output-prefix', default='')
    parser.add_argument('--only-phone', action='store_true',
                        help='Fresh phone-only checks; exclude tabs/layout/shortcuts and inherit no checks')
    parser.add_argument('--resume-phone', action='store_true',
                        help='Historical v1.3.4-only resume; not applicable to v1.3.7 or new test prefixes')
    args = parser.parse_args()
    if args.only_phone and args.resume_phone:
        parser.error('--only-phone cannot inherit historical --resume-phone checks')
    physical_device = not args.serial.startswith('emulator-')
    if physical_device and not args.physical_device:
        raise RuntimeError('Physical-device UI testing requires --physical-device')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        raise ValueError('Output prefix must be a filename prefix')
    OUT.mkdir(parents=True, exist_ok=True)
    run = 'qa-' + hashlib.sha256(str(time.time_ns()).encode()).hexdigest()[:10]
    names = [run + '-A', run + '-B', run + '-Edited']
    state, lock = {}, threading.Lock()
    result = {'serial': args.serial, 'physical_device': physical_device,
              'scope': 'phone-only' if args.only_phone else 'full-controls',
              'whole_controls_suite': not args.only_phone, 'checks_inherited': False,
              'result': 'FAIL', 'checks': [], 'skipped': [],
              'coverage_limits': ['local fixture only; original homepage or localhost page required',
                                  'physical devices require explicit --physical-device',
                                  'phone transport uses adb forward',
                                  'tab creation/closing excluded to preserve recently-closed data']}
    base = [str(ADB), '-s', args.serial]
    reverse_added, phone_started = False, False
    original_phone_page = phone_probe = None
    forward_port = original_columns = baseline_shortcuts = baseline_tabs = original_url = None
    port, progress_sequence = None, 0
    progress_path = OUT / (args.output_prefix + 'browser-controls-progress.json')

    def progress(checkpoint):
        nonlocal progress_sequence
        progress_sequence += 1
        try:
            value = progress_snapshot(run, port, checkpoint, result.get('stage', 'started'),
                progress_sequence, len(result['checks']), len(result['skipped']),
                len(baseline_tabs[0]) if baseline_tabs is not None else None,
                len(baseline_shortcuts) if baseline_shortcuts is not None else None,
                original_columns is not None, result.get('cleanup_in_progress', False))
            temporary = progress_path.with_suffix(progress_path.suffix + '.tmp')
            temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
            temporary.replace(progress_path)
        except Exception as error:
            # Progress I/O must not change business assertions or cleanup behavior.
            result.setdefault('progress_write_error_types', []).append(type(error).__name__)

    progress('started')

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): pass

        def do_GET(self):
            if not self.path.startswith('/' + run):
                self.send_error(404)
                return
            body = ('<!doctype html><meta charset="utf-8"><meta name="viewport" '
                    'content="width=device-width,initial-scale=1"><title>Browser controls QA</title>'
                    '<style>body{margin:0;background:#123;color:white;font:24px sans-serif}'
                    'main{height:4000px;padding:30px}</style><main><h1>Browser controls QA</h1>'
                    '<p>Local remote-navigation fixture</p></main><script>'
                    'var sequence=0;function report(){var x=new XMLHttpRequest();x.open("POST","/metrics");'
                    'x.send(JSON.stringify({run:' + json.dumps(run) + ',path:location.pathname,'
                    'y:window.pageYOffset,ready:document.readyState,sequence:++sequence}));}'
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
                value = json.loads(self.rfile.read(length))
                if value.get('run') != run:
                    self.send_error(400)
                    return
                with lock:
                    state.clear()
                    state.update(value)
                self.send_response(204)
                self.end_headers()
            except (ValueError, OSError, TypeError):
                self.send_error(400)

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = server.server_address[1]
    fixture = 'http://127.0.0.1:' + str(port) + '/' + run
    threading.Thread(target=server.serve_forever, daemon=True).start()
    progress('fixture_ready')

    def adb(*parts):
        completed = subprocess.run(base + list(parts), capture_output=True, timeout=35)
        if completed.returncode:
            raise RuntimeError('ADB operation failed: ' + ' '.join(parts[:2]))
        return completed.stdout

    def key(code, count=1):
        adb('shell', 'input', 'keyevent', *([str(code)] * count))

    def ui():
        for _ in range(4):
            adb('shell', 'uiautomator', 'dump', '--compressed', '/sdcard/browser-controls-qa.xml')
            raw = adb('exec-out', 'cat', '/sdcard/browser-controls-qa.xml')
            try:
                return list(ET.fromstring(raw).iter('node'))
            except ET.ParseError:
                time.sleep(.25)
        raise AssertionError('UI hierarchy did not become readable')

    def focused(nodes=None):
        nodes = ui() if nodes is None else nodes
        def readable(node):
            return bool(node.get('text')) or node.get('class') == 'android.widget.EditText'
        choices = [n for n in nodes if n.get('focused') == 'true' and readable(n)]
        if not choices:
            choices = [n for n in nodes if n.get('selected') == 'true' and readable(n)]
        return choices[-1] if choices else None

    def wait_window():
        end = time.monotonic() + 12
        while time.monotonic() < end:
            windows = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
            current = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', windows)
            if current and 'com.lantern.tvbrowser' in current[1] and 'MainActivity' in current[1]: return
            time.sleep(.25)
        raise AssertionError('Browser did not acquire the native window')

    def choose(index, expected=None, activate=True):
        trace = {'stage': result.get('stage'), 'substage': result.get('substage'),
                 'during_cleanup': result.get('cleanup_in_progress', False),
                 'requested_index': index, 'steps': []}
        result.setdefault('native_list_focus_observations', []).append(trace)
        previous, scan_direction, stalled = None, 19 if index == 0 else 20, 0
        ready_until = time.monotonic() + 8
        for _ in range(80):
            nodes = ui()
            lists = [n for n in nodes if n.get('resource-id', '').endswith('/select_dialog_listview')]
            if len(lists) != 1:
                if not lists and time.monotonic() < ready_until:
                    time.sleep(.15)
                    continue
                raise AssertionError('Expected exactly one native dialog list')
            rows = [n for n in lists[0].iter('node') if n is not lists[0] and n.get('text')
                    and (n.get('resource-id', '').endswith('/text1') or
                         n.get('class') in ('android.widget.TextView', 'android.widget.CheckedTextView'))]
            is_tabs = any(re.fullmatch(r'标签页 · [1-8] / 8', n.get('text', '')) for n in nodes)
            def matches(row):
                text = row.get('text', '')
                if expected is not None: return text.startswith(expected)
                if is_tabs and index >= 3:
                    return bool(re.match(r'[●○] ' + str(index - 2) + r'  ', text))
                if index == 0: return text.startswith('＋ 添加快捷入口')
                raise AssertionError('Native list target requires a known label')
            targets = [n for n in rows if matches(n)]
            active = [n for n in rows if n.get('focused') == 'true']
            if not active: active = [n for n in rows if n.get('selected') == 'true']
            if len(targets) > 1 or len(active) > 1:
                raise AssertionError('Native list target or focus is ambiguous')
            node = active[0] if active else None
            label = '' if node is None else node.get('text', '')
            signature = None if node is None else (label, node.get('bounds'))
            step = {'visible_rows': len(rows), 'target_visible': bool(targets),
                    'focused_visible_index': rows.index(node) if node is not None else None,
                    'focused_class': None if node is None else node.get('class'),
                    'focused_bounds': None if node is None else node.get('bounds'),
                    'matches_target': node is not None and matches(node)}
            trace['steps'].append(step)
            if step['matches_target']: break
            if node is None:
                footer = focused(nodes)
                direction = 19 if footer is not None and footer.get('class') == 'android.widget.Button' else 20
            elif targets:
                current_box = list(map(int, re.findall(r'\d+', node.get('bounds', ''))))
                target_box = list(map(int, re.findall(r'\d+', targets[0].get('bounds', ''))))
                if len(current_box) != 4 or len(target_box) != 4:
                    raise AssertionError('Native list row bounds missing')
                direction = 20 if target_box[1] > current_box[1] else 19
            else:
                # ListView may consume one Down to scroll a partly visible row
                # before its selected child changes. A single unchanged sample
                # is not the end of the list; do not reverse into a bounce.
                stalled = stalled + 1 if signature == previous else 0
                if stalled >= 4:
                    scan_direction = 19 if scan_direction == 20 else 20
                    stalled = 0
                direction = scan_direction
            step['direction'] = direction
            previous = signature
            key(direction)
        else:
            raise AssertionError('Observed D-pad list navigation did not reach the expected item')
        if activate:
            old_title = [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]
            old_rows = [n.get('text', '') for n in rows]
            key(23)
            until = time.monotonic() + 8
            while time.monotonic() < until:
                after = ui()
                title = [n.get('text', '') for n in after if n.get('resource-id', '').endswith('/alertTitle')]
                new_lists = [n for n in after if n.get('resource-id', '').endswith('/select_dialog_listview')]
                new_rows = [n.get('text', '') for view in new_lists for n in view.iter('node')
                            if n is not view and n.get('text') and n.get('resource-id', '').endswith('/text1')]
                if title != old_title or new_rows != old_rows: break
                time.sleep(.15)
            else:
                raise AssertionError('Native list confirmation did not change the dialog')
        return label

    def dismiss_dialogs():
        for _ in range(4):
            if not any(n.get('resource-id', '').endswith('/alertTitle') for n in ui()): return
            key(4)
        raise AssertionError('Unable to leave a native dialog')

    def action(index, expected, activate=True):
        wait_window()
        for _ in range(3):
            key(82)
            nodes = ui()
            if any('浏览工具' in n.get('text', '') for n in nodes): break
        else:
            raise AssertionError('Tools menu did not open')
        if any(n.get('text') == '全部工具' for n in nodes): choose(4, '全部工具')
        return choose(index, expected, activate)

    def home():
        dismiss_dialogs()
        action(4, '返回主页')

    def activate_text(label):
        public_labels = {'管理快捷入口', '调整首页布局', '保存', '取消', '删除', '停止手机遥控', '保持开启', '返回'}
        safe_label = label if label in public_labels else '<redacted control>'
        trace = {'stage': result.get('stage'), 'substage': result.get('substage'),
                 'during_cleanup': result.get('cleanup_in_progress', False),
                 'requested_control': safe_label, 'steps': []}
        result.setdefault('native_focus_observations', []).append(trace)
        previous = None
        for _ in range(22):
            nodes = ui()
            targets = [n for n in nodes if n.get('text') == label and n.get('enabled') == 'true']
            active = focused(nodes)
            active_label = '' if active is None else active.get('text', '')
            step = {'focused_control': active_label if active_label in public_labels else '<redacted>',
                    'focused_class': None if active is None else active.get('class'),
                    'focused_bounds': None if active is None else active.get('bounds'),
                    'target_bounds': None if not targets else targets[0].get('bounds')}
            trace['steps'].append(step)
            if active is not None and active.get('text') == label:
                step['key'] = 'DPAD_CENTER'
                key(23)
                time.sleep(.2)
                return
            if not targets or active is None:
                step['key'] = 'DPAD_DOWN'
                key(20)
                continue
            target = list(map(int, re.findall(r'\d+', targets[0].get('bounds', ''))))
            box = list(map(int, re.findall(r'\d+', active.get('bounds', ''))))
            if len(target) != 4 or len(box) != 4: raise AssertionError('Native focus bounds missing')
            dx, dy = (target[0] + target[2] - box[0] - box[2]) / 2, (target[1] + target[3] - box[1] - box[3]) / 2
            signature = (active.get('text'), active.get('bounds'))
            vertical = abs(dy) > max(8, (box[3] - box[1]) / 2)
            if signature == previous: vertical = not vertical
            if active.get('class') == 'android.widget.EditText' and label == '保存':
                # This native form explicitly routes title Down -> URL and URL
                # Down -> Save. Left/Right must remain caret movement; do not
                # substitute them merely because a wide field's center is far
                # from the footer button or the dialog is scrolled.
                direction = 20
            else:
                direction = (20 if dy > 0 else 19) if vertical else (22 if dx > 0 else 21)
            step['key'] = {19: 'DPAD_UP', 20: 'DPAD_DOWN', 21: 'DPAD_LEFT', 22: 'DPAD_RIGHT'}[direction]
            previous = signature
            key(direction)
        raise AssertionError('D-pad could not reach requested native control: ' + safe_label)

    def manager():
        result['substage'] = 'shortcut manager: return home'
        home()
        result['substage'] = 'shortcut manager: focus and activate management button'
        activate_text('管理快捷入口')
        result['substage'] = 'shortcut manager: read native entries'
        title = ''
        manager_reads = []
        result.setdefault('manager_title_read_observations', []).append(manager_reads)
        for read_number in range(1, 4):
            nodes = ui()
            title = next((n.get('text', '') for n in nodes if n.get('text', '').startswith('首页快捷入口 · ')), '')
            ready = re.search(r'· (\d+) / 8', title) is not None
            manager_reads.append({'read_number': read_number, 'manager_title_present': ready,
                                  'alert_title_count': sum(n.get('resource-id', '').endswith('/alertTitle') for n in nodes)})
            if ready:
                break
            if read_number < 3:
                time.sleep(.15)
        count = re.search(r'· (\d+) / 8', title)
        if not count: raise AssertionError('Shortcut manager did not open')
        labels = [choose(0, activate=False)]
        for _ in range(int(count[1])):
            key(20)
            node = focused()
            if node is None: raise AssertionError('Shortcut list lost native focus')
            labels.append(node.get('text', ''))
        if not labels or not labels[0].startswith('＋ 添加快捷入口'): raise AssertionError('Shortcut manager structure changed')
        return labels[1:]

    def edit_field(value):
        expected_field = {
            'shortcut form: type and read back name': 0,
            'shortcut form: type and read back URL': 1,
        }.get(result.get('substage'))
        if expected_field is None:
            raise AssertionError('Paced native input only accepts owned shortcut form stages')
        if not re.fullmatch(r'[A-Za-z0-9:/._-]{1,512}', value):
            raise AssertionError('Paced native input accepts synthetic ASCII fixture values only')
        hints = ('名称（最多 48 个字符）', 'https://example.com')
        observations = result.setdefault('paced_native_entry_observations', [])
        observation = {'field': 'name' if expected_field == 0 else 'URL',
                       'input_strategy': 'fresh owned field guard per End/Del/ASCII character',
                       'expected_length': len(value), 'exact_final': False}
        observations.append(observation)
        def read_editor():
            wait_window()
            nodes = ui()
            titles = [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]
            if titles not in (['添加快捷入口'], ['编辑快捷入口']):
                raise AssertionError('Owned shortcut form title changed; no input sent')
            fields = [n for n in nodes if n.get('class') == 'android.widget.EditText'
                      and n.get('package') == 'com.lantern.tvbrowser']
            if len(fields) != 2 or [i for i, n in enumerate(fields) if n.get('focused') == 'true'] != [expected_field]:
                raise AssertionError('Owned shortcut field focus changed; no input sent')
            raw = fields[expected_field].get('text', '')
            # UIAutomator can render a hint as the empty editor's text. These
            # public placeholders cannot equal this run's generated fixture data.
            return '' if raw == hints[expected_field] else raw
        current = read_editor()
        if len(current) > 1024:
            raise AssertionError('Owned shortcut field exceeds bounded clearing limit')
        observation['initial_length'] = len(current)
        read_editor(); key(123); time.sleep(.04)
        for _ in range(len(current)+3):
            if not read_editor():
                break
            key(67); time.sleep(.04)
        if read_editor() != '':
            raise AssertionError('Owned shortcut field did not clear; no replacement submitted')
        previous = expected = ''
        waits = observation.setdefault('readback_waits', [])

        def await_value(final=False):
            sample = {'prefix_length': len(expected), 'final': final}
            waits.append(sample)
            try:
                return await_exact_native_text(read_editor, previous, expected, sample)
            except Exception:
                observation['observed_length'] = sample['observed_length']
                observation['verified_prefix_length'] = len(expected)
                raise

        for character in value:
            await_value()
            adb('shell', 'input', 'text', character)
            previous, expected = expected, expected + character
            time.sleep(.04)
        observed = await_value(final=True)
        observation['observed_length'] = len(observed)
        observation['exact_final'] = observed == value
        if observed != value:
            raise AssertionError('Native text entry read-back differs')

    def fill_shortcut(name, url):
        def require_field(index):
            fields = [n for n in ui() if n.get('class') == 'android.widget.EditText'
                      and n.get('package') == 'com.lantern.tvbrowser']
            result.setdefault('shortcut_form_focus_observations', []).append({
                'expected_field': 'name' if index == 0 else 'URL',
                'after': 'form opened' if index == 0 else 'DPAD_DOWN',
                'fields': [{'field': 'name' if i == 0 else 'URL' if i == 1 else 'unexpected',
                            'class': node.get('class'), 'bounds': node.get('bounds'),
                            'focused': node.get('focused') == 'true'}
                           for i, node in enumerate(fields)]})
            if len(fields) != 2:
                raise AssertionError('Shortcut form must expose exactly two native input fields')
            if fields[index].get('focused') != 'true':
                raise AssertionError('Shortcut form did not focus the expected ' + ('name' if index == 0 else 'URL') + ' field')

        result['substage'] = 'shortcut form: type and read back name'
        require_field(0)
        edit_field(name)
        result['substage'] = 'shortcut form: name Down to URL'
        key(20)
        require_field(1)
        result['substage'] = 'shortcut form: type and read back URL'
        edit_field(url)
        result['substage'] = 'shortcut form: URL Down to Save and confirm'
        activate_text('保存')
        result['substage'] = 'shortcut form: save dispatched'

    def shortcut_action(name, index, label):
        entries = manager()
        matches = [i for i, text in enumerate(entries) if text.split('\n')[0] == name]
        if len(matches) != 1: raise AssertionError('Generated test shortcut missing or ambiguous')
        result['substage'] = 'shortcut manager: select generated test entry'
        choose(matches[0] + 1, name)
        result['substage'] = 'shortcut manager: select test entry action'
        choose(index, label)

    def columns(value=None):
        result['substage'] = 'homepage layout: return home'
        home()
        result['substage'] = 'homepage layout: focus and activate layout button'
        activate_text('调整首页布局')
        result['substage'] = 'homepage layout: read and select native column choice'
        choices = [n for n in ui() if n.get('class') == 'android.widget.CheckedTextView']
        selected = [i + 2 for i, n in enumerate(choices) if n.get('checked') == 'true']
        if len(choices) != 3 or len(selected) != 1: raise AssertionError('Cannot read original column setting')
        current = selected[0]
        if value is None: key(4)
        else:
            # A single-choice dialog can initially focus either the checked row
            # or its footer button. Observe focus after every key instead of
            # assuming Down/Up counts start on the first list row.
            labels = ['两列', '三列', '四列']
            expected = labels[value - 2]
            trace = {'requested_columns': value, 'steps': []}
            result.setdefault('layout_choice_observations', []).append(trace)
            for _ in range(8):
                nodes = ui()
                active = focused(nodes)
                label = '' if active is None else active.get('text', '')
                row = labels.index(label) if label in labels else None
                trace['steps'].append({'focused_row': row,
                                       'focused_class': None if active is None else active.get('class'),
                                       'footer_focused': label == '返回'})
                if label == expected:
                    key(23)
                    time.sleep(.2)
                    break
                if row is not None:
                    key(20 if row < value - 2 else 19)
                else:
                    # The only text-bearing focus outside these rows is the
                    # lower footer; Up re-enters the list without activating it.
                    key(19)
            else:
                raise AssertionError('Observed D-pad focus did not reach the requested column choice')
        return current

    def tabs():
        dismiss_dialogs()
        action(17, '标签页管理')
        title = next((n.get('text', '') for n in ui() if n.get('text', '').startswith('标签页 · ')), '')
        count = re.search(r'· (\d+) / 8', title)
        if not count: raise AssertionError('Tab manager did not open')
        labels = [choose(3, activate=False)]
        for _ in range(int(count[1]) - 1):
            key(20)
            node = focused()
            if node is None: raise AssertionError('Tab list lost native focus')
            labels.append(node.get('text', ''))
        selected = [i for i, label in enumerate(labels) if label.startswith('● ')]
        if len(selected) != 1: raise AssertionError('Cannot read selected native tab')
        return labels, selected[0]

    def passed(label):
        result['checks'].append(label)
        progress('business_pass')
        print('PASS: ' + label, flush=True)

    def await_page(path, predicate=lambda s: True):
        end = time.monotonic() + 12
        while time.monotonic() < end:
            with lock: snapshot = state.copy()
            if snapshot.get('path') == path and snapshot.get('ready') == 'complete' and predicate(snapshot): return snapshot
            time.sleep(.12)
        raise AssertionError('Local fixture navigation/scroll state did not arrive')

    def phone_checks():
        nonlocal phone_started, forward_port, phone_probe
        result['substage'] = 'phone controls: open native settings entry'
        dismiss_dialogs()
        label = action(25, '手机遥控', activate=False)
        if '已开启' in label:
            key(4)
            result['skipped'].append('existing phone session preserved; pairing/actions/stop skipped')
            result['existing_phone_session_preserved'] = True
            if args.only_phone:
                raise AssertionError('Existing phone session preserved; phone-only coverage not run')
            return
        key(23)
        phone_started = True
        result['created_phone_session'] = True
        result['substage'] = 'phone controls: read created session and create owned forward'
        text = '\n'.join(n.get('text', '') for n in ui())
        address = re.search(r'http://(?:\d{1,3}\.){3}\d{1,3}:\d+/', text)
        pairing = re.search(r'一次性配对码：\s*(\d{8})', text)
        if not address or not pairing: raise AssertionError('Fresh phone session address/code unavailable')
        parsed = urlsplit(address[0])
        authority, origin = parsed.netloc, parsed.scheme + '://' + parsed.netloc
        forward_port = int(adb('forward', 'tcp:0', 'tcp:' + str(parsed.port)).strip())

        def request(path, data=None, token=None):
            connection = http.client.HTTPConnection('127.0.0.1', forward_port, timeout=5)
            headers, body = {'Host': authority}, None
            if data is not None:
                body = urlencode(data).encode('utf-8')
                headers.update({'Origin': origin, 'Content-Type': 'application/x-www-form-urlencoded'})
            if token: headers['Authorization'] = 'Bearer ' + token
            try:
                connection.request('GET' if data is None else 'POST', path, body, headers)
                response = connection.getresponse()
                return response.status, response.read(100000)
            finally:
                connection.close()

        phone_probe = lambda: request('/')
        result['substage'] = 'phone controls: HTML unauthenticated guard and pairing'
        status, page = request('/')
        if status != 200 or b'name=\'viewport\'' not in page or b'data-action=' not in page: raise AssertionError('Phone HTML did not load')
        status, _ = request('/action', {'action': 'pagedown', 'value': ''})
        if status != 401: raise AssertionError('Unpaired phone action was not rejected')
        status, payload = request('/pair', {'code': pairing[1]})
        if status != 200: raise AssertionError('Actual native-session pairing failed')
        token = json.loads(payload).get('token')
        if not isinstance(token, str) or not re.fullmatch(r'[a-f0-9]{64}', token): raise AssertionError('Pairing returned no valid session token')
        passed('fresh phone HTML loads, rejects unauthenticated action and pairs with the native session')

        def send(name, value=''):
            status, _ = request('/action', {'action': name, 'value': value}, token)
            if status != 200: raise AssertionError('Paired phone command rejected: ' + name)

        result['substage'] = 'phone controls: address and page-down telemetry'
        send('address', fixture + '-phone')
        await_page('/' + run + '-phone')
        send('pagedown')
        await_page('/' + run + '-phone', lambda s: s.get('y', 0) > 100)
        passed('paired phone address opens the fixture and Page Down actually scrolls it')
        result['substage'] = 'phone controls: foreground native Menu and Back'
        send('menu')
        if not any('浏览工具' in n.get('text', '') for n in ui()): raise AssertionError('Phone Menu did not open native tools')
        send('back')
        if any('浏览工具' in n.get('text', '') for n in ui()): raise AssertionError('Phone Back did not close native tools')
        passed('paired phone Menu/Back reach the foreground native dialog')
        result['substage'] = 'phone controls: focused native address text'
        action(0, '输入网址 / 搜索')
        send('text', fixture + '-text')
        node = focused()
        if node is None or node.get('class') != 'android.widget.EditText' or node.get('text') != fixture + '-text': raise AssertionError('Phone text did not update the native address editor')
        send('back')
        passed('paired phone text targets the focused native editor')
        result['substage'] = 'phone controls: stop created session and verify closed listener'
        stop_owned_phone()
        passed('stopping the created phone session closes its listener')

    def stop_owned_phone():
        nonlocal phone_started
        if not phone_started:
            return
        if not result.get('created_phone_native_disabled_confirmed'):
            dismiss_dialogs()
            action(25, '手机遥控设置')
            activate_text('停止手机遥控')
            label = action(25, '手机遥控', activate=False)
            key(4)
            if '已开启' in label:
                raise AssertionError('Created phone session still enabled after cleanup')
            result['created_phone_native_disabled_confirmed'] = True
        if phone_probe is not None:
            try:
                phone_probe()
            except (OSError, http.client.HTTPException) as error:
                expected_close = (ConnectionRefusedError, ConnectionResetError,
                                  ConnectionAbortedError, BrokenPipeError, http.client.RemoteDisconnected)
                if args.only_phone and not isinstance(error, expected_close):
                    raise AssertionError('Phone-only listener closure transport was not confirmed') from None
                result['created_phone_listener_closed_confirmed'] = True
            else:
                raise AssertionError('Stopped phone session still serves requests')
        phone_started = False
        result['created_phone_session_stopped'] = True

    try:
        adb('reverse', 'tcp:' + str(port), 'tcp:' + str(port))
        reverse_added = True
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity')
        wait_window()
        initial_nodes = ui()
        if args.only_phone:
            original_phone_page = phone_initial_page(initial_nodes)
            original_url = original_phone_page['url']
            result['initial_native_page_restored'] = False
            result['initial_surface'] = 'localhost-address' if original_url else 'homepage'
            result['coverage_limits'].append('phone-only scope; no tabs/layout/shortcut checks inherited; original scroll/history not restored')
        else:
            addresses = [n.get('text', '') for n in initial_nodes if n.get('text', '').startswith(('http://', 'https://'))]
            if len(addresses) == 1:
                if urlsplit(addresses[0]).hostname not in ('127.0.0.1', 'localhost'):
                    raise AssertionError('Start this isolated test on the homepage or a local fixture; current page was not changed')
                original_url = addresses[0]
        crash_before = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')
        if args.only_phone:
            result['skipped'].extend(['tab manager/switching excluded by --only-phone',
                                      'homepage layout excluded by --only-phone',
                                      'shortcut CRUD/order excluded by --only-phone; no previous checks inherited'])
        elif args.resume_phone:
            previous_path = OUT / (args.output_prefix + 'browser-controls-result.json')
            prior = json.loads(previous_path.read_text(encoding='utf-8'))
            required = [
                'native tab manager has a readable current selection and bounded tab count',
                'homepage columns change through native D-pad dialogs and restore their original setting',
                'two QA homepage shortcuts add and read back through native UI',
                'shortcut name and URL edit saves and reads back',
                'shortcut move-up/down changes visible order and returns it',
                'edited shortcut opens its actual local target',
                'generated shortcuts delete and original labels/order remain identical']
            if (prior.get('result') != 'FAIL' or prior.get('checks') != required
                    or prior.get('failure_stage') != 'phone controls'
                    or prior.get('error') != 'Observed D-pad list navigation did not reach the expected item'
                    or prior.get('cleanup_errors') or not prior.get('original_layout_restored')
                    or not prior.get('original_tab_selection_restored')
                    or previous_path.stat().st_mtime <= (ROOT / 'dist/Z7X-Browser-v1.3.4.apk').stat().st_mtime):
                raise AssertionError('Prior controls report is not a safely resumable phone-menu interruption')
            apk_path = adb('shell', 'pm', 'path', 'com.lantern.tvbrowser').decode().strip().split('package:')[-1]
            installed = hashlib.sha256(adb('exec-out', 'cat', apk_path)).hexdigest()
            candidate = hashlib.sha256((ROOT / 'dist/Z7X-Browser-v1.3.4.apk').read_bytes()).hexdigest()
            if installed != candidate or candidate != '57b5e0e712a1cf7797e6df8b92893e69eae55167fd8d1751f2af3b7682a8b8bb':
                raise AssertionError('Resume requires the unchanged, installed candidate')
            archive = previous_path.with_name(args.output_prefix + 'browser-controls-before-phone-scroll-fix.json')
            if archive.exists(): raise AssertionError('Do not overwrite the original interruption report')
            archive.write_text(json.dumps(prior, ensure_ascii=False, indent=2), encoding='utf-8')
            result['checks'] = list(required)
            result['checks_inherited'] = True
            result['skipped'] = list(prior.get('skipped', []))
            result['installed_sha256'] = installed
            result['resumed_from'] = {'report': archive.name, 'prior_checks': len(required),
                                      'prior_cleanup_verified': True,
                                      'scope': 'homepage checks retained; affected phone checks rerun on identical APK'}
        else:
            result['stage'] = 'read original tabs'
            baseline_tabs = tabs()
            result['original_tab_count'] = len(baseline_tabs[0])
            progress('baseline_tabs')
            passed('native tab manager has a readable current selection and bounded tab count')
            if len(baseline_tabs[0]) > 1 and all(
                    '新标签页' in label or label.split('\n')[-1] in ('127.0.0.1', 'localhost')
                    for label in baseline_tabs[0]):
                other = (baseline_tabs[1] + 1) % len(baseline_tabs[0])
                choose(other + 3)
                labels, selected = tabs()
                if len(labels) != len(baseline_tabs[0]) or selected != other: raise AssertionError('Existing tab switch differs')
                choose(baseline_tabs[1] + 3)
                labels, selected = tabs()
                if len(labels) != len(baseline_tabs[0]) or selected != baseline_tabs[1]: raise AssertionError('Original tab selection not restored')
                passed('existing tabs switch and return to the original selection without closing tabs')
            else: result['skipped'].append('existing-tab switching skipped: one tab or a non-fixture tab; user pages preserved')
            key(4)
            result['stage'] = 'read original shortcuts'
            baseline_shortcuts = manager()
            progress('baseline_shortcuts')
            if any(e.split('\n')[0] in names for e in baseline_shortcuts): raise AssertionError('Generated shortcut names collide')
            key(4)
            result['stage'] = 'read original layout'
            original_columns = columns()
            progress('baseline_layout')
            alternative = 2 if original_columns != 2 else 4
            result['stage'] = 'change layout'
            columns(alternative)
            result['stage'] = 'verify changed layout'
            if columns() != alternative: raise AssertionError('Column setting update not read back')
            result['stage'] = 'restore layout'
            columns(original_columns)
            if columns() != original_columns: raise AssertionError('Original column setting not restored')
            passed('homepage columns change through native D-pad dialogs and restore their original setting')
            if len(baseline_shortcuts) <= 6:
                result['stage'] = 'add QA shortcuts'
                for index in range(2):
                    manager()
                    result['substage'] = 'shortcut manager: select Add'
                    choose(0, '＋ 添加快捷入口')
                    fill_shortcut(names[index], fixture + '-' + str(index))
                    entries = manager()
                    if len(entries) != len(baseline_shortcuts) + index + 1 or entries[-1].split('\n')[0] != names[index]: raise AssertionError('Added shortcut not read back')
                    key(4)
                passed('two QA homepage shortcuts add and read back through native UI')
                result['stage'] = 'edit QA shortcut'
                shortcut_action(names[0], 1, '编辑')
                fill_shortcut(names[2], fixture + '-edited')
                entries = manager()
                if entries[-2].split('\n')[0] != names[2] or any(e.split('\n')[0] == names[0] for e in entries): raise AssertionError('Shortcut edit did not replace its old name')
                key(4)
                passed('shortcut name and URL edit saves and reads back')
                result['stage'] = 'reorder QA shortcuts'
                shortcut_action(names[1], 2, '上移')
                entries = manager()
                if [e.split('\n')[0] for e in entries[-2:]] != [names[1], names[2]]: raise AssertionError('Shortcut move-up order differs')
                key(4)
                shortcut_action(names[1], 3, '下移')
                entries = manager()
                if [e.split('\n')[0] for e in entries[-2:]] != [names[2], names[1]]: raise AssertionError('Shortcut move-down order differs')
                key(4)
                passed('shortcut move-up/down changes visible order and returns it')
                result['stage'] = 'open QA shortcut'
                shortcut_action(names[2], 0, '打开')
                await_page('/' + run + '-edited')
                passed('edited shortcut opens its actual local target')
            else: result['skipped'].append('fewer than two free shortcut slots; CRUD skipped without deleting user entries')
        result['stage'] = 'phone controls'
        phone_checks()
        result['substage'] = 'phone controls: compare browser crash records'
        crash_after = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')
        result['new_crash_records'] = crash_after - crash_before
        if crash_after > crash_before: raise AssertionError('New browser crash during controls tests')
        passed('no new browser crash record during native controls checks')
        result['stage'] = 'main assertions complete; verifying cleanup'
        result['result'] = 'PASS'
    except Exception as error:
        result['failure_stage'] = result.get('stage')
        result['failure_substage'] = result.get('substage')
        result['error'] = str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__
        progress('assertions_failed')
    finally:
        result['cleanup_in_progress'] = True
        progress('cleanup_started')
        cleanup_errors = []
        phone_cleanup = result.setdefault('phone_only_cleanup_steps', []) if args.only_phone else None
        if phone_started:
            try:
                stop_owned_phone()
            except Exception: cleanup_errors.append('stop only the phone session created by this run')
        if phone_cleanup is not None:
            phone_cleanup.append({'step': 'created phone session',
                                  'status': ('PASS' if result.get('created_phone_session_stopped') else 'FAIL')
                                  if result.get('created_phone_session') else 'NOT_CREATED'})
        if baseline_shortcuts is not None:
            try:
                entries = manager()
                for name in names:
                    if any(e.split('\n')[0] == name for e in entries):
                        key(4)
                        shortcut_action(name, 4, '删除')
                        activate_text('删除')
                        entries = manager()
                if entries != baseline_shortcuts: raise AssertionError('Shortcut baseline differs')
                key(4)
                passed('generated shortcuts delete and original labels/order remain identical')
            except Exception: cleanup_errors.append('remove generated shortcuts and verify original order')
        if original_columns is not None:
            try:
                columns(original_columns)
                if columns() != original_columns: raise AssertionError('Layout baseline differs')
                result['original_layout_restored'] = True
            except Exception: cleanup_errors.append('restore original homepage layout')
        if baseline_tabs is not None:
            try:
                labels, selected = tabs()
                if len(labels) != len(baseline_tabs[0]): raise AssertionError('Tab count baseline differs')
                if selected != baseline_tabs[1]: choose(baseline_tabs[1] + 3)
                else: key(4)
                result['original_tab_selection_restored'] = True
            except Exception: cleanup_errors.append('restore original tab selection')
        if args.only_phone and original_phone_page is not None:
            try:
                dismiss_dialogs()
                if original_url:
                    adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity', '-a', 'android.intent.action.VIEW', '-d', original_url)
                    wait_window()
                else:
                    home()
                observations = result.setdefault('initial_native_page_restore_observations', [])
                await_phone_initial_page(ui, original_phone_page, observations)
                result['initial_native_page_restored'] = True
                phone_cleanup.append({'step': 'initial native page', 'status': 'PASS'})
            except Exception:
                cleanup_errors.append('restore and confirm initial native phone-only page')
                phone_cleanup.append({'step': 'initial native page', 'status': 'FAIL'})
        elif original_url:
            try:
                dismiss_dialogs()
                adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity', '-a', 'android.intent.action.VIEW', '-d', original_url)
                wait_window()
                result['initial_address_reopened'] = True
            except Exception: cleanup_errors.append('reopen initial address')
        for label, fn in [
            ('remove adb forward', lambda: adb('forward', '--remove', 'tcp:' + str(forward_port)) if forward_port else None),
            ('remove adb reverse', lambda: adb('reverse', '--remove', 'tcp:' + str(port)) if reverse_added else None),
            ('remove UI dump', lambda: adb('shell', 'rm', '-f', '/sdcard/browser-controls-qa.xml')),
            ('stop local fixture', server.shutdown), ('close local fixture', server.server_close)]:
            try:
                fn()
                if phone_cleanup is not None:
                    owned = (forward_port is not None if label == 'remove adb forward' else
                             reverse_added if label == 'remove adb reverse' else True)
                    phone_cleanup.append({'step': label, 'status': 'PASS' if owned else 'NOT_CREATED'})
            except Exception:
                cleanup_errors.append(label)
                if phone_cleanup is not None:
                    phone_cleanup.append({'step': label, 'status': 'FAIL'})
        if cleanup_errors:
            result['cleanup_errors'] = cleanup_errors
            result['result'] = 'FAIL'
        result['cleanup_in_progress'] = False
        (OUT / (args.output_prefix + 'browser-controls-result.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        progress('formal_result_written')
        print(json.dumps({'result': result['result'], 'checks': len(result['checks']), 'skipped': result['skipped'], 'cleanup_errors': cleanup_errors}, ensure_ascii=False), flush=True)
    if result['result'] != 'PASS': raise SystemExit(1)


if __name__ == '__main__':
    main()
