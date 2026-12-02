#!/usr/bin/env python3
"""Host-only phone-scope orchestration, restoration and ownership checks."""
import ast
import importlib.util
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET


SOURCE = Path(__file__).with_name('browser-controls-smoke.py')
SPEC = importlib.util.spec_from_file_location('phone_controls_driver', SOURCE)
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)
TREE = ast.parse(SOURCE.read_text(encoding='utf-8'))
MAIN = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
HOME_MARKERS = ('管理快捷入口', '调整首页布局')


def node(text, **attributes):
    return ET.Element('node', {'text': text, **attributes})


class PhoneOnlyTests(unittest.TestCase):
    def setUp(self):
        self.subprocess_guard = patch.object(subprocess, 'run', side_effect=AssertionError('ADB forbidden'))
        self.socket_guard = patch.object(socket, 'socket', side_effect=AssertionError('Network forbidden'))
        self.blocked_process = self.subprocess_guard.start()
        self.blocked_socket = self.socket_guard.start()
        self.old_time = DRIVER.time

    def tearDown(self):
        DRIVER.time = self.old_time
        self.assertEqual(self.blocked_process.call_count, 0)
        self.assertEqual(self.blocked_socket.call_count, 0)
        self.socket_guard.stop()
        self.subprocess_guard.stop()

    def run_phone(self, *, homepage=False, existing=False, stop_failures=0,
                  listener_stays_open=False, restore_wrong=False,
                  remove_reverse_fails=False, public=False, initial_dialog=False,
                  session_metadata_missing=False, closure_transport_error=False):
        original_url = 'http://127.0.0.1:54321/qa-original#anchor'
        if public:
            original_url = 'https://public.invalid/untouched'
        state = {'url': None if homepage else original_url, 'listening': existing,
                 'created': False, 'stop_calls': 0, 'forward': False, 'reverse': False,
                 'server_stopped': False, 'server_closed': False, 'settings': False,
                 'menu': False, 'editor': False, 'text': '', 'selected_phone': False,
                 'restoring': False, 'crash_reads': 0, 'fixture_path': None, 'y': 0,
                 'excluded_calls': 0}
        clock = [0.0]

        def sleep(seconds):
            clock[0] += seconds

        fake_time = SimpleNamespace(monotonic=lambda: clock[0], sleep=sleep,
                                    time_ns=lambda: 123456789)
        DRIVER.time = fake_time

        def ui():
            clock[0] += .2
            if initial_dialog and not state['created']:
                return [node('unknown', **{'resource-id': 'android:id/alertTitle'})]
            if state['settings']:
                if session_metadata_missing:
                    return [node('missing synthetic session metadata')]
                return [node('http://192.0.2.1:43210/'), node('一次性配对码：12345678')]
            if state['menu']:
                return [node('浏览工具')]
            if state['editor']:
                return [node(state['text'], **{'class': 'android.widget.EditText', 'focused': 'true'})]
            if state['url'] is None:
                return [node(text) for text in HOME_MARKERS]
            return [node('http://127.0.0.1:1/wrong' if restore_wrong and state['restoring']
                         else state['url'])]

        def adb(*parts):
            if parts[0] == 'reverse':
                if parts[1] == '--remove' and remove_reverse_fails:
                    raise RuntimeError('Fake owned reverse removal failed')
                state['reverse'] = parts[1] != '--remove'
            elif parts[0] == 'forward':
                state['forward'] = parts[1] != '--remove'
                if state['forward']:
                    return b'12346\n'
            elif parts[:3] == ('shell', 'am', 'start'):
                if '-d' in parts:
                    state['url'] = parts[parts.index('-d') + 1]
                    state['restoring'] = True
            elif parts[:3] == ('shell', 'dumpsys', 'dropbox'):
                state['crash_reads'] += 1
            elif parts[:3] != ('shell', 'rm', '-f'):
                raise AssertionError('Unexpected fake ADB operation')
            return b''

        def key(code, count=1):
            if code == 23 and state['selected_phone']:
                self.assertFalse(state['listening'], 'User session must not be activated/stopped')
                state.update({'created': True, 'listening': True, 'settings': True})
            elif code == 4:
                state.update({'settings': False, 'menu': False, 'editor': False})
            else:
                raise AssertionError('Unexpected fake phone key')

        def dismiss():
            state.update({'settings': False, 'menu': False, 'editor': False})

        def action(index, expected, activate=True):
            if index == 25:
                if not activate:
                    state['selected_phone'] = True
                    return '手机遥控 · 已开启' if state['listening'] else '手机遥控'
                state['settings'] = True
            elif index == 0:
                state['editor'] = True
            else:
                raise AssertionError('Excluded native control was called')
            return expected

        def activate(label):
            self.assertEqual(label, '停止手机遥控')
            self.assertTrue(state['created'], 'Cannot stop a pre-existing user session')
            state['stop_calls'] += 1
            if state['stop_calls'] <= stop_failures:
                raise RuntimeError('Fake owned stop operation failed')
            if not listener_stays_open:
                state['listening'] = False
            state['settings'] = False

        def home():
            dismiss()
            state['url'] = None
            state['restoring'] = True

        def await_page(path, predicate=lambda value: True):
            self.assertEqual(state['fixture_path'], path)
            self.assertTrue(predicate({'y': state['y']}))

        def forbidden(*args, **kwargs):
            state['excluded_calls'] += 1
            raise AssertionError('Excluded tabs/layout/shortcut branch executed')

        class Server:
            server_address = ('127.0.0.1', 12345)
            def __init__(self, *args):
                pass
            def serve_forever(self):
                raise AssertionError('Real fixture thread must not run')
            def shutdown(self):
                state['server_stopped'] = True
            def server_close(self):
                state['server_closed'] = True

        class Connection:
            def __init__(self, host, port, timeout):
                self.status, self.payload = 200, b''
            def request(self, method, path, body, headers):
                if not state['listening']:
                    if closure_transport_error:
                        raise OSError(10055, 'Fake host transport unavailable')
                    raise ConnectionRefusedError('Fake listener closed')
                values = parse_qs(body.decode() if body else '', keep_blank_values=True)
                if method == 'GET':
                    self.payload = b"<meta name='viewport'><button data-action='home'>"
                elif path == '/pair':
                    self.payload = json.dumps({'token': 'a' * 64}).encode()
                elif 'Authorization' not in headers:
                    self.status = 401
                else:
                    command = values['action'][0]
                    if command == 'address':
                        state['url'] = values['value'][0]
                        state['fixture_path'] = urlsplit(state['url']).path
                        dismiss()
                    elif command == 'pagedown':
                        state['y'] = 200
                    elif command == 'menu':
                        state['menu'] = True
                    elif command == 'back':
                        dismiss()
                    elif command == 'text':
                        state['text'] = values['value'][0]
                    else:
                        raise AssertionError('Unexpected fake phone action')
            def getresponse(self):
                return SimpleNamespace(status=self.status, read=lambda _: self.payload)
            def close(self):
                pass

        fakes = {'adb': adb, 'ui': ui, 'key': key, 'wait_window': lambda: None,
                 'action': action, 'dismiss_dialogs': dismiss, 'activate_text': activate,
                 'home': home, 'await_page': await_page,
                 'focused': lambda: ui()[0] if state['editor'] else None,
                 'tabs': forbidden, 'manager': forbidden, 'columns': forbidden,
                 'shortcut_action': forbidden, 'fill_shortcut': forbidden}
        transformed = ast.parse(SOURCE.read_text(encoding='utf-8'))
        main = next(n for n in transformed.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        main.body = [ast.copy_location(ast.Assign(
            targets=[ast.Name(id=n.name, ctx=ast.Store())],
            value=ast.Subscript(value=ast.Name(id='host_fakes', ctx=ast.Load()),
                                slice=ast.Constant(n.name), ctx=ast.Load())), n)
            if isinstance(n, ast.FunctionDef) and n.name in fakes else n for n in main.body]
        module = ast.fix_missing_locations(ast.Module(body=[main], type_ignores=[]))
        namespace = dict(DRIVER.__dict__)
        namespace.update({'host_fakes': fakes, 'time': fake_time})
        with tempfile.TemporaryDirectory(prefix='phone-only-host-') as folder:
            namespace['OUT'] = Path(folder)
            exec(compile(module, str(SOURCE), 'exec'), namespace)
            args = [str(SOURCE), '--serial', 'emulator-0000', '--only-phone', '--output-prefix', 'host-']
            with patch.object(sys, 'argv', args), \
                    patch.object(DRIVER.http.server, 'ThreadingHTTPServer', Server), \
                    patch.object(DRIVER.http.client, 'HTTPConnection', Connection), \
                    patch.object(DRIVER.threading, 'Thread', lambda **_: SimpleNamespace(start=lambda: None)):
                try:
                    namespace['main']()
                except SystemExit as error:
                    self.assertEqual(error.code, 1)
            report_text = (Path(folder) / 'host-browser-controls-result.json').read_text(encoding='utf-8')
            report = json.loads(report_text)
            self.assertNotIn(original_url, report_text)
            self.assertNotIn('12345678', report_text)
            self.assertNotIn('a' * 64, report_text)
            self.assertEqual(state['excluded_calls'], 0)
            return report, state

    def test_full_phone_scope_six_fresh_checks_and_owned_cleanup(self):
        report, state = self.run_phone()
        self.assertEqual(report['result'], 'PASS')
        self.assertEqual(len(report['checks']), 6)
        self.assertEqual(report['scope'], 'phone-only')
        self.assertFalse(report['whole_controls_suite'])
        self.assertFalse(report['checks_inherited'])
        self.assertEqual(len(report['skipped']), 3)
        self.assertTrue(report['created_phone_session_stopped'])
        self.assertTrue(report['created_phone_native_disabled_confirmed'])
        self.assertTrue(report['created_phone_listener_closed_confirmed'])
        self.assertTrue(report['initial_native_page_restored'])
        self.assertEqual([x['consecutive_matches'] for x in report['initial_native_page_restore_observations']], [1, 2])
        self.assertTrue(all(x['status'] == 'PASS' for x in report['phone_only_cleanup_steps']))
        self.assertEqual(len(report['phone_only_cleanup_steps']), 7)
        self.assertEqual(state['crash_reads'], 2)
        self.assertFalse(state['listening'] or state['forward'] or state['reverse'])
        self.assertTrue(state['server_stopped'] and state['server_closed'])

    def test_homepage_initial_surface_restored(self):
        report, state = self.run_phone(homepage=True)
        self.assertEqual(report['result'], 'PASS')
        self.assertEqual(report['initial_surface'], 'homepage')
        self.assertTrue(report['initial_native_page_restored'])
        self.assertIsNone(state['url'])

    def test_existing_user_session_preserved_and_cannot_pass(self):
        report, state = self.run_phone(existing=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertEqual(report['checks'], [])
        self.assertTrue(report['existing_phone_session_preserved'])
        self.assertTrue(state['listening'])
        self.assertFalse(state['created'])
        self.assertEqual(state['stop_calls'], 0)
        self.assertTrue(report['initial_native_page_restored'])

    def test_public_page_preflight_fails_without_phone_or_page_change(self):
        report, state = self.run_phone(public=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertEqual(report['checks'], [])
        self.assertFalse(state['created'])
        self.assertEqual(state['url'], 'https://public.invalid/untouched')

    def test_existing_dialog_is_not_dismissed(self):
        report, state = self.run_phone(initial_dialog=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertIn('Existing native dialog preserved', report['error'])
        self.assertFalse(state['created'])

    def test_failed_business_stop_can_cleanup_only_own_session_but_stays_fail(self):
        report, state = self.run_phone(stop_failures=1)
        self.assertEqual(report['result'], 'FAIL')
        self.assertEqual(len(report['checks']), 4)
        self.assertEqual(state['stop_calls'], 2)
        self.assertTrue(report['created_phone_session_stopped'])
        self.assertFalse(state['listening'])
        self.assertNotIn('cleanup_errors', report)

    def test_listener_still_open_fails_and_records_own_cleanup_failure(self):
        report, state = self.run_phone(listener_stays_open=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertIn('Created phone session still enabled', report['error'])
        self.assertIn('stop only the phone session created by this run', report['cleanup_errors'])
        self.assertFalse(state['forward'] or state['reverse'])
        self.assertTrue(state['server_closed'])

    def test_missing_session_metadata_stops_only_created_session_by_native_proof(self):
        report, state = self.run_phone(session_metadata_missing=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertEqual(report['checks'], [])
        self.assertTrue(report['created_phone_native_disabled_confirmed'])
        self.assertTrue(report['created_phone_session_stopped'])
        self.assertNotIn('created_phone_listener_closed_confirmed', report)
        self.assertFalse(state['listening'] or state['forward'] or state['reverse'])

    def test_host_probe_transport_error_cannot_prove_listener_closed(self):
        report, state = self.run_phone(closure_transport_error=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertIn('closure transport was not confirmed', report['error'])
        self.assertTrue(report['created_phone_native_disabled_confirmed'])
        self.assertNotIn('created_phone_listener_closed_confirmed', report)
        self.assertEqual(state['stop_calls'], 1, 'A natively stopped session must not be activated again')
        self.assertFalse(state['forward'] or state['reverse'] or state['listening'])

    def test_wrong_original_address_restoration_forces_fail(self):
        report, state = self.run_phone(restore_wrong=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertFalse(report['initial_native_page_restored'])
        self.assertIn('restore and confirm initial native phone-only page', report['cleanup_errors'])
        self.assertFalse(state['forward'] or state['reverse'] or state['listening'])

    def test_owned_reverse_cleanup_failure_forces_fail_and_continues_other_cleanup(self):
        report, state = self.run_phone(remove_reverse_fails=True)
        self.assertEqual(report['result'], 'FAIL')
        self.assertIn('remove adb reverse', report['cleanup_errors'])
        self.assertTrue(state['server_stopped'] and state['server_closed'])
        self.assertFalse(state['forward'])

    def test_native_preflight_rejects_dom_only_markers_and_ambiguous_addresses(self):
        web = node('', **{'class': 'android.webkit.WebView'})
        for text in HOME_MARKERS:
            web.append(node(text))
        with self.assertRaises(AssertionError):
            DRIVER.phone_initial_page([web, *list(web)])
        with self.assertRaises(AssertionError):
            DRIVER.phone_initial_page([node('http://localhost/a'), node('http://localhost/b')])
        web = node('', **{'class': 'android.webkit.WebView'})
        web.append(node('http://127.0.0.1/dom-only'))
        with self.assertRaises(AssertionError):
            DRIVER.phone_initial_page([web, *list(web)])

    def test_only_phone_cannot_inherit_historical_resume_checks(self):
        args = [str(SOURCE), '--serial', 'emulator-0000', '--only-phone', '--resume-phone']
        with patch.object(sys, 'argv', args), patch.object(sys, 'stderr', io.StringIO()):
            with self.assertRaises(SystemExit) as stopped:
                DRIVER.main()
        self.assertEqual(stopped.exception.code, 2)

    def test_restore_requires_two_consecutive_reads_and_rejects_late_success(self):
        original = {'url': 'http://127.0.0.1/fixture'}
        good, bad = [node(original['url'])], [node('http://127.0.0.1/wrong')]
        clock, calls, observations = [0.0], [0], []
        sequence = [good, bad, good, good]
        def read():
            value = sequence[min(calls[0], len(sequence) - 1)]
            calls[0] += 1
            clock[0] += .2
            return value
        DRIVER.await_phone_initial_page(read, original, observations,
                                        now=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
        self.assertEqual([x['consecutive_matches'] for x in observations], [1, 0, 1, 2])
        clock[0], calls[0], observations = 0.0, 0, []
        def late():
            clock[0] += 7.5
            return good
        with self.assertRaises(AssertionError):
            DRIVER.await_phone_initial_page(late, original, observations,
                                            now=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
        self.assertFalse(observations[-1]['within_budget'])
        self.assertEqual(observations[-1]['consecutive_matches'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
