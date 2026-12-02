#!/usr/bin/env python3
"""Emulator-only localhost find/HttpOnly-session checks; no user-data reset.

--host-self-test never invokes ADB. Device runs require the browser already
foreground on its homepage or localhost, without a dialog. No clipboard,
preference writes, public pages or real account credentials. Current-tab history
changes; the original homepage/local address is reopened, not its scroll/history.
--disposable-fixture-history is required because normal navigation adds entries
to the browser's capped recent-history collection; use only disposable QA data.
Downloads and bookmark SAF import/export are explicit skips: no isolated document
provider or reversible file/history/bookmark recovery exists in this script.
"""
import argparse
from http.cookies import SimpleCookie
import http.cookiejar
import http.server
import json
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = 'com.lantern.tvbrowser'
OUT = ROOT / 'build/device-checks'
FIND = '在网页中查找'
NAVIGATION_LIMIT = 20
STALLED_FOCUS_LIMIT = 3
SAFE_CONTROL_KINDS = frozenset(('Button', 'EditText', 'TextView', 'ListView',
    'CheckedTextView', 'LinearLayout', 'FrameLayout', 'RelativeLayout',
    'ScrollView', 'ImageView', 'ImageButton', 'View', 'ViewGroup', 'WebView'))


def native_nodes(tree):
    result = []

    def walk(node, web=False):
        web = web or node.get('class', '').endswith('WebView')
        if node.tag == 'node' and not web:
            result.append(node)
        for child in node:
            walk(child, web)
    walk(tree)
    return result


def titles(nodes):
    return [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]


def wait_owned_dialog_transition(read_ui, previous_title, expected_title):
    """Observe a known dialog handoff without sending any navigation events."""
    until = time.monotonic() + 8
    while time.monotonic() < until:
        nodes = read_ui()
        observed = titles(nodes)
        if observed == [expected_title]:
            return nodes
        if observed and observed != ([previous_title] if previous_title else []):
            raise AssertionError('Unexpected native dialog during owned transition; left untouched')
        time.sleep(.15)
    raise AssertionError('Expected owned dialog did not attach before bounded timeout')


def find_status(nodes):
    if titles(nodes) != [FIND]:
        return None
    values = [n.get('text', '') for n in nodes if
              re.fullmatch(r'[1-9][0-9]* / [1-9][0-9]*', n.get('text', ''))
              or n.get('text') == '没有匹配']
    return values[0] if len(values) == 1 else None


def focused_native(nodes):
    # An empty focused EditText is still the active control. Filtering by text
    # would hide it and send navigation keys from a fabricated focus state.
    active = [n for n in nodes if n.get('focused') == 'true']
    containers = ('android.widget.ListView', 'android.widget.LinearLayout',
                  'android.widget.FrameLayout', 'android.widget.ScrollView',
                  'android.widget.RelativeLayout', 'android.view.ViewGroup')
    controls = [n for n in active if n.get('class') not in containers]
    selected = [n for n in nodes if n.get('selected') == 'true' and n.get('class') not in containers]
    observed = controls or selected or active
    return observed[-1] if observed else None


def safe_focus_summary(nodes):
    """Only allowlisted control types and structural indices, never node text."""
    def kind(node):
        name = node.get('class', '').rsplit('.', 1)[-1]
        return name if name in SAFE_CONTROL_KINDS else 'Other'

    present = {id(n) for n in nodes}
    parents = {}
    for parent in nodes:
        for index, child in enumerate(parent):
            if id(child) in present:
                parents[id(child)] = (parent, index)
    active = focused_native(nodes)
    path, current, visited = [], active, set()
    while current is not None and id(current) not in visited:
        visited.add(id(current))
        parent, index = parents.get(id(current), (None, 0))
        path.append(kind(current) + '[' + str(index) + ']')
        current = parent
    counts = {}
    for node in nodes:
        name = kind(node)
        counts[name] = counts.get(name, 0) + 1
    return {'focused_kind': kind(active) if active is not None else None,
            'focus_path': list(reversed(path)), 'control_kinds': counts}


def navigation_direction(active, target):
    """Choose a D-pad direction from actual observed bounds, without tapping."""
    a = list(map(int, re.findall(r'\d+', active.get('bounds', ''))))
    b = list(map(int, re.findall(r'\d+', target.get('bounds', ''))))
    if len(a) != 4 or len(b) != 4:
        raise AssertionError('Native bounds unavailable')
    dx, dy = b[0] + b[2] - a[0] - a[2], b[1] + b[3] - a[1] - a[3]
    return (20 if dy > 0 else 19) if abs(dy) > 10 else (22 if dx > 0 else 21)


def initial_page_observation(nodes, original_url):
    """Return only structural restoration evidence, never addresses or text."""
    addresses = [n.get('text', '') for n in nodes
                 if re.match(r'https?://', n.get('text', ''), re.I)]
    markers = ('管理快捷入口', '调整首页布局')
    homepage_matches = sum(any(n.get('text') == label for n in nodes) for label in markers)
    dialogs = len(titles(nodes))
    exact_matches = sum(value == original_url for value in addresses) if original_url else 0
    matched = (addresses == [original_url] if original_url else homepage_matches == len(markers))
    return {'matched': not dialogs and matched, 'native_dialog_count': dialogs,
            'native_address_count': len(addresses), 'exact_address_matches': exact_matches,
            'homepage_marker_matches': homepage_matches}


def await_initial_page(read_ui, original_url, observations, timeout=15,
                       monotonic=time.monotonic, sleep=time.sleep):
    """Require two consecutive exact native read-backs within a bounded wait."""
    started, consecutive, attempt = monotonic(), 0, 0
    while True:
        attempt += 1
        observation = initial_page_observation(read_ui(), original_url)
        consecutive = consecutive + 1 if observation['matched'] else 0
        observations.append({'attempt': attempt, **observation,
                             'consecutive_matches': consecutive})
        # Keep diagnostics bounded even if UI reads are unusually fast.
        if len(observations) > 32:
            del observations[:-32]
        remaining = timeout - (monotonic() - started)
        if consecutive >= 2 and remaining >= 0:
            return
        if remaining <= 0:
            raise AssertionError('Initial page exact read-back timed out')
        sleep(min(.15, remaining))


def cleanup_step(result, errors, step, operation):
    """Record each cleanup result without exposing arbitrary exception text."""
    detail = {'step': step}
    try:
        operation()
    except Exception as error:
        reasons = {
            'Initial page exact read-back timed out': 'initial_page_exact_readback_timeout',
            'Unexpected dialog left untouched': 'unexpected_dialog_preserved',
            'Owned tools dialog remained after one Back; left untouched': 'owned_tools_dialog_still_open',
            'Owned find dialog remained after two bounded Back events': 'owned_find_dialog_still_open',
            'Owned page did not report expected session/navigation state': 'owned_cookie_probe_timeout',
            'ADB operation failed; private output omitted': 'adb_nonzero',
        }
        detail.update(status='FAIL', error_type=type(error).__name__,
                      failure_reason=reasons.get(str(error), 'operation_exception'))
        result.setdefault('cleanup_steps', []).append(detail)
        errors.append(step)
        return False
    detail['status'] = 'PASS'
    result.setdefault('cleanup_steps', []).append(detail)
    return True


class Fixture:
    def __init__(self):
        self.run = 'qa-common-' + secrets.token_hex(8)
        self.prefix = '/' + self.run + '/'
        self.cookie_name = 'qa_session_' + secrets.token_hex(8)
        self.cookie_value = secrets.token_hex(24)
        self.query = 'FindToken' + secrets.token_hex(6)
        self.missing = 'MissingToken' + secrets.token_hex(6)
        self.lock = threading.Lock()
        self.metrics, self.requests = {}, {}
        fixture = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                if not self.path.startswith(fixture.prefix):
                    self.send_error(404)
                    return
                page = self.path[len(fixture.prefix):]
                if page not in ('start', 'login', 'account', 'second', 'logout', 'probe'):
                    self.send_error(404)
                    return
                cookies = SimpleCookie()
                try:
                    cookies.load(self.headers.get('Cookie', ''))
                    authenticated = (fixture.cookie_name in cookies and
                                     cookies[fixture.cookie_name].value == fixture.cookie_value)
                except Exception:
                    authenticated = False
                with fixture.lock:
                    fixture.requests[page] = fixture.requests.get(page, 0) + 1
                    sequence = fixture.requests[page]
                if page in ('login', 'logout'):
                    self.send_response(303)
                    value = fixture.cookie_value if page == 'login' else ''
                    age = '3600' if page == 'login' else '0'
                    self.send_header('Set-Cookie', fixture.cookie_name + '=' + value +
                                     '; Path=' + fixture.prefix + '; Max-Age=' + age +
                                     '; HttpOnly; SameSite=Lax')
                    self.send_header('Location', fixture.prefix + ('account' if page == 'login' else 'probe'))
                    self.send_header('Content-Length', '0')
                    self.send_header('Cache-Control', 'no-store')
                    self.end_headers()
                    return
                payload = {'run': fixture.run, 'page': page, 'authenticated': authenticated, 'visit': sequence}
                body = ('<!doctype html><meta charset=utf-8><title>Common features QA</title>'
                        '<style>body{font:24px sans-serif;background:#152233;color:white}'
                        'p{margin:60px 20px}</style><h1>Owned find/session fixture</h1>' +
                        ''.join('<p>' + fixture.query + '</p>' for _ in range(3)) +
                        '<script>var p=' + json.dumps(payload) + ';'
                        'function report(){p.ready=document.readyState;'
                        'var x=new XMLHttpRequest();x.open("POST",' +
                        json.dumps(fixture.prefix + 'metrics') + ');x.send(JSON.stringify(p));}'
                        'setInterval(report,200);report();</script>').encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if self.path != fixture.prefix + 'metrics' or not 0 < length <= 1024:
                        raise ValueError()
                    value = json.loads(self.rfile.read(length))
                    if (value.get('run') != fixture.run or value.get('page') not in
                            ('start', 'account', 'second', 'probe')
                            or type(value.get('authenticated')) is not bool
                            or type(value.get('visit')) is not int
                            or value.get('ready') not in ('loading', 'interactive', 'complete')):
                        raise ValueError()
                    with fixture.lock:
                        fixture.metrics[value['page']] = value
                    self.send_response(204)
                    self.end_headers()
                except (ValueError, TypeError, OSError):
                    self.send_error(400)

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.port = self.server.server_port
        self.origin = 'http://127.0.0.1:' + str(self.port)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={'poll_interval': .1}, daemon=True)
        self.thread.start()

    def url(self, page):
        return self.origin + self.prefix + page

    def snapshot(self, page):
        with self.lock:
            return dict(self.metrics.get(page, {}))

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


def host_self_test():
    fixture = Fixture()
    try:
        jar = http.cookiejar.CookieJar()
        unrelated_name = 'qa_unrelated_' + fixture.run
        jar.set_cookie(http.cookiejar.Cookie(0, unrelated_name, 'retained', None,
            False, '127.0.0.1', False, False, fixture.prefix, True, False, None,
            True, None, None, {}, False))
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                             urllib.request.HTTPCookieProcessor(jar))

        def read(page):
            with client.open(fixture.url(page), timeout=5) as response:
                body = response.read().decode('utf-8')
                assert fixture.query in body
                assert not response.geturl().endswith(('/login', '/logout'))
                payload = json.loads(body.split('<script>var p=', 1)[1].split(';function report()', 1)[0])
                return payload, body

        assert read('start')[0]['authenticated'] is False
        payload, body = read('login')
        assert payload['page'] == 'account' and payload['authenticated'] is True
        assert body.count('<p>' + fixture.query + '</p>') == 3
        own = [c for c in jar if c.name == fixture.cookie_name]
        assert len(own) == 1 and own[0].path == fixture.prefix and own[0].has_nonstandard_attr('HttpOnly')
        assert read('second')[0]['authenticated'] is True
        assert read('second')[0]['visit'] >= 2
        assert read('logout')[0]['authenticated'] is False
        assert not any(c.name == fixture.cookie_name for c in jar)
        assert any(c.name == unrelated_name and c.value == 'retained' for c in jar)
        try:
            client.open(fixture.origin + '/outside-owned-prefix', timeout=5)
        except urllib.error.HTTPError as error:
            assert error.code == 404
        else:
            raise AssertionError('Fixture served an unowned path')
        panel = ET.fromstring('<hierarchy><node class="android.widget.TextView" '
                             'resource-id="android:id/alertTitle" text="在网页中查找"/>'
                             '<node class="android.widget.TextView" text="1 / 3"/>'
                             '<node class="android.webkit.WebView"><node text="9 / 9"/></node></hierarchy>')
        assert find_status(native_nodes(panel)) == '1 / 3'
        panel[0].set('text', 'unexpected dialog')
        assert find_status(native_nodes(panel)) is None
        sensitive = 'owned-test-value-not-for-diagnostics'
        controls = ET.fromstring('<hierarchy><node class="android.widget.LinearLayout">'
            '<node class="android.widget.EditText" focused="true" text="" bounds="[0,0][200,40]"/>'
            '<node class="android.widget.Button" text="owned" bounds="[0,80][200,120]"/>'
            '<node class="android.widget.ListView" focused="false">'
            '<node class="android.widget.TextView" selected="true" text="owned row"/>'
            '</node></node></hierarchy>')
        nodes = native_nodes(controls)
        editor, button, listing = controls[0][0], controls[0][1], controls[0][2]
        assert focused_native(nodes) is editor  # Empty editor beats selected list row.
        assert navigation_direction(editor, button) == 20
        assert navigation_direction(button, editor) == 19
        editor.set('text', sensitive)
        editor.set('resource-id', 'private.example/' + sensitive)
        editor.set('content-desc', sensitive)
        summary = safe_focus_summary(nodes)
        assert summary['focused_kind'] == 'EditText'
        assert summary['focus_path'] == ['LinearLayout[0]', 'EditText[0]']
        assert sensitive not in json.dumps(summary)
        editor.set('focused', 'false')
        listing.set('focused', 'true')
        assert focused_native(nodes) is listing[0]  # Selected row beats focused ListView container.
        listing[0].set('class', 'unknown.' + sensitive)
        summary = safe_focus_summary(nodes)
        assert summary['focused_kind'] == 'Other' and sensitive not in json.dumps(summary)
        assert NAVIGATION_LIMIT == 20 and STALLED_FOCUS_LIMIT == 3

        def restore_nodes(*texts, dialog=None):
            values = [ET.Element('node', {'class': 'android.widget.TextView', 'text': text})
                      for text in texts]
            if dialog:
                values.append(ET.Element('node', {'resource-id': 'android:id/alertTitle',
                                                  'text': dialog}))
            return values

        original = 'http://127.0.0.1:43123/' + sensitive
        correct, wrong = restore_nodes(original), restore_nodes(original + '/different')
        clock, observations = [0.], []

        def tick(delay):
            clock[0] += delay

        sequence = iter([wrong, correct, wrong, correct, correct])
        await_initial_page(lambda: next(sequence), original, observations,
                           monotonic=lambda: clock[0], sleep=tick)
        assert len(observations) == 5 and observations[-1]['consecutive_matches'] == 2
        assert sensitive not in json.dumps(observations)
        for rejected in (wrong, restore_nodes(original, original),
                         restore_nodes(original, dialog='unexpected'), []):
            clock[0] = 0.; failed_observations = []
            try:
                await_initial_page(lambda: rejected, original, failed_observations, timeout=.3,
                                   monotonic=lambda: clock[0], sleep=tick)
            except AssertionError as error:
                assert str(error) == 'Initial page exact read-back timed out'
            else:
                raise AssertionError('Inexact or blocked restoration incorrectly passed')
            assert not failed_observations[-1]['matched']
        assert initial_page_observation(restore_nodes('管理快捷入口', '调整首页布局'), None)['matched']
        assert not initial_page_observation(restore_nodes('管理快捷入口'), None)['matched']
        assert not initial_page_observation(restore_nodes('管理快捷入口', '调整首页布局',
                                                          dialog='unexpected'), None)['matched']
        clock[0] = 0.

        def late_read():
            clock[0] += .2
            return correct

        try:
            await_initial_page(late_read, original, [], timeout=.3,
                               monotonic=lambda: clock[0], sleep=tick)
        except AssertionError:
            pass
        else:
            raise AssertionError('Read-back after deadline incorrectly passed')
        cleanup_result, cleanup_errors = {}, []

        def failed_cleanup():
            raise AssertionError('Initial page exact read-back timed out')

        assert not cleanup_step(cleanup_result, cleanup_errors, 'reopen_initial_page', failed_cleanup)
        assert cleanup_result['cleanup_steps'][0]['failure_reason'] == 'initial_page_exact_readback_timeout'
        assert cleanup_errors == ['reopen_initial_page']
        assert cleanup_step(cleanup_result, cleanup_errors, 'remove_owned_reverse', lambda: None)

        def private_failure():
            raise RuntimeError(sensitive)

        assert not cleanup_step(cleanup_result, cleanup_errors, 'private_failure', private_failure)
        assert sensitive not in json.dumps(cleanup_result)
        return ['host fixture sets scoped HttpOnly cookie, retains it across pages and expires only its own cookie',
                'owned paths, no-store responses, redirects and exactly three DOM find matches',
                'native status parser excludes DOM text and rejects unexpected dialogs',
                'empty editor and selected-list focus, observed directional geometry, bounded navigation constants',
                'diagnostics contain only allowlisted control types and structural focus paths, excluding values and attributes',
                'restoration waits for two consecutive exact native addresses and resets after a mismatch',
                'inexact, duplicate, missing or dialog-blocked addresses and incomplete homepage markers fail closed',
                'restoration timeout and late success remain failures with bounded value-free observations',
                'cleanup records step-specific failures, successful independent steps and sanitized exception categories']
    finally:
        fixture.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', help='Actual emulator serial; no physical-device override')
    parser.add_argument('--host-self-test', action='store_true', help='No ADB calls')
    parser.add_argument('--disposable-fixture-history', action='store_true',
                        help='Acknowledge QA navigation changes capped browser recent-history data')
    parser.add_argument('--output-prefix', default='')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        parser.error('Unsafe output prefix')
    if not args.host_self_test and not re.fullmatch(r'emulator-[0-9]+', args.serial or ''):
        parser.error('Explicit emulator serial required')
    if not args.host_self_test and not args.disposable_fixture_history:
        parser.error('--disposable-fixture-history required; use only disposable QA app/history data')
    if args.host_self_test:
        print(json.dumps({'result': 'PASS', 'host_only': True, 'checks': host_self_test()}, ensure_ascii=False))
        return
    result = {'result': 'FAIL', 'checks': [], 'serial': args.serial, 'skipped': [
        'download save/completion: no isolated SAF provider; avoid file overwrites or capped-history truncation',
        'bookmark SAF export/import: no isolated destination/source; avoid overwriting files or merging user bookmarks',
        'real website/Google login and process-restart persistence: outside owned synthetic session scope'],
        'coverage_limits': ['localhost HTTP synthetic session, not real account/HTTPS cookie acceptance',
                            'current tab history changes; reopen original page, not its scroll/history',
                            'normal navigation adds to capped recent-history collection; explicitly disposable QA history required',
                            'no screenshots, clipboard, public URLs or global data clearing']}
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial]
    dump = '/sdcard/qa-common-' + secrets.token_hex(8) + '.xml'
    fixture = None
    reverse = cookie_possible = navigation_started = verified = False
    original_url = None

    def adb(*parts):
        done = subprocess.run(base + list(parts), capture_output=True, timeout=35)
        if done.returncode:
            raise RuntimeError('ADB operation failed; private output omitted')
        return done.stdout

    def key(code):
        adb('shell', 'input', 'keyevent', str(code))

    def ui():
        for _ in range(3):
            adb('shell', 'uiautomator', 'dump', '--compressed', dump)
            try:
                return native_nodes(ET.fromstring(adb('exec-out', 'cat', dump)))
            except ET.ParseError:
                time.sleep(.15)
        raise AssertionError('Native hierarchy unavailable')

    def navigation_failure(message, nodes, directions):
        result.setdefault('navigation_failures', []).append({
            **safe_focus_summary(nodes), 'steps': len(directions),
            'direction_path': [{19: 'UP', 20: 'DOWN', 21: 'LEFT', 22: 'RIGHT'}[d]
                               for d in directions]})
        raise AssertionError(message)

    def reach(matches, list_only=False, press=False):
        previous, stalled, direction, directions = None, 0, 20, []
        nodes, expected_titles = [], None
        for _ in range(NAVIGATION_LIMIT):
            nodes = ui()
            observed_titles = titles(nodes)
            if expected_titles is None:
                expected_titles = observed_titles
                if not expected_titles:
                    raise AssertionError('Owned native dialog required for D-pad navigation')
            elif observed_titles != expected_titles:
                navigation_failure('Owned dialog changed during D-pad navigation', nodes, directions)
            candidates = nodes
            if list_only:
                lists = [n for n in nodes if n.get('resource-id', '').endswith('/select_dialog_listview')]
                if len(lists) != 1:
                    raise AssertionError('Expected one native tool list')
                candidates = list(lists[0].iter('node'))
            targets = [n for n in candidates if matches(n) and n.get('enabled') == 'true']
            if len(targets) > 1:
                raise AssertionError('Native target ambiguous')
            active = focused_native(candidates)
            if active is not None and matches(active) and active.get('enabled') == 'true':
                if press:
                    key(23)
                return
            # A list's selected row can scroll while retaining the same class
            # and screen bounds. An internal ephemeral hash detects that
            # progress; no editable value, label, URL, cookie, or hash is logged.
            signature = None if active is None else (active.get('class'), active.get('bounds'),
                                                       hash(active.get('text', '')))
            if list_only and active is None:
                footer = focused_native(nodes)
                direction = 19 if footer is not None and footer.get('class') == 'android.widget.Button' else 20
            elif targets and active is not None:
                direction = navigation_direction(active, targets[0])
            observed = (signature, direction)
            stalled = stalled + 1 if observed == previous else 0
            if stalled >= STALLED_FOCUS_LIMIT:
                navigation_failure('D-pad focus stalled before owned native control', nodes, directions)
            previous = observed
            key(direction)
            directions.append(direction)
        # Read the result of the final bounded key event before deciding fail.
        nodes = ui()
        if titles(nodes) != expected_titles:
            navigation_failure('Owned dialog changed after final bounded navigation event', nodes, directions)
        candidates = nodes
        if list_only:
            lists = [n for n in nodes if n.get('resource-id', '').endswith('/select_dialog_listview')]
            candidates = list(lists[0].iter('node')) if len(lists) == 1 else []
        active = focused_native(candidates)
        if active is not None and matches(active) and active.get('enabled') == 'true':
            if press:
                key(23)
            return
        navigation_failure('D-pad navigation limit reached before owned native control', nodes, directions)

    def activate(label, list_only=False):
        reach(lambda n: n.get('text') == label, list_only=list_only, press=True)

    def tools(label):
        if titles(ui()):
            raise AssertionError('Existing native dialog blocks tool navigation')
        key(82)
        wait_owned_dialog_transition(ui, None, '浏览工具')
        activate('全部工具', True)
        wait_owned_dialog_transition(ui, '浏览工具', '浏览工具 · 全部工具')
        activate(label, True)
        if label == FIND:
            wait_owned_dialog_transition(ui, '浏览工具 · 全部工具', FIND)

    def open_page(page):
        adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', fixture.url(page))

    def await_page(page, authenticated, after=0):
        until = time.monotonic() + 15
        while time.monotonic() < until:
            value = fixture.snapshot(page)
            if (value.get('ready') == 'complete' and value.get('authenticated') is authenticated
                    and value.get('visit', 0) > after):
                return value
            time.sleep(.15)
        raise AssertionError('Owned page did not report expected session/navigation state')

    def query(value):
        nodes = ui()
        if titles(nodes) != [FIND]:
            raise AssertionError('Find dialog not owned')
        fields = [n for n in nodes if n.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('text', '') not in ('', '查找网页文字', fixture.query, fixture.missing):
            raise AssertionError('Unexpected find editor content; left unchanged')
        if fields[0].get('focused') != 'true':
            reach(lambda n: n.get('class') == 'android.widget.EditText')
            nodes = ui()
            if titles(nodes) != [FIND]:
                raise AssertionError('Owned find dialog changed while returning to editor')
            fields = [n for n in nodes if n.get('class') == 'android.widget.EditText']
            if len(fields) != 1 or fields[0].get('focused') != 'true':
                raise AssertionError('Find editor did not retain observed native focus')
        old = fields[0].get('text', '')
        key(123)
        for _ in range((len(old) + 1) if old != '查找网页文字' else 1):
            key(67)
        adb('shell', 'input', 'text', value)
        fields = [n for n in ui() if n.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('text') != value:
            raise AssertionError('Find editor read-back mismatch')

    def await_status(expected):
        until = time.monotonic() + 8
        while time.monotonic() < until:
            if find_status(ui()) == expected:
                return
            time.sleep(.15)
        raise AssertionError('Find native match counter differs from fixture expectation')

    def dismiss_owned_find():
        nodes = ui()
        if titles(nodes) != [FIND]:
            raise AssertionError('Owned find dialog required for bounded Back cleanup')
        # First Back may only dismiss an IME. Re-read after each event and never
        # send a second Back once the find dialog itself is gone.
        for attempt in range(1, 3):
            key(4)
            nodes = ui()
            if not titles(nodes):
                result['find_cleanup'] = {'back_attempts': attempt, 'dialog_closed': True}
                return
            if titles(nodes) != [FIND]:
                raise AssertionError('Unexpected dialog after owned find Back; left untouched')
        result['find_cleanup'] = {'back_attempts': 2, 'dialog_closed': False,
                                  **safe_focus_summary(nodes)}
        raise AssertionError('Owned find dialog remained after two bounded Back events')

    def passed(label):
        result['checks'].append(label)
        print('PASS: ' + label, flush=True)

    def dismiss_cleanup_dialog():
        nodes = ui()
        if titles(nodes) == [FIND]:
            dismiss_owned_find()
        elif titles(nodes) and all('浏览工具' in t for t in titles(nodes)):
            key(4)
            if titles(ui()):
                raise AssertionError('Owned tools dialog remained after one Back; left untouched')
        elif titles(nodes):
            raise AssertionError('Unexpected dialog left untouched')

    def expire_cleanup_cookie():
        if cookie_possible:
            before = fixture.snapshot('probe').get('visit', 0)
            open_page('logout')
            await_page('probe', False, before)
        result['owned_cookie_cleanup_confirmed'] = True

    def restore_initial_page():
        result['initial_page_restore_method'] = 'exact_original_url' if original_url else 'native_home'
        if original_url:
            adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity',
                '-a', 'android.intent.action.VIEW', '-d', original_url)
        else:
            tools('返回主页')
        observations = result.setdefault('initial_page_restore_observations', [])
        await_initial_page(ui, original_url, observations)
        # Set this only after the final exact native read-back succeeded.
        result['initial_page_reopened'] = True

    try:
        if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != b'1':
            raise AssertionError('Actual emulator required; no navigation attempted')
        verified = True
        windows = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
        current = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', windows)
        if not current or PACKAGE not in current[1] or 'MainActivity' not in current[1]:
            raise AssertionError('Browser must already be foreground; no app launch attempted')
        nodes = ui()
        if titles(nodes):
            raise AssertionError('Existing dialog preserved; test not started')
        addresses = [n.get('text', '') for n in nodes if re.match(r'https?://', n.get('text', ''), re.I)]
        if addresses:
            if len(addresses) != 1 or urlsplit(addresses[0]).hostname not in ('localhost', '127.0.0.1'):
                raise AssertionError('Require homepage/unique localhost native address; page unchanged')
            original_url = addresses[0]
        elif not all(any(n.get('text') == label for n in nodes) for label in ('管理快捷入口', '调整首页布局')):
            raise AssertionError('Homepage not positively identified; page unchanged')
        fixture = Fixture()
        adb('reverse', '--no-rebind', 'tcp:' + str(fixture.port), 'tcp:' + str(fixture.port))
        reverse = True
        navigation_started = True
        open_page('start')
        await_page('start', False)
        passed('owned fresh scoped session starts unauthenticated')
        tools('在网页中查找')
        query(fixture.query)
        await_status('1 / 3')
        passed('native find reports exactly three actual DOM matches')
        activate('下一个')
        await_status('2 / 3')
        activate('上一个')
        await_status('1 / 3')
        passed('D-pad find Next/Previous change native match index')
        query(fixture.missing)
        await_status('没有匹配')
        passed('find replacement query reports no matches')
        activate('完成')
        if titles(ui()):
            raise AssertionError('Find Complete did not dismiss its dialog')
        tools('在网页中查找')
        fields = [n for n in ui() if n.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('text', '') not in ('', '查找网页文字'):
            raise AssertionError('Reopened find editor is not fresh')
        activate('完成')
        passed('find Complete closes and reopening creates a fresh editor')
        cookie_possible = True
        open_page('login')
        await_page('account', True)
        open_page('second')
        second = await_page('second', True)
        passed('scoped HttpOnly fixture login survives navigation to another owned page')
        tools('重新加载')
        await_page('second', True, second['visit'])
        passed('native reload issues fresh request retaining scoped fixture login')
        open_page('logout')
        await_page('probe', False)
        cookie_possible = False
        passed('owned logout expires its cookie and probe confirms unauthenticated request')
        result['result'] = 'PASS'
    except Exception as error:
        result['error'] = str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__
    finally:
        cleanup = []
        if navigation_started:
            result['initial_page_reopened'] = False
            if cleanup_step(result, cleanup, 'dismiss_owned_dialog', dismiss_cleanup_dialog):
                if cleanup_step(result, cleanup, 'expire_owned_cookie', expire_cleanup_cookie):
                    cleanup_step(result, cleanup, 'reopen_initial_page', restore_initial_page)
                else:
                    result['cleanup_steps'].append({'step': 'reopen_initial_page',
                        'status': 'SKIPPED_DEPENDENCY', 'blocked_by': 'expire_owned_cookie'})
            else:
                result['cleanup_steps'].extend({'step': step, 'status': 'SKIPPED_DEPENDENCY',
                    'blocked_by': 'dismiss_owned_dialog'} for step in ('expire_owned_cookie', 'reopen_initial_page'))
        if reverse:
            cleanup_step(result, cleanup, 'remove_owned_adb_reverse',
                         lambda: adb('reverse', '--remove', 'tcp:' + str(fixture.port)))
        if verified:
            cleanup_step(result, cleanup, 'remove_owned_temporary_ui_dump',
                         lambda: adb('shell', 'rm', '-f', dump))
        if fixture:
            cleanup_step(result, cleanup, 'close_owned_fixture', fixture.close)
        result['cleanup_errors'] = cleanup
        if cleanup:
            result['result'] = 'FAIL'
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / (args.output_prefix + 'common-features-result.json')).write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'result': result['result'], 'checks': len(result['checks']),
                          'skipped': result['skipped'], 'cleanup_errors': cleanup}, ensure_ascii=False))
    if result['result'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
