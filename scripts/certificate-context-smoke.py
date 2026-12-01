#!/usr/bin/env python3
"""Strict TLS rejection in native popup, four-pane, and subresource contexts.

Emulator only; localhost fixtures and real native input. No CA installation,
clock/network/VPN changes, application-private data, or validation bypass.
Run serially after certificate-smoke.py. --host-self-test invokes no ADB.
Independent expiry diagnostics are unsupported without a pretrusted issuer.
"""
import argparse
from datetime import datetime, timezone
import http.server
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.request
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('certificate_fixture', ROOT / 'scripts/certificate-smoke.py')
CERT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CERT)


def pane_address_observation(nodes, slot):
    """Safe native-state classification; never includes editable text or URLs."""
    title_text = [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]
    known_titles = {
        '窗口 ' + str(i + 1) + ' · ' + label: {'kind': kind, 'slot': i + 1}
        for i in range(4) for label, kind in (('网址 / 搜索', 'pane-address'), ('四窗口工具', 'pane-tools'))}
    controls = ('EditText', 'Button', 'TextView', 'ListView', 'CheckedTextView',
                'LinearLayout', 'FrameLayout', 'ScrollView', 'RelativeLayout')
    fields = [n for n in nodes if n.get('class') == 'android.widget.EditText']
    return {'requested_slot': slot + 1,
            'dialogs': [known_titles.get(t, {'kind': 'other', 'slot': None}) for t in title_text],
            'editor_count': len(fields), 'editor_focused': any(n.get('focused') == 'true' for n in fields),
            'focused_control_kinds': [n.get('class', '').rsplit('.', 1)[-1]
                if n.get('class', '').rsplit('.', 1)[-1] in controls else 'Other'
                for n in nodes if n.get('focused') == 'true']}


class ContextFixture:
    PATHS = ('/popup-parent', '/image-resource', '/script-resource',
             '/pane-0', '/pane-1', '/pane-2', '/pane-3', '/pane-recovered', '/recovery')

    def __init__(self, reference):
        # Separate TLS origins prevent a cached SSL decision from masquerading
        # as a fresh attempted connection in a different WebView context.
        self.tls = CERT.Fixture(reference, cases=('image', 'script', 'popup', 'four-pane'))
        self.lock, self.seen = threading.Lock(), {}
        self.bad_urls = {case: 'https://127.0.0.1:' + str(detail['server'].server_port) + '/reject-' + case
                         for case, detail in self.tls.cases.items()}
        fixture = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                if self.path not in fixture.PATHS:
                    self.send_error(404)
                    return
                data = fixture.page(self.path)
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_POST(self):
                length = int(self.headers.get('Content-Length', '0'))
                if self.path != '/metric' or not 0 < length <= 512:
                    self.send_error(400)
                    return
                try:
                    value = fixture.clean_metric(json.loads(self.rfile.read(length)))
                except (ValueError, TypeError, KeyError):
                    self.send_error(400)
                    return
                with fixture.lock:
                    fixture.seen[value['path']] = {**value, 'received': time.monotonic()}
                self.send_response(204)
                self.end_headers()

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *_):
                pass

        self.http = Server(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.http.serve_forever,
                                       kwargs={'poll_interval': .1}, daemon=True)
        self.thread.start()

    @classmethod
    def clean_metric(cls, value):
        if (not isinstance(value, dict) or set(value) != {'path', 'instance', 'ticks', 'action', 'resource'}
                or value['path'] not in cls.PATHS or not isinstance(value['instance'], str)
                or not re.fullmatch(r'[0-9.\-]+', value['instance'])
                or type(value['ticks']) is not int or not 0 < value['ticks'] < 1000000
                or type(value['action']) is not int or not 0 <= value['action'] <= 10
                or value['resource'] not in ('none', 'pending', 'error', 'loaded')):
            raise ValueError('Invalid owned fixture metric')
        return dict(value)

    def page(self, path):
        if path not in self.PATHS:
            raise ValueError('Unknown owned fixture page')
        html = '''<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Owned TLS context fixture</title>
<style>body{background:#152433;color:white;font:20px sans-serif}h1{font:16px sans-serif;margin:4px}button,a{display:block;font:inherit;padding:12px;margin:8px;color:#67e3c1}</style>
<h1>Owned TLS context fixture</h1><div id=controls></div>
<script>var instance=String(Date.now())+'-'+String(Math.random()),ticks=0,action=0,resource='none';
var ownPath=PATH_VALUE,bad=TLS_VALUE;
function report(){var x=new XMLHttpRequest();x.open('POST','/metric');
x.send(JSON.stringify({path:ownPath,instance:instance,ticks:++ticks,action:action,resource:resource}));}
if(ownPath==='/popup-parent'){var b=document.createElement('button');b.textContent='Open rejected TLS popup';
b.onclick=function(){action++;report();window.open(bad,'_blank');};controls.appendChild(b);}
if(ownPath==='/pane-0'){var a=document.createElement('a');a.textContent='Reject TLS in pane 0';a.href=bad;
a.onclick=function(){action++;report();};controls.appendChild(a);}
if(ownPath==='/image-resource'||ownPath==='/script-resource'){resource='pending';
var r=document.createElement(ownPath==='/image-resource'?'img':'script');
r.onerror=function(){resource='error';report();};r.onload=function(){resource='loaded';report();};
r.src=bad+'?resource='+ownPath.slice(1);document.body.appendChild(r);}
report();setInterval(report,250);</script>'''
        case = {'/image-resource': 'image', '/script-resource': 'script',
                '/popup-parent': 'popup'}.get(path, 'four-pane')
        return html.replace('PATH_VALUE', json.dumps(path)).replace('TLS_VALUE', json.dumps(self.bad_urls[case])).encode('utf-8')

    def state(self, path):
        with self.lock:
            return dict(self.seen.get(path, {}))

    def url(self, path):
        if path not in self.PATHS:
            raise ValueError('Unknown owned fixture URL')
        return 'http://127.0.0.1:' + str(self.http.server_port) + path

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=2)
        self.tls.close()

    def self_test(self):
        self.tls.self_test()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for path in self.PATHS:
            with opener.open(self.url(path), timeout=5) as response:
                data = response.read().decode('utf-8')
                if ('var ownPath=' + json.dumps(path)) not in data or not any(url in data for url in self.bad_urls.values()):
                    raise AssertionError('Host context page generation failed')
        value = {'path': '/recovery', 'instance': '123-0.5', 'ticks': 1, 'action': 0, 'resource': 'none'}
        request = urllib.request.Request('http://127.0.0.1:' + str(self.http.server_port) + '/metric',
                                         json.dumps(value).encode(), method='POST')
        with opener.open(request, timeout=5) as response:
            if response.status != 204 or self.state('/recovery').get('ticks') != 1:
                raise AssertionError('Host context telemetry positive control failed')
        for field, wrong in (('path', '/unknown'), ('instance', 'unknown data'),
                             ('ticks', True), ('resource', 'unknown data')):
            try:
                self.clean_metric({**value, field: wrong})
            except ValueError:
                continue
            raise AssertionError('Host telemetry accepted an invalid or non-owned value')
        with self.lock:
            self.seen.clear()
        marker = 'owned-secret-value-must-not-appear'
        nodes = [ET.Element('node', {'class': 'android.widget.TextView',
            'resource-id': 'android:id/alertTitle', 'text': '窗口 2 · 网址 / 搜索'}),
            ET.Element('node', {'class': 'android.widget.EditText', 'focused': 'true', 'text': marker}),
            ET.Element('node', {'class': 'unknown.' + marker, 'focused': 'true', 'text': marker})]
        observation = pane_address_observation(nodes, 1)
        if (observation['dialogs'] != [{'kind': 'pane-address', 'slot': 2}]
                or not observation['editor_focused'] or marker in json.dumps(observation)):
            raise AssertionError('Host pane diagnostics leaked values or misclassified known native context')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', help='Actual emulator serial; no physical devices accepted')
    parser.add_argument('--host-self-test', action='store_true', help='Host fixtures only; invokes no ADB')
    parser.add_argument('--output-prefix', default='')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        parser.error('Output prefix must be a safe filename prefix')
    if not args.host_self_test and not re.fullmatch(r'emulator-[0-9]+', args.serial or ''):
        parser.error('An actual emulator serial is required')
    result = {'result': 'FAIL', 'host_self_test': args.host_self_test, 'checks': [], 'cases': [],
              'settings_changed': False, 'serial': None if args.host_self_test else args.serial,
              'coverage_limits': [
                  'Owned self-signed localhost fixtures only; no real website or proxy-route diagnosis',
                  'Popup and four-pane TLS use native toasts; toast text is not asserted',
                  'Independent expired-certificate diagnostics NOT covered: generated issuer is untrusted',
                  'Isolating expiry requires a pretrusted controlled issuer; trust changes and external infrastructure are outside this test',
                  'Subresources covered: image and script; iframe rejection events are not reliably observable from parent',
                  'No trust installation, clock changes, validation bypass, or application-private data access'],
              'expiry_isolation': {'covered': False, 'reason': 'No pretrusted offline test issuer'}}
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial or 'not-used']
    dump_path = '/sdcard/lantern-certificate-context-smoke.xml'
    fixture, reverse_ports, verified_emulator = None, [], False
    owned_popup = owned_multi = False
    stage = 'preflight'

    def adb(*parts):
        process = subprocess.run(base + list(parts), capture_output=True, timeout=30)
        if process.returncode:
            raise RuntimeError('ADB operation failed (' + '/'.join(parts[:2]) + '); private output omitted')
        return process.stdout

    def ui():
        for _ in range(3):
            try:
                adb('shell', 'uiautomator', 'dump', '--compressed', dump_path)
                return ET.fromstring(adb('exec-out', 'cat', dump_path))
            except (RuntimeError, ET.ParseError):
                time.sleep(.2)
        raise AssertionError('Native hierarchy unavailable after three attempts')

    def native():
        return CERT.native_nodes(ui())

    def titles():
        return [n.get('text', '') for n in native() if n.get('resource-id', '').endswith('/alertTitle')]

    def key(code):
        adb('shell', 'input', 'keyevent', str(code))
        time.sleep(.2)

    def wait(predicate, error, timeout=15):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if predicate():
                return
            time.sleep(.15)
        raise AssertionError(error)

    def click(label, contains=False, native_only=False):
        for _ in range(4):
            tree = ui()
            nodes = CERT.native_nodes(tree) if native_only else list(tree.iter('node'))
            matches = [n for n in nodes if (label in n.get('text', '') if contains else n.get('text') == label)]
            if len(matches) == 1:
                bounds = list(map(int, re.findall(r'\d+', matches[0].get('bounds', ''))))
                if len(bounds) != 4 or bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
                    raise AssertionError('Owned UI target has no visible bounds')
                adb('shell', 'input', 'tap', str((bounds[0] + bounds[2]) // 2),
                    str((bounds[1] + bounds[3]) // 2))
                time.sleep(.25)
                return
            if len(matches) > 1:
                raise AssertionError('Owned UI target was ambiguous')
            time.sleep(.3)
        raise AssertionError('Owned UI target unavailable: ' + label)

    def open_url(path):
        adb('shell', 'am', 'start', '-W', '-n', CERT.PACKAGE + '/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', fixture.url(path))
        wait(lambda: fixture.state(path).get('ticks', 0) > 1, 'Owned HTTP page did not report live telemetry')

    def passed(name):
        result['checks'].append(name)
        print('PASS: ' + name, flush=True)

    def rejected(before, context, case):
        wait(lambda: fixture.tls.snapshot(case)['tls_attempts'] > before['tls_attempts'],
             'No fresh owned TLS attempt in ' + context)
        time.sleep(.6)
        after = fixture.tls.snapshot(case)
        if after['browser_http_requests'] != 0:
            raise AssertionError('HTTP sent through rejected certificate in ' + context)
        if CERT.TITLE in titles():
            raise AssertionError('Unexpected main-page certificate modal in ' + context)
        record = {'context': context, 'new_tls_attempts': after['tls_attempts'] - before['tls_attempts'],
                  'new_server_observed_tls_rejections': after['tls_rejections'] - before['tls_rejections'],
                  'browser_http_requests': after['browser_http_requests']}
        result['cases'].append(record)
        return record

    def submit_address(path, slot):
        title = '窗口 ' + str(slot + 1) + ' · 网址 / 搜索'
        try:
            wait(lambda: titles() == [title], 'Owned pane address dialog did not open')
        except AssertionError:
            result['pane_address_diagnostic'] = pane_address_observation(native(), slot)
            raise
        fields = [n for n in native() if n.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('focused') != 'true':
            raise AssertionError('Owned pane address field was not uniquely focused')
        if fields[0].get('text'):
            key(123)
            for _ in range(len(fields[0].get('text', '')) + 1):
                adb('shell', 'input', 'keyevent', '67')
        expected = fixture.url(path)
        for character in expected:
            adb('shell', 'input', 'text', character)
            time.sleep(.035)
        fields = [n for n in native() if n.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('text') != expected:
            raise AssertionError('Owned pane address input differs from intended localhost URL')
        click('前往', native_only=True)
        wait(lambda: fixture.state(path).get('ticks', 0) > 1, 'Owned pane did not report live telemetry')

    def pane_tools(slot):
        if titles():
            raise AssertionError('Existing dialog blocks owned pane selection; left untouched')
        # Native captions call select(slot) then tools(). This does not assume
        # a previous Back dismissed both the IME and page-operation mode.
        click('窗口 ' + str(slot + 1) + ' ·', contains=True, native_only=True)
        expected = '窗口 ' + str(slot + 1) + ' · 四窗口工具'
        wait(lambda: titles() == [expected], 'Tools dialog for intended owned pane did not open')

    def choose_scrolled(label, title_predicate, contains=False):
        wait(lambda: title_predicate(titles()), 'Owned tools dialog did not open')
        for _ in range(14):
            nodes = native()
            if any(label in n.get('text', '') if contains else n.get('text') == label for n in nodes):
                click(label, contains=contains, native_only=True)
                return
            if not title_predicate(titles()):
                raise AssertionError('Owned tools dialog changed during list traversal')
            lists = [n for n in nodes if n.get('class') == 'android.widget.ListView']
            if len(lists) != 1:
                raise AssertionError('Owned tools list not uniquely observable')
            bounds = list(map(int, re.findall(r'\d+', lists[0].get('bounds', ''))))
            if len(bounds) != 4 or bounds[3] - bounds[1] < 60:
                raise AssertionError('Owned tools list has no usable visible bounds')
            x = (bounds[0] + bounds[2]) // 2
            height = bounds[3] - bounds[1]
            adb('shell', 'input', 'swipe', str(x), str(bounds[1] + height * 4 // 5),
                str(x), str(bounds[1] + height // 5), '300')
            time.sleep(.3)
        raise AssertionError('Owned tools action not reachable: ' + label)

    def close_popup():
        if any(n.get('text', '').startswith('网页弹窗 ·') for n in native()):
            key(82)
            choose_scrolled('关闭全部弹窗，返回父页', lambda ts: any(t.startswith('网页弹窗 ') for t in ts))
            wait(lambda: not any(n.get('text', '').startswith('网页弹窗 ·') for n in native()),
                 'Owned popup did not close')

    def close_multi():
        if any(n.get('text', '').startswith('窗口 1 ·') for n in native()):
            key(82)
            choose_scrolled('返回单窗口浏览器', lambda ts: any(t.endswith('· 四窗口工具') for t in ts))
            wait(lambda: any(CERT.DIRECT_STATUS in n.get('text', '') for n in native()),
                 'Owned four-pane activity did not return to main browser')

    try:
        if args.host_self_test:
            fixture = ContextFixture(datetime.now(timezone.utc))
            fixture.self_test()
            passed('localhost context pages and bounded owned telemetry pass host positive/negative controls')
            passed('strict host TLS rejects generated certificates; browser request counters stay clean')
        else:
            if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != b'1':
                raise AssertionError('Target is not an actual emulator; browser not navigated')
            verified_emulator = True
            for setting in ('http_proxy', 'global_http_proxy_host', 'global_proxy_pac_url'):
                value = adb('shell', 'settings', 'get', 'global', setting).decode('utf-8', 'replace').strip()
                if value not in ('', 'null', ':0', '0.0.0.0:0'):
                    raise AssertionError('Global proxy configured; direct TLS tests not attempted')
            adb('shell', 'am', 'start', '-W', '-n', CERT.PACKAGE + '/.MainActivity')
            nodes = native()
            if titles():
                raise AssertionError('Existing native dialog detected; not dismissed')
            if not any(CERT.DIRECT_STATUS in n.get('text', '') for n in nodes):
                raise AssertionError('Native direct-network status not confirmed; settings untouched')
            if any(n.get('text', '').startswith(('网页弹窗 ·', '选窗：')) for n in nodes):
                raise AssertionError('Existing popup or four-pane context detected; not replaced')
            for node in nodes:
                text = node.get('text', '')
                if re.match(r'https?://', text, re.I) and urlsplit(text).hostname not in ('127.0.0.1', 'localhost'):
                    raise AssertionError('Existing native address is not localhost; page not replaced')
            reference = datetime.fromtimestamp(int(adb('shell', 'date', '+%s').strip()), timezone.utc)
            fixture = ContextFixture(reference)
            fixture.self_test()
            for server in [fixture.http, *fixture.tls.servers]:
                port = str(server.server_port)
                adb('reverse', 'tcp:' + port, 'tcp:' + port)
                reverse_ports.append(port)
            passed('actual emulator, direct network, localhost-only starting address confirmed read-only')
            for resource in ('image', 'script'):
                stage, path = resource + ' subresource', '/' + resource + '-resource'
                before = fixture.tls.snapshot(resource)
                open_url(path)
                wait(lambda: fixture.state(path).get('resource') == 'error', 'No owned TLS resource-error event')
                record = rejected(before, stage, resource)
                old = fixture.state(path)
                wait(lambda: fixture.state(path).get('instance') == old['instance']
                     and fixture.state(path).get('ticks', 0) > old['ticks'] + 2,
                     'HTTP parent stopped after TLS resource rejection')
                record['resource_error_event'] = record['parent_remains_live'] = True
                passed(resource + ' TLS resource rejected before HTTP while HTTP parent stays live')
            stage = 'popup'
            open_url('/popup-parent')
            parent, before = fixture.state('/popup-parent'), fixture.tls.snapshot('popup')
            click('Open rejected TLS popup')
            owned_popup = True
            wait(lambda: any(n.get('text', '').startswith('网页弹窗 ·') for n in native()),
                 'User-gesture popup native context not created')
            record = rejected(before, 'popup top-level', 'popup')
            wait(lambda: fixture.state('/popup-parent').get('action') == 1, 'Popup gesture telemetry missing')
            close_popup()
            owned_popup = False
            wait(lambda: fixture.state('/popup-parent').get('instance') == parent['instance']
                 and fixture.state('/popup-parent').get('ticks', 0) > parent['ticks'] + 2,
                 'Popup rejection did not preserve original HTTP parent')
            record['native_popup_confirmed'] = record['parent_preserved_after_close'] = True
            passed('popup TLS rejected before HTTP; native popup closes to original live parent')
            stage = 'four-pane setup'
            open_url('/pane-0')
            key(82)
            click('全部工具', native_only=True)
            choose_scrolled('四窗口浏览', lambda ts: ts == ['浏览工具 · 全部工具'], contains=True)
            owned_multi = True
            wait(lambda: any(n.get('text', '').startswith('选窗：') for n in native()),
                 'Four-pane activity not opened through native launch path')
            for slot in (1, 2, 3):
                stage = 'four-pane setup: pane ' + str(slot + 1) + ' address'
                pane_tools(slot)
                click('网址 / 搜索', native_only=True)
                submit_address('/pane-' + str(slot), slot)
            identities = {slot: fixture.state('/pane-' + str(slot))['instance'] for slot in range(4)}
            stage = 'four-pane setup: enter pane 1'
            pane_tools(0)
            click('进入当前窗口', native_only=True)
            stage = 'four-pane TLS rejection'
            before = fixture.tls.snapshot('four-pane')
            other_before = {slot: fixture.state('/pane-' + str(slot))['ticks'] for slot in (1, 2, 3)}
            click('Reject TLS in pane 0')
            record = rejected(before, 'four-pane top-level', 'four-pane')
            nodes = native()
            if not all(any(n.get('text', '').startswith('窗口 ' + str(slot + 1) + ' ·')
                           for n in nodes) for slot in range(4)):
                raise AssertionError('Four native pane captions absent after TLS rejection')
            wait(lambda: all(fixture.state('/pane-' + str(slot)).get('instance') == identities[slot]
                             and fixture.state('/pane-' + str(slot)).get('ticks', 0) > other_before[slot] + 2
                             for slot in (1, 2, 3)), 'TLS rejection interrupted another live HTTP pane')
            key(82)
            click('网址 / 搜索', native_only=True)
            submit_address('/pane-recovered', 0)
            record['four_native_panes_confirmed'] = record['three_other_panes_preserved'] = True
            record['rejected_pane_http_recovery'] = True
            passed('four-pane TLS rejected; other three contexts stay live and affected pane recovers')
            close_multi()
            owned_multi = False
            stage = 'final recovery'
            open_url('/recovery')
            if any(fixture.tls.snapshot(case)['browser_http_requests'] != 0 for case in fixture.tls.cases):
                raise AssertionError('Rejected TLS fixture received late HTTP')
            if titles() or not any(CERT.DIRECT_STATUS in n.get('text', '') for n in native()):
                raise AssertionError('Final HTTP recovery not unobscured direct-network main browser')
            passed('owned contexts exit normally and ordinary main HTTP browsing recovers')
        result['result'] = 'PASS'
    except Exception as error:
        result['failure_stage'] = stage
        result['error'] = str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__
    finally:
        cleanup_errors = []
        if verified_emulator:
            for label, needed, action in (('close owned popup', owned_popup, close_popup),
                                           ('close owned four-pane activity', owned_multi, close_multi)):
                if needed:
                    try:
                        if titles():
                            raise AssertionError('Unknown native dialog open; cleanup will not dismiss it')
                        action()
                    except Exception:
                        cleanup_errors.append(label)
            for port in reversed(reverse_ports):
                try:
                    adb('reverse', '--remove', 'tcp:' + port)
                except Exception:
                    cleanup_errors.append('remove owned reverse')
            try:
                adb('shell', 'rm', '-f', dump_path)
            except Exception:
                cleanup_errors.append('remove owned UI dump')
        if fixture is not None:
            try:
                fixture.close()
            except Exception:
                cleanup_errors.append('stop owned servers/delete temporary certificate keys')
        if cleanup_errors:
            result['result'] = 'FAIL'
            result['cleanup_errors'] = cleanup_errors
        CERT.OUT.mkdir(parents=True, exist_ok=True)
        suffix = 'certificate-context-host-result.json' if args.host_self_test else 'certificate-context-result.json'
        (CERT.OUT / (args.output_prefix + suffix)).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'result': result['result'], 'checks': len(result['checks']),
                          'failure_stage': result.get('failure_stage'), 'error': result.get('error'),
                          'cleanup_errors': cleanup_errors}, ensure_ascii=False), flush=True)
    if result['result'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
