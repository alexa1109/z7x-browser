#!/usr/bin/env python3
"""Read-only Google configuration D-pad checks; actual emulators only.

Enters through MainActivity's menu, then cancels. Never enters values, saves,
logs in, revokes or sends network requests. No screenshots. All account/input
text is discarded during hierarchy decoding and is never retained in reports.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = 'com.lantern.tvbrowser'
LABELS = {'浏览工具', '收藏与记录', '浏览工具 · 收藏与记录',
          'Google 账号与收藏同步', '配置 Google OAuth 客户端', 'Google Cloud 客户端'}
CANONICAL_LABELS = {label.casefold(): label for label in LABELS}


def focused_browser_activity(raw):
    focus = [line for line in raw.splitlines() if re.match(r'^\s*mCurrentFocus\s*=', line)]
    if len(focus) != 1:
        return 'other'
    match = re.fullmatch(r'\s*mCurrentFocus\s*=\s*Window\{[^\s{}]+\s+u[0-9]+\s+'
                         r'([A-Za-z0-9_.]+)/([A-Za-z0-9_.$]+)\}\s*', focus[0])
    if not match or match[1] != PACKAGE:
        return 'other'
    for kind, name in (('main', 'MainActivity'), ('google', 'GoogleSyncActivity')):
        if match[2] in ('.' + name, PACKAGE + '.' + name):
            return kind
    return 'other'


def decode_ui(raw):
    nodes = []
    for source in ET.fromstring(raw).iter('node'):
        kind = source.get('class', '')
        # Do not inspect input values, hints, descriptions or account status.
        label = None if kind == 'android.widget.EditText' else source.get('text')
        nodes.append({'index': len(nodes), 'class': kind,
                      'bounds': source.get('bounds', ''),
                      'focused': source.get('focused') == 'true',
                      'selected': source.get('selected') == 'true',
                      'enabled': source.get('enabled') == 'true',
                      'resource_id': source.get('resource-id', ''),
                      # Android Button textAllCaps may uppercase ASCII parts.
                      # Match only this exact public allowlist; retain no other
                      # text, including status/account values.
                      'label': CANONICAL_LABELS.get(label.casefold()) if label else None})
    return nodes


def safe_view(nodes):
    return [{key: node[key] for key in ('index', 'class', 'bounds', 'focused')}
            for node in nodes if node['focused'] or
            node['class'] == 'android.widget.EditText' or
            node['resource_id'].endswith(('/button1', '/button2'))]


def center(node):
    box = list(map(int, re.findall(r'-?\d+', node['bounds'])))
    if len(box) != 4:
        raise AssertionError('Native focus bounds are missing')
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def config_controls(nodes):
    if not any(n['label'] == 'Google Cloud 客户端' for n in nodes):
        raise AssertionError('Expected owned Google configuration dialog')
    fields = [n for n in nodes if n['class'] == 'android.widget.EditText']
    footers = [n for n in nodes if n['resource_id'].endswith(('/button1', '/button2'))
               and n['class'] == 'android.widget.Button']
    if len(fields) != 2 or len(footers) != 2:
        raise AssertionError('Configuration must expose two inputs and two footer buttons')
    fields.sort(key=lambda n: (center(n)[1], n['index']))
    return fields, footers


def self_test():
    raw = ('<hierarchy><node class="android.widget.TextView" text="Google Cloud 客户端"/>'
           '<node class="android.widget.TextView" text="private-account@example.invalid"/>'
           '<node class="android.widget.EditText" text="private-client-value" '
           'content-desc="private-secret" bounds="[0,10][100,30]" focused="true"/>'
           '<node class="android.widget.EditText" text="private-secret" bounds="[0,40][100,60]"/>'
           '<node class="android.widget.Button" resource-id="android:id/button1" bounds="[60,80][100,100]"/>'
           '<node class="android.widget.Button" resource-id="android:id/button2" bounds="[0,80][50,100]"/>'
           '</hierarchy>').encode('utf-8')
    nodes = decode_ui(raw)
    assert 'private-' not in json.dumps(nodes)
    upper = decode_ui(raw.replace('Google Cloud'.encode(), b'GOOGLE CLOUD'))
    assert upper[0]['label'] == 'Google Cloud 客户端'
    button = decode_ui(('<hierarchy><node class="android.widget.Button" '
                        'text="配置 GOOGLE OAUTH 客户端"/></hierarchy>').encode())
    assert button[0]['label'] == '配置 Google OAuth 客户端'
    fields, footers = config_controls(nodes)
    assert fields[0]['focused'] and len(footers) == 2
    assert set(safe_view(nodes)[0]) == {'index', 'class', 'bounds', 'focused'}
    assert center(footers[0])[0] > center(footers[1])[0]
    print('PASS: sanitized hierarchy, input order, footer geometry and safe report mock')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial')
    parser.add_argument('--output-prefix', default='')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.serial or not re.fullmatch(r'emulator-[0-9]+', args.serial):
        parser.error('--serial must name an actual Android emulator')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        parser.error('output prefix must be a safe filename prefix')
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial]
    dump = '/sdcard/google-config-qa-' + uuid.uuid4().hex + '.xml'
    result = {'serial': args.serial, 'result': 'FAIL', 'checks': [], 'observations': [],
              'coverage_limits': ['emulator native UI only; no real OAuth or Drive roundtrip',
                                  'no values entered, saved, logged, photographed or revoked']}
    last_nodes = []
    verified = entered = opened_menu = False

    def adb(*parts):
        done = subprocess.run(base + list(parts), capture_output=True, timeout=35)
        if done.returncode:
            raise RuntimeError('ADB operation failed (output withheld)')
        return done.stdout

    def activity():
        # Android 11's window-windows subcommand can omit global focus.
        raw = adb('shell', 'dumpsys', 'window').decode('utf-8', 'replace')
        return focused_browser_activity(raw)

    def ui():
        nonlocal last_nodes
        for attempt in range(3):
            try:
                adb('shell', 'rm', '-f', dump)
                adb('shell', 'uiautomator', 'dump', '--compressed', dump)
                last_nodes = decode_ui(adb('exec-out', 'cat', dump))
                return last_nodes
            except ET.ParseError:
                if attempt == 2:
                    raise AssertionError('Native hierarchy remained unreadable')
                time.sleep(.2)
            finally:
                adb('shell', 'rm', '-f', dump)

    def record(stage, nodes):
        result['observations'].append({'stage': stage, 'controls': safe_view(nodes)})

    def key(code):
        if activity() not in ('main', 'google'):
            raise AssertionError('Browser lost foreground; no key was sent')
        adb('shell', 'input', 'keyevent', str(code))

    def wait_label(label):
        end = time.monotonic() + 10
        while time.monotonic() < end:
            nodes = ui()
            if any(n['label'] == label for n in nodes):
                return nodes
            time.sleep(.2)
        raise AssertionError('Expected public native UI did not appear')

    def find_configuration_button():
        # ScrollView may initially omit below-fold controls from accessibility.
        # Only Down may reveal them; never confirm an unobserved target.
        for _ in range(9):
            if activity() != 'google':
                raise AssertionError('Google screen did not acquire foreground')
            nodes = ui()
            if any(n['label'] == '配置 Google OAuth 客户端' for n in nodes):
                return
            if any(n['resource_id'].endswith('/alertTitle') or
                   n['class'] == 'android.widget.EditText' for n in nodes):
                raise AssertionError('Unexpected dialog while seeking configuration button')
            record('reveal public configuration button with Down', nodes)
            key(20)
        raise AssertionError('Configuration button was not visible after bounded D-pad scrolling')

    def activate(label):
        for _ in range(16):
            nodes = ui()
            candidates = [n for n in nodes if n['label'] == label and n['enabled']]
            focus = [n for n in nodes if n['focused'] and
                     n['class'] in ('android.widget.Button', 'android.widget.TextView',
                                    'android.widget.CheckedTextView')]
            if not focus:
                focus = [n for n in nodes if n['selected'] and n['class'] in
                         ('android.widget.TextView', 'android.widget.CheckedTextView')]
            record('navigate public native control', nodes)
            if len(candidates) != 1:
                raise AssertionError('Expected public control missing or ambiguous')
            if focus and focus[-1]['index'] == candidates[0]['index']:
                key(23)
                return
            if not focus:
                key(20)
            else:
                key(20 if center(candidates[0])[1] > center(focus[-1])[1] else 19)
        raise AssertionError('D-pad could not reach the public control')

    def form_step(code, stage, wanted):
        key(code)
        nodes = ui()  # Independent fresh hierarchy after every key action.
        fields, footers = config_controls(nodes)
        record(stage, nodes)
        active = [n for n in fields + footers if n['focused']]
        expected = fields[wanted:wanted + 1] if isinstance(wanted, int) else footers
        if len(active) != 1 or active[0]['index'] not in [n['index'] for n in expected]:
            raise AssertionError('Configuration D-pad focus transition failed: ' + stage)
        return active[0], fields, footers

    def passed(label):
        result['checks'].append(label)
        print('PASS: ' + label, flush=True)

    def cancel_owned_configuration():
        # First Back can dismiss the IME instead of the dialog. Observe before
        # and after each of at most two Back actions; never Back an unknown
        # window or continue sending keys after the owned title disappears.
        for _ in range(2):
            if activity() != 'google':
                raise AssertionError('Unexpected foreground while cancelling configuration')
            nodes = ui()
            titles = [n for n in nodes if n['resource_id'].endswith('/alertTitle')]
            if not titles:
                return
            if len(titles) != 1 or titles[0]['label'] != 'Google Cloud 客户端':
                raise AssertionError('Unknown dialog; no configuration cancel key was sent')
            record('owned configuration before cancel Back', nodes)
            key(4)
            nodes = ui()
            record('owned configuration after cancel Back', nodes)
            if activity() != 'google':
                raise AssertionError('Unexpected foreground after configuration cancel Back')
            titles = [n for n in nodes if n['resource_id'].endswith('/alertTitle')]
            if not titles:
                return
            if len(titles) != 1 or titles[0]['label'] != 'Google Cloud 客户端':
                raise AssertionError('Unknown dialog appeared while cancelling configuration')
        raise AssertionError('Owned configuration remained after two observed Back actions')

    try:
        if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != b'1':
            raise AssertionError('Not an actual emulator; no UI action was attempted')
        verified = True
        adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity')
        if activity() != 'main':
            raise AssertionError('Main browser did not acquire foreground')
        nodes = ui()
        if any(n['resource_id'].endswith('/alertTitle') for n in nodes):
            raise AssertionError('Existing dialog detected; no menu action was attempted')
        key(82)
        opened_menu = True
        wait_label('浏览工具')
        activate('收藏与记录')
        wait_label('浏览工具 · 收藏与记录')
        activate('Google 账号与收藏同步')
        # This exact, observed menu action owns any ensuing Google screen even
        # if a later hierarchy read or foreground confirmation fails.
        entered = True
        find_configuration_button()
        if activity() != 'google':
            raise AssertionError('Google screen did not acquire foreground')
        opened_menu = False
        activate('配置 Google OAuth 客户端')
        nodes = wait_label('Google Cloud 客户端')
        fields, footers = config_controls(nodes)
        record('configuration opened', nodes)
        passed('configuration reached through real browser menu without direct non-exported launch')
        # Initial focus can legitimately vary by platform. Reach the first
        # input using real Up keys before testing the required transitions.
        for _ in range(3):
            if fields[0]['focused']:
                break
            key(19)
            nodes = ui()
            fields, footers = config_controls(nodes)
            record('reach first input with Up', nodes)
        if not fields[0]['focused']:
            raise AssertionError('First configuration field is not D-pad reachable')
        passed('configuration exposes two input fields and two native footer buttons')
        form_step(21, 'ID left retains input focus', 0)
        form_step(22, 'ID right retains input focus', 0)
        form_step(20, 'ID down reaches secret', 1)
        form_step(21, 'secret left retains input focus', 1)
        form_step(22, 'secret right retains input focus', 1)
        passed('left and right preserve both input fields for caret movement')
        form_step(19, 'secret up reaches ID', 0)
        form_step(20, 'ID down returns to secret', 1)
        passed('D-pad traverses both inputs in each vertical direction')
        active, fields, footers = form_step(20, 'secret down reaches footer', 'footer')
        other = next(n for n in footers if n['index'] != active['index'])
        direction = 22 if center(other)[0] > center(active)[0] else 21
        other_active, _, _ = form_step(direction, 'horizontal footer navigation', 'footer')
        if other_active['index'] != other['index']:
            raise AssertionError('Both native footer buttons must be reachable')
        form_step(19, 'footer up returns to secret', 1)
        passed('both footer buttons are reachable and Up returns to secret without activation')
        cancel_owned_configuration()
        nodes = ui()
        if activity() != 'google' or any(n['label'] == 'Google Cloud 客户端' for n in nodes):
            raise AssertionError('Back did not cancel the owned configuration dialog')
        passed('Back cancels configuration without saving or sending a network request')
        key(4)
        if activity() != 'main':
            raise AssertionError('Back did not return to the original main browser')
        entered = False
        passed('Google screen returns to the original main Activity')
        result['result'] = 'PASS'
    except Exception as error:
        result['error'] = str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__
        result['failure_controls'] = safe_view(last_nodes)
    finally:
        cleanup_errors = []
        if verified:
            try:
                current = activity()
                nodes = ui() if current in ('main', 'google') else []
                if current == 'google' and entered:
                    cancel_owned_configuration()
                    if activity() != 'google':
                        raise AssertionError('Unexpected foreground during cleanup')
                    key(4)
                    if activity() != 'main':
                        raise AssertionError('Main browser was not restored')
                elif current == 'main' and opened_menu:
                    if not any(n['label'] in ('浏览工具', '浏览工具 · 收藏与记录') and
                               n['resource_id'].endswith('/alertTitle') for n in nodes):
                        raise AssertionError('Unknown browser dialog; no cleanup key was sent')
                    key(4)
                    if any(n['resource_id'].endswith('/alertTitle') for n in ui()):
                        raise AssertionError('Owned menu did not close')
                elif current != 'main':
                    raise AssertionError('Foreign foreground; no cleanup key was sent')
                result['original_main_activity_restored'] = True
            except Exception:
                cleanup_errors.append('close only owned dialog and return to main browser')
            try:
                adb('shell', 'rm', '-f', dump)
            except Exception:
                cleanup_errors.append('remove temporary hierarchy dump')
        if cleanup_errors:
            result['result'] = 'FAIL'
        result['cleanup_errors'] = cleanup_errors
        out = ROOT / 'build/device-checks' / (args.output_prefix + 'google-config-result.json')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'result': result['result'], 'checks': len(result['checks']),
                          'cleanup_errors': cleanup_errors}), flush=True)
    if result['result'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
