#!/usr/bin/env python3
"""Verify WebView rejects local untrusted/expired TLS certificates on an emulator.

Only an actual Android emulator is accepted. Start on the browser homepage or a
localhost fixture, with system networking and no VPN/global proxy. The script
reads native network status, never changes proxy/VPN/time/trust settings, never
installs a CA and never asks the browser to bypass validation. Generated test
keys are temporary. No application-private files or unknown screenshots/logs
are collected. The final page is an owned localhost recovery fixture.
Requires the Python cryptography package.

The expired certificate is also self-signed: this does not isolate the expired
error category from the untrusted-issuer category. This test cannot diagnose a
different public website's certificate chain or verify a real proxy route.
"""
import argparse
from datetime import datetime, timedelta, timezone
import http.server
import ipaddress
import json
from pathlib import Path
import re
import ssl
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/device-checks'
QA = ROOT / 'build/qa'
PACKAGE = 'com.lantern.tvbrowser'
TITLE = '证书校验未通过'
DIRECT_STATUS = '系统网络 · 本浏览器未连接 VPN'
REASONS = ('设备时间不在证书有效期内', '网站证书已过期', '证书主机名与网站不匹配',
           '网站证书尚未生效', '系统不信任该证书颁发机构', 'TLS 证书链无效')


def certificate_files(folder, case, reference):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost fixture only')])
    expired = case == 'expired-and-untrusted'
    before = reference - timedelta(days=30 if expired else 1)
    after = reference - timedelta(days=1) if expired else reference + timedelta(days=30)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(before).not_valid_after(after)
            .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),
                            x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    cert_path, key_path = folder / (case + '.pem'), folder / (case + '.key')
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                         serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return cert_path, key_path, cert


class Fixture:
    def __init__(self, reference, cases=('untrusted', 'expired-and-untrusted')):
        QA.mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix='certificate-', dir=QA)
        self.lock = threading.Lock()
        self.requests, self.metrics, self.servers, self.threads = {}, {}, [], []
        self.cases = {}
        self.reference = reference

        fixture = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                path = urlsplit(self.path).path
                with fixture.lock:
                    key = (self.server.label, path)
                    fixture.requests[key] = fixture.requests.get(key, 0) + 1
                if self.server.label == 'http' and re.fullmatch(r'/control-[a-z0-9-]+', path):
                    marker = path[len('/control-'):]
                    data = ('<!doctype html><meta charset=utf-8><title>Local TLS recovery fixture</title>'
                            '<h1>Local TLS recovery fixture</h1><script>var x=new XMLHttpRequest();'
                            'x.open("POST","/metrics-' + marker + '");x.send("ready");</script>').encode()
                elif path == '/fixture-self-check' or path == '/reject-' + self.server.label:
                    data = b'<!doctype html><title>Local TLS fixture</title><p>Local TLS fixture</p>'
                else:
                    self.send_error(404)
                    return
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
                length = int(self.headers.get('Content-Length', 0))
                if (self.server.label != 'http' or not re.fullmatch(r'/metrics-[a-z0-9-]+', self.path)
                        or not 0 <= length <= 32 or self.rfile.read(length) != b'ready'):
                    self.send_error(400)
                    return
                marker = self.path[len('/metrics-'):]
                with fixture.lock:
                    fixture.metrics[marker] = fixture.metrics.get(marker, 0) + 1
                self.send_response(204)
                self.end_headers()

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *_):
                # Do not emit raw request details or harmless TLS resets.
                pass

            def get_request(self):
                connection, address = super().get_request()
                connection.settimeout(4)
                if self.context is None:
                    return connection, address
                with fixture.lock:
                    self.tls_attempts += 1
                try:
                    return self.context.wrap_socket(connection, server_side=True), address
                except (ssl.SSLError, OSError):
                    with fixture.lock:
                        self.tls_rejections += 1
                    connection.close()
                    raise

        self.http = Server(('127.0.0.1', 0), Handler)
        self.http.label, self.http.context = 'http', None
        self.servers.append(self.http)
        for case in cases:
            cert_path, key_path, cert = certificate_files(Path(self.temporary.name), case, reference)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(cert_path, key_path)
            server = Server(('127.0.0.1', 0), Handler)
            server.label, server.context = case, context
            server.tls_attempts = server.tls_rejections = 0
            self.servers.append(server)
            self.cases[case] = {'server': server, 'cert': cert}
        for server in self.servers:
            thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .1}, daemon=True)
            self.threads.append(thread)
            thread.start()

    def snapshot(self, case):
        server = self.cases[case]['server']
        with self.lock:
            return {'tls_attempts': server.tls_attempts, 'tls_rejections': server.tls_rejections,
                    'browser_http_requests': self.requests.get((case, '/reject-' + case), 0)}

    def self_test(self):
        """Host-only controls; the unverified client is restricted to this fixture."""
        for case, detail in self.cases.items():
            server = detail['server']
            url = 'https://127.0.0.1:' + str(server.server_port) + '/fixture-self-check'
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                          urllib.request.HTTPSHandler(context=ssl.create_default_context()))
            try:
                opener.open(url, timeout=5)
                raise AssertionError('Host verified client unexpectedly trusted the generated fixture')
            except urllib.error.URLError as error:
                if not isinstance(error.reason, ssl.SSLCertVerificationError):
                    raise AssertionError('Host verified fixture control failed outside certificate validation') from None
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                          urllib.request.HTTPSHandler(context=context))
            with opener.open(url, timeout=5) as response:
                if response.status != 200 or b'Local TLS fixture' not in response.read():
                    raise AssertionError('Controlled host fixture handshake/HTTP self-check failed')
            cert = detail['cert']
            if case == 'expired-and-untrusted':
                if not cert.not_valid_after_utc < self.reference:
                    raise AssertionError('Expired fixture is not expired relative to reference clock')
            elif not cert.not_valid_before_utc < self.reference < cert.not_valid_after_utc:
                raise AssertionError('Untrusted fixture has an unintended date error')
            if self.snapshot(case)['browser_http_requests']:
                raise AssertionError('Host controls polluted browser-request counters')

    def close(self):
        for server in self.servers:
            server.shutdown()
            server.server_close()
        for thread in self.threads:
            thread.join(timeout=2)
        self.temporary.cleanup()


def native_nodes(tree):
    """Exclude all DOM-derived strings, which cannot prove native network status."""
    found = []

    def walk(node, web=False):
        web = web or node.get('class', '').endswith('WebView')
        if not web and node.tag == 'node':
            found.append(node)
        for child in node:
            walk(child, web)
    walk(tree)
    return found


def dialog_button_observation(nodes):
    """Describe actual Android dialog actions without retaining unknown text."""
    buttons = [n for n in nodes if n.get('class') == 'android.widget.Button'
               and re.fullmatch(r'android:id/button[123]', n.get('resource-id', ''))]
    return {'button_count': len(buttons),
            'buttons': [{'class': n.get('class'), 'resource_id': n.get('resource-id'),
                         'is_ack': n.get('text') == '知道了'} for n in buttons]}


def acknowledge_only(observation):
    return observation['button_count'] == 1 and observation['buttons'][0]['is_ack']


def await_http_recovery(read_metrics, read_ui, observation, *, now=None, sleep=None):
    """Require two fresh native confirmations within the original total budget.

    The caller supplies native-only nodes. Observations retain only counts,
    booleans and elapsed time, never arbitrary hierarchy text or URLs.
    """
    now, sleep = now or time.monotonic, sleep or time.sleep
    started = now()
    deadline = started + 15
    observation.update({'result': 'FAIL', 'budget_seconds': 15,
                        'required_consecutive_reads': 2, 'ui_reads': 0,
                        'telemetry_received': False, 'consecutive_valid_reads': 0,
                        'observations': [], 'omitted_observations': 0})
    while now() < deadline:
        received = read_metrics()
        if received:
            observation['telemetry_received'] = True
            nodes = read_ui()
            completed = now()
            dialogs = sum(n.get('resource-id', '').endswith('/alertTitle') for n in nodes)
            direct = sum(DIRECT_STATUS in n.get('text', '') for n in nodes)
            in_budget = completed < deadline
            valid = not dialogs and bool(direct) and in_budget
            consecutive = observation['consecutive_valid_reads'] + 1 if valid else 0
            observation['ui_reads'] += 1
            observation['consecutive_valid_reads'] = consecutive
            sample = {'elapsed_seconds': round(completed - started, 3),
                      'telemetry_count': received, 'native_dialog_count': dialogs,
                      'direct_status_node_count': direct, 'within_budget': in_budget,
                      'consecutive_valid_reads': consecutive}
            if len(observation['observations']) < 32:
                observation['observations'].append(sample)
            else:
                observation['omitted_observations'] += 1
            if dialogs:
                raise AssertionError('Unexpected native dialog obscures owned HTTP recovery')
            if not in_budget:
                break
            if consecutive >= 2:
                observation['result'] = 'PASS'
                return
        remaining = deadline - now()
        if remaining > 0:
            sleep(min(.1, remaining))
    if not observation['telemetry_received']:
        raise AssertionError('Owned HTTP fixture did not render and execute its recovery telemetry')
    raise AssertionError('Native direct-network status was not confirmed twice within the recovery budget')


def recovery_wait_self_test():
    """Pure host checks: fake clock/readers, with no device or network access."""
    direct = ET.Element('node', {'text': DIRECT_STATUS})
    missing = ET.Element('node', {'text': 'host fixture pending'})
    dialog = ET.Element('node', {'resource-id': 'android:id/alertTitle'})

    def scenario(reads, *, expected, metrics=True, elapsed_per_read=0):
        clock, calls, observation = [0.0], [0], {}

        def read_ui():
            index = min(calls[0], len(reads) - 1)
            calls[0] += 1
            clock[0] += elapsed_per_read
            return reads[index]

        def sleep(seconds):
            clock[0] += seconds

        try:
            await_http_recovery(lambda: int(metrics), read_ui, observation,
                                now=lambda: clock[0], sleep=sleep)
        except AssertionError:
            if expected:
                raise AssertionError('Host recovery wait rejected an expected valid sequence') from None
        else:
            if not expected:
                raise AssertionError('Host recovery wait accepted an invalid or late sequence')
        if (observation['result'] == 'PASS') != expected:
            raise AssertionError('Host recovery result does not match its terminal verdict')
        serialized = json.dumps(observation)
        if DIRECT_STATUS in serialized or 'host fixture pending' in serialized or 'http' in serialized:
            raise AssertionError('Host recovery observations retained arbitrary UI text or URLs')
        return observation, calls[0]

    observation, count = scenario([[direct]], expected=True)
    if count != 2 or observation['consecutive_valid_reads'] != 2:
        raise AssertionError('Host recovery did not require two independent UI calls')
    observation, count = scenario([[missing], [direct]], expected=True)
    if count != 3:
        raise AssertionError('Host recovery did not wait past a transient missing status')
    observation, count = scenario([[direct], [missing], [direct]], expected=True)
    if count != 4:
        raise AssertionError('Host recovery did not reset consecutive confirmations after a mismatch')
    observation, count = scenario([[missing]], expected=False)
    if not observation['omitted_observations'] or len(observation['observations']) != 32:
        raise AssertionError('Host recovery observations are not bounded')
    observation, count = scenario([[direct]], expected=False, metrics=False)
    if count != 0:
        raise AssertionError('Host recovery read UI without fresh owned HTTP telemetry')
    scenario([[direct, dialog]], expected=False)
    scenario([[direct]], expected=False, elapsed_per_read=7.5)
    scenario([[direct]], expected=False, elapsed_per_read=15)
    web = ET.Element('node', {'class': 'android.webkit.WebView'})
    web.append(direct)
    scenario([native_nodes(web)], expected=False)


def button_filter_self_test():
    panel = ET.Element('node', {'class': 'android.widget.LinearLayout',
                              'resource-id': 'android:id/buttonPanel'})
    ack = ET.Element('node', {'class': 'android.widget.Button',
                            'resource-id': 'android:id/button1', 'text': '知道了'})
    false_action = ET.Element('node', {'class': 'android.widget.TextView',
                                     'resource-id': 'android:id/button2', 'text': 'fixture'})
    other = ET.Element('node', {'class': 'android.widget.Button',
                              'resource-id': 'android:id/button2', 'text': 'fixture extra action'})
    wrong_label = ET.Element('node', {'class': 'android.widget.Button',
                                    'resource-id': 'android:id/button1', 'text': 'fixture wrong label'})
    observation = dialog_button_observation([panel, ack, false_action])
    if observation['button_count'] != 1 or not acknowledge_only(observation):
        raise AssertionError('Host dialog filter incorrectly counts buttonPanel or a non-Button node as an action')
    if (acknowledge_only(dialog_button_observation([panel, ack, other]))
            or acknowledge_only(dialog_button_observation([panel, wrong_label]))
            or acknowledge_only(dialog_button_observation([panel]))):
        raise AssertionError('Host dialog action assertion accepts an extra action, wrong label, or absent acknowledgement')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', help='Actual emulator serial; physical devices are never accepted')
    parser.add_argument('--output-prefix', default='')
    parser.add_argument('--host-self-test', action='store_true',
                        help='Only generate/check local host fixtures; do not invoke ADB')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        parser.error('Output prefix must be a safe filename prefix')
    if not args.host_self_test and (not args.serial or not re.fullmatch(r'emulator-[0-9]+', args.serial)):
        parser.error('An emulator serial is required; physical devices are not supported')
    OUT.mkdir(parents=True, exist_ok=True)
    result = {'result': 'FAIL', 'checks': [], 'cases': [], 'host_self_test': args.host_self_test,
              'serial': args.serial if not args.host_self_test else None,
              'scope': 'Owned localhost TLS fixtures only; does not diagnose public sites or real proxy routes',
              'coverage_limits': ['Expired certificate is also self-signed; error categories are not isolated',
                                  'No production validation bypass, CA installation, or network/time setting changes',
                                  'Current browser tab ends on an owned localhost recovery page'],
              'settings_changed': False}
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial or 'not-used']
    fixture, reverse_ports, owned_dialog, verified_emulator = None, [], False, False
    dump_path = '/sdcard/lantern-certificate-smoke.xml'

    def adb(*parts):
        process = subprocess.run(base + list(parts), capture_output=True, timeout=30)
        if process.returncode:
            raise RuntimeError('ADB operation failed (' + '/'.join(parts[:2]) + '); private output omitted')
        return process.stdout

    def ui():
        for _ in range(3):
            try:
                adb('shell', 'uiautomator', 'dump', '--compressed', dump_path)
                return native_nodes(ET.fromstring(adb('exec-out', 'cat', dump_path)))
            except (RuntimeError, ET.ParseError):
                time.sleep(.2)
        raise AssertionError('Native hierarchy could not be read after three read-only attempts')

    def dialog_titles(nodes):
        return [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]

    def open_url(url):
        adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', url)

    def wait_no_dialog():
        end = time.monotonic() + 8
        while time.monotonic() < end:
            if not dialog_titles(ui()):
                return
        raise AssertionError('Owned certificate dialog did not dismiss')

    def control(marker):
        open_url('http://127.0.0.1:' + str(fixture.http.server_port) + '/control-' + marker)
        observation = {'phase': marker}
        result.setdefault('http_recovery_observations', []).append(observation)

        def read_metrics():
            with fixture.lock:
                return fixture.metrics.get(marker, 0)

        await_http_recovery(read_metrics, ui, observation)

    def passed(name):
        result['checks'].append(name)
        print('PASS: ' + name, flush=True)

    try:
        if args.host_self_test:
            button_filter_self_test()
            passed('native dialog filter excludes buttonPanel/non-Button nodes and rejects extra, wrong or absent actions')
            recovery_wait_self_test()
            passed('HTTP recovery requires telemetry and two fresh native confirmations before the total deadline')
            fixture = Fixture(datetime.now(timezone.utc))
            fixture.self_test()
            passed('host fixtures reject verified TLS, accept only controlled test-client TLS, and have correct dates')
        else:
            if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != b'1':
                raise AssertionError('Target is not an actual emulator; no browser navigation was attempted')
            verified_emulator = True
            # Read-only global proxy guards; no values are written or reported.
            for setting in ('http_proxy', 'global_http_proxy_host', 'global_proxy_pac_url'):
                value = adb('shell', 'settings', 'get', 'global', setting).decode('utf-8', 'replace').strip()
                if value not in ('', 'null', ':0', '0.0.0.0:0'):
                    raise AssertionError('Global proxy is configured; direct local TLS test was not attempted')
            adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity')
            nodes = ui()
            if dialog_titles(nodes):
                raise AssertionError('Existing native dialog detected; it was not dismissed')
            if not any(DIRECT_STATUS in n.get('text', '') for n in nodes):
                raise AssertionError('System networking with no active browser VPN could not be confirmed; settings untouched')
            for node in nodes:
                text = node.get('text', '')
                if re.match(r'https?://', text, re.I) and urlsplit(text).hostname not in ('localhost', '127.0.0.1'):
                    raise AssertionError('Current native address is not a localhost fixture; page was not replaced')
            epoch = int(adb('shell', 'date', '+%s').strip())
            reference = datetime.fromtimestamp(epoch, timezone.utc)
            fixture = Fixture(reference)
            fixture.self_test()
            passed('read-only preflight confirms actual emulator, system network and no configured global proxy')
            for server in fixture.servers:
                port = str(server.server_port)
                adb('reverse', 'tcp:' + port, 'tcp:' + port)
                reverse_ports.append(port)
            control('initial')
            passed('owned HTTP control renders and reports before certificate rejection tests')
            for case, detail in fixture.cases.items():
                before = fixture.snapshot(case)
                open_url('https://127.0.0.1:' + str(detail['server'].server_port) + '/reject-' + case)
                end = time.monotonic() + 20
                while time.monotonic() < end:
                    nodes = ui()
                    titles = dialog_titles(nodes)
                    if TITLE in titles:
                        if titles != [TITLE]:
                            raise AssertionError('More than one native dialog appeared during owned certificate test')
                        owned_dialog = True
                        break
                    if titles:
                        raise AssertionError('Unexpected native dialog appeared; it was not dismissed')
                    time.sleep(.15)
                else:
                    raise AssertionError('Owned certificate error did not produce the expected native dialog')
                details = '\n'.join(n.get('text', '') for n in nodes)
                diagnostics = {'host_present': '主机：127.0.0.1' in details,
                               'reason_present': '原因：' in details and any(r in details for r in REASONS),
                               'device_time_present': '设备时间：' in details and '无法读取' not in details,
                               'stopped_without_bypass_notice': '连接已停止，浏览器不会绕过证书错误。' in details}
                button_observation = dialog_button_observation(nodes)
                result.setdefault('native_button_observations', []).append(
                    {'case': case, **button_observation})
                if not acknowledge_only(button_observation):
                    raise AssertionError('Certificate dialog exposed an unexpected action instead of the acknowledge-only action')
                if not all(diagnostics.values()):
                    raise AssertionError('Certificate dialog omitted required native diagnostics')
                time.sleep(.4)
                after = fixture.snapshot(case)
                if after['tls_attempts'] <= before['tls_attempts'] or after['browser_http_requests'] != 0:
                    raise AssertionError('Browser did not contact owned TLS fixture or sent HTTP through a rejected certificate')
                record = {'case': case, 'diagnostics': diagnostics,
                          'new_tls_attempts': after['tls_attempts'] - before['tls_attempts'],
                          'new_server_observed_tls_rejections': after['tls_rejections'] - before['tls_rejections'],
                          'browser_http_requests': after['browser_http_requests'],
                          'acknowledge_only': True}
                result['cases'].append(record)
                passed(case + ' certificate is rejected before HTTP, with host/reason/time diagnostics and no bypass action')
                adb('shell', 'input', 'keyevent', '4')
                wait_no_dialog()
                owned_dialog = False
                control('after-' + case)
                if fixture.snapshot(case)['browser_http_requests'] != 0:
                    raise AssertionError('Rejected TLS fixture received a late HTTP request')
                record['dismiss_and_http_recovery'] = True
                passed(case + ' certificate dialog dismisses and ordinary local HTTP browsing recovers')
        result['result'] = 'PASS'
    except Exception as error:
        # Never copy ADB stderr, arbitrary native text, request URLs, or traces
        # into the report. All explicit assertion messages above are safe.
        result['error'] = str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__
    finally:
        cleanup_errors = []
        if owned_dialog and verified_emulator:
            try:
                if dialog_titles(ui()) == [TITLE]:
                    adb('shell', 'input', 'keyevent', '4')
                    wait_no_dialog()
            except Exception:
                cleanup_errors.append('dismiss only owned certificate dialog')
        if verified_emulator:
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
                cleanup_errors.append('stop fixtures and delete temporary certificate keys')
        if cleanup_errors:
            result['result'] = 'FAIL'
            result['cleanup_errors'] = cleanup_errors
        suffix = 'certificate-host-result.json' if args.host_self_test else 'certificate-result.json'
        (OUT / (args.output_prefix + suffix)).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'result': result['result'], 'checks': len(result['checks']),
                          'error': result.get('error'), 'cleanup_errors': cleanup_errors}, ensure_ascii=False), flush=True)
    if result['result'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
