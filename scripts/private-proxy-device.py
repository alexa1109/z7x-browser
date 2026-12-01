#!/usr/bin/env python3
"""Opt-in device steps with private subscription input and sanitized output.

Default mode is an offline plan; it does not invoke adb or make HTTP requests.
No URL, token, raw intent, UI hierarchy, subprocess output, or traceback is printed.
This tool never edits client databases and never assumes a handoff selects a profile.
"""
import argparse
import base64
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import urllib.parse
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / 'build/private'
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
CLIENT = 'com.follow.clash'
MANAGER = 'com.lantern.tvproxy'
PACKAGES = {CLIENT, MANAGER, 'com.lantern.tvbrowser'}
KEYS = {'UP': '19', 'DOWN': '20', 'LEFT': '21', 'RIGHT': '22',
        'CENTER': '23', 'BACK': '4', 'MENU': '82'}
ACTIONS = ('plan', 'handoff', 'manager-import', 'confirm-import', 'tap', 'keys',
           'start-vpn', 'status', 'open-manager', 'open-client')


class SafeError(Exception):
    pass


class SafeParser(argparse.ArgumentParser):
    def error(self, _message):
        raise SafeError('invalid_arguments_use_help')


def subscriptions(path):
    try:
        records = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(records, list) or not records:
            raise ValueError()
        for record in records:
            source = record['url']
            url = urllib.parse.urlsplit(source)
            if not isinstance(source, str) or source != source.strip() or url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password:
                raise ValueError()
        return records
    except Exception:
        raise SafeError('private_subscription_file_invalid') from None


def command(serial, *parts, stdin=None, timeout=35):
    try:
        result = subprocess.run([str(ADB), '-s', serial, *parts], input=stdin,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise SafeError('adb_timeout_no_raw_output_saved') from None
    except Exception:
        raise SafeError('adb_unavailable') from None
    if result.returncode:
        raise SafeError('adb_command_failed_no_raw_output_saved')
    return result.stdout


def remote(serial, parts):
    # Send secrets on stdin, never in a host process command line. Remote shell
    # quoting preserves ampersands, percent escapes, and query tokens verbatim.
    script = ' '.join(shlex.quote(part) for part in parts) + '\nexit\n'
    output = command(serial, 'shell', stdin=script.encode('utf-8'))
    if re.search(rb'(?:Error:|Exception|unable to resolve|not found)', output, re.I):
        raise SafeError('remote_action_rejected_no_raw_output_saved')


def foreground(serial):
    output = command(serial, 'shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
    match = re.search(r'mCurrentFocus=.*?\s([\w.]+)/', output)
    if not match:
        return 'unknown'
    return match.group(1) if match.group(1) in PACKAGES else 'other'


def ui(serial):
    temporary = '/sdcard/.lantern-private-' + uuid.uuid4().hex + '.xml'
    try:
        command(serial, 'shell', 'uiautomator', 'dump', '--compressed', temporary, timeout=20)
        raw = command(serial, 'exec-out', 'cat', temporary)
        return ET.fromstring(raw)
    except SafeError:
        raise
    except Exception:
        raise SafeError('ui_unavailable_do_not_guess_coordinates') from None
    finally:
        # UI may include the private subscription in the import confirmation.
        # Never save its raw XML or screenshots on the host.
        try:
            command(serial, 'shell', 'rm', '-f', temporary, timeout=5)
        except SafeError:
            pass


def ui_text(root):
    return '\n'.join(node.get(key, '') for node in root.iter('node')
                     for key in ('text', 'content-desc'))


def click_target(root, label):
    parents = {child: parent for parent in root.iter() for child in parent}
    targets = set()
    for node in root.iter('node'):
        if label not in (node.get('text'), node.get('content-desc')):
            continue
        target = node
        while target.get('clickable') != 'true' and target in parents:
            target = parents[target]
        if target.get('clickable') != 'true' or target.get('enabled') == 'false':
            continue
        numbers = list(map(int, re.findall(r'\d+', target.get('bounds', ''))))
        if len(numbers) == 4 and numbers[2] > numbers[0] and numbers[3] - numbers[1] >= 32:
            targets.add(((numbers[0] + numbers[2]) // 2, (numbers[1] + numbers[3]) // 2))
    if len(targets) != 1:
        raise SafeError('ui_label_missing_or_ambiguous_no_click_performed')
    return next(iter(targets))

def edit_fields(root):
    """Return visible manager EditText centers and text without exposing it."""
    # UIAutomator on Android 9 exposes an EditText hint through the `text`
    # attribute while the field is still empty. Treat the manager's two hints
    # as empty values; otherwise a fresh import is rejected before typing.
    empty_hints = {'配置名称', 'https://… 订阅地址'}
    fields = []
    for node in root.iter('node'):
        if node.get('class', '').endswith('EditText'):
            numbers = list(map(int, re.findall(r'\d+', node.get('bounds', ''))))
            if (len(numbers) != 4 or numbers[2] <= numbers[0] or
                    numbers[3] - numbers[1] < 24 or node.get('enabled') == 'false'):
                raise SafeError('manager_import_fields_not_safely_visible')
            value = node.get('text', '')
            if value in empty_hints:
                value = ''
            fields.append({'center': ((numbers[0] + numbers[2]) // 2,
                                      (numbers[1] + numbers[3]) // 2),
                           'text': value})
    if len(fields) != 2:
        raise SafeError('manager_import_expected_two_fields')
    return fields

def safe_input_url(source, text_input='android'):
    if text_input == 'accessibility':
        return source
    if text_input != 'android':
        raise SafeError('unsupported_text_input_method')
    # Android `input text` expands `%s` to a space. Reject it (including case
    # variants) rather than risk changing the subscription while injecting it.
    if (not source.isascii() or re.search(r'[^!-~]', source) or
            re.search(r'%s', source, re.I)):
        raise SafeError('manager_url_not_safely_representable_by_android_input')
    return source

def manager_import(serial, source, index, text_input='android'):
    source = safe_input_url(source, text_input)
    name = 'Private-Subscription-' + str(index)
    remote(serial, ['am', 'start', '-W', '-n', MANAGER + '/.ProxyActivity'])
    check_foreground(serial, MANAGER)
    # The projector sometimes reports the resumed activity before Android has
    # laid out its controls. Poll the exact label instead of guessing a
    # coordinate or clicking through an incomplete hierarchy.
    root = None
    for _ in range(6):
        check_foreground(serial, MANAGER)
        candidate = ui(serial)
        try:
            x, y = click_target(candidate, '\u6dfb\u52a0\u8ba2\u9605 URL')
            root = candidate
            break
        except SafeError:
            time.sleep(.2)
    if root is None:
        raise SafeError('manager_add_subscription_button_not_verified')
    tap_checked(serial, x, y, MANAGER)
    time.sleep(.35)

    root = ui(serial)
    if '\u6dfb\u52a0\u8ba2\u9605' not in ui_text(root):
        raise SafeError('manager_add_subscription_dialog_not_verified')
    fields = edit_fields(root)
    if any(field['text'] for field in fields):
        raise SafeError('manager_import_fields_not_empty')

    if text_input == 'accessibility':
        # The separately installed, self-targeted QA helper sets real native
        # EditText values with ACTION_SET_TEXT, bypassing IME transliteration.
        # Encoded private input still travels only over adb shell stdin.
        parts = ['am', 'instrument', '-w', '-r', '-e', 'exact_input_ack', 'true',
                 '-e', 'name64', base64.b64encode(name.encode('utf-8')).decode('ascii'),
                 '-e', 'source64', base64.b64encode(source.encode('utf-8')).decode('ascii'),
                 'com.lantern.tvproxy.inputqa/.TextInputInstrumentation']
        script = ' '.join(shlex.quote(part) for part in parts) + '\nexit\n'
        output = command(serial, 'shell', stdin=script.encode('utf-8'), timeout=40)
        if b'exact_fields_verified=true' not in output or b'INSTRUMENTATION_CODE: -1' not in output:
            raise SafeError('accessibility_input_not_verified')
        root = ui(serial)
        fields = edit_fields(root)
        if fields[0]['text'] != name or fields[1]['text'] != source:
            raise SafeError('manager_import_url_exact_match_failed')
        x, y = click_target(root, '\u5bfc\u5165')
        tap_checked(serial, x, y, MANAGER)
        return

    # Use a generated ASCII name. The URL itself is passed through a quoted
    # stdin shell command, never placed in the host adb process arguments.
    x, y = fields[0]['center']
    tap_checked(serial, x, y, MANAGER)
    remote(serial, ['input', 'text', name])
    fields = edit_fields(ui(serial))
    if fields[0]['text'] != name or fields[1]['text']:
        raise SafeError('manager_import_name_entry_not_verified')

    x, y = fields[1]['center']
    tap_checked(serial, x, y, MANAGER)
    remote(serial, ['input', 'text', source])
    root = ui(serial)
    fields = edit_fields(root)
    if fields[0]['text'] != name or fields[1]['text'] != source:
        raise SafeError('manager_import_url_exact_match_failed')
    x, y = click_target(root, '\u5bfc\u5165')
    # Recheck app foreground immediately before the state-changing click.
    tap_checked(serial, x, y, MANAGER)

def check_foreground(serial, expected=None):
    package = foreground(serial)
    if package not in PACKAGES or (expected and package != expected):
        raise SafeError('unexpected_foreground_no_click_performed')
    return package


def tap_checked(serial, x, y, expected):
    check_foreground(serial, expected)
    command(serial, 'shell', 'input', 'tap', str(x), str(y))


def self_test():
    secret = 'https://example.invalid/sub?token=a%2Bb&x=a+b&literal=%26%3D'
    if safe_input_url(secret) != secret:
        raise SafeError('self_test_android_input_roundtrip_failed')
    try:
        safe_input_url('https://example.invalid/?q=%s')
    except SafeError:
        pass
    else:
        raise SafeError('self_test_android_percent_s_rejection_failed')
    unicode_url = 'https://example.invalid/订阅?x=a%2Bb'
    if safe_input_url(unicode_url, 'accessibility') != unicode_url:
        raise SafeError('self_test_accessibility_input_changed_url')
    try:
        safe_input_url(unicode_url)
    except SafeError:
        pass
    else:
        raise SafeError('self_test_android_unicode_rejection_failed')
    field_tree = ET.fromstring('<hierarchy><node class="android.widget.EditText" text="Private-Subscription-1" enabled="true" bounds="[0,10][300,60]"/><node class="android.widget.EditText" text="https://example.invalid/a%2Bb?x=a+b" enabled="true" bounds="[0,60][300,120]"/></hierarchy>')
    fields = edit_fields(field_tree)
    if fields[0]['text'] != 'Private-Subscription-1' or fields[1]['text'] != 'https://example.invalid/a%2Bb?x=a+b':
        raise SafeError('self_test_manager_fields_failed')
    if fields[0]['center'] != (150, 35) or fields[1]['center'] != (150, 90):
        raise SafeError('self_test_manager_bounds_failed')
    hint_tree = ET.fromstring('<hierarchy><node class="android.widget.EditText" text="配置名称" enabled="true" bounds="[0,10][300,60]"/><node class="android.widget.EditText" text="https://… 订阅地址" enabled="true" bounds="[0,60][300,120]"/></hierarchy>')
    hint_fields = edit_fields(hint_tree)
    if any(field['text'] for field in hint_fields):
        raise SafeError('self_test_manager_hints_not_treated_as_empty')
    try:
        edit_fields(ET.fromstring('<hierarchy><node class="android.widget.EditText" enabled="true" bounds="[0,0][1,1]"/></hierarchy>'))
    except SafeError:
        pass
    else:
        raise SafeError('self_test_manager_ambiguous_fields_failed')
    link = 'clash://install-config?' + urllib.parse.urlencode({'url': secret})
    if urllib.parse.parse_qs(urllib.parse.urlsplit(link).query)['url'] != [secret]:
        raise SafeError('self_test_url_encoding_failed')
    if shlex.split('am start -d ' + shlex.quote(link)) != ['am', 'start', '-d', link]:
        raise SafeError('self_test_shell_quoting_failed')
    tree = ET.fromstring('<hierarchy><node clickable="true" enabled="true" bounds="[10,10][110,70]"><node text="Confirm" /></node></hierarchy>')
    if click_target(tree, 'Confirm') != (60, 40):
        raise SafeError('self_test_ui_selector_failed')
    try:
        click_target(tree, 'Absent')
    except SafeError:
        return {'result': 'PASS', 'checks': 11, 'device_commands_executed': 0}
    raise SafeError('self_test_ui_missing_label_failed')


def main():
    parser = SafeParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='plan', choices=ACTIONS)
    parser.add_argument('--subscriptions', type=Path, default=PRIVATE / 'subscriptions.json')
    parser.add_argument('--subscription', type=int, default=1, help='One-based entry index; source URLs are never command-line arguments')
    parser.add_argument('--serial', help='Explicit adb serial; omitted in offline preview')
    parser.add_argument('--text-input', choices=('android', 'accessibility'), default='android',
                        help='Explicitly opt in to the separately installed temporary accessibility QA helper')
    parser.add_argument('--execute', action='store_true', help='Opt in to device commands for this one action')
    parser.add_argument('--label', help='Exact visible UI label; no automatic guesses or coordinate fallbacks')
    parser.add_argument('--keys', help='Comma-separated UP,DOWN,LEFT,RIGHT,CENTER,BACK,MENU')
    parser.add_argument('--selected-confirmed', action='store_true', help='Operator has checked the intended profile is selected inside FlClash')
    parser.add_argument('--self-test', action='store_true', help='Synthetic encoding/selector checks; no subscription reads or adb commands')
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    records = subscriptions(args.subscriptions)
    if args.subscription < 1 or args.subscription > len(records):
        raise SafeError('subscription_index_out_of_range')
    result = {'action': args.action, 'subscription_index': args.subscription,
              'subscriptions_available': len(records), 'device_commands_executed': 0,
              'client_import_confirmed': False, 'client_selection_verified': False,
              'vpn_activation_verified': False, 'site_access_verified': False}
    if args.action == 'plan' or not args.execute:
        result.update(result='PREVIEW', requires_execute=True,
                      steps=(['open_manager', 'open_add_subscription_dialog',
                              'fill_generated_name_and_exact_url', 'verify_both_fields',
                              'click_import'] if args.action == 'manager-import' else
                             ['handoff', 'confirm_import_in_client', 'select_profile_in_client',
                              'start_vpn_with_system_authorization', 'verify_browser_network_and_site',
                              'update_existing_profile_in_client']))
        return result
    if not args.serial or not ADB.is_file():
        raise SafeError('explicit_serial_and_local_adb_required')
    source = records[args.subscription - 1]['url']
    if args.action == 'manager-import':
        manager_import(args.serial, source, args.subscription, args.text_input)
        result.update(result='MANAGER_IMPORT_REQUEST_SENT', manager_url_verified=True,
                      manager_import_verified=False,
                      next_step='check_manager_profile_saved_and_selected')
    elif args.action == 'handoff':
        link = 'clash://install-config?' + urllib.parse.urlencode({'url': source})
        remote(args.serial, ['am', 'start', '-W', '-a', 'android.intent.action.VIEW', '-d', link, '-p', CLIENT])
        result.update(result='REQUEST_SENT', next_step='confirm_import_then_select_in_client')
    elif args.action == 'confirm-import':
        check_foreground(args.serial, CLIENT)
        root = ui(args.serial)
        text = ui_text(root)
        if source not in text or not any(title in text for title in ('添加配置', 'Add profile', 'Add Profile')):
            raise SafeError('expected_private_import_dialog_not_verified')
        if not args.label:
            raise SafeError('exact_confirmation_label_required')
        x, y = click_target(root, args.label)
        tap_checked(args.serial, x, y, CLIENT)
        result.update(result='CONFIRMATION_CLICKED', next_step='wait_for_import_and_verify_target_profile')
    elif args.action == 'tap':
        expected_package = check_foreground(args.serial)
        if not args.label:
            raise SafeError('exact_ui_label_required')
        x, y = click_target(ui(args.serial), args.label)
        tap_checked(args.serial, x, y, expected_package)
        result.update(result='UI_CLICKED', next_step='verify_observed_result_in_client')
    elif args.action == 'keys':
        sequence = (args.keys or '').split(',')
        if not sequence or len(sequence) > 12 or any(key not in KEYS for key in sequence):
            raise SafeError('invalid_navigation_sequence')
        for key in sequence:
            check_foreground(args.serial)
            command(args.serial, 'shell', 'input', 'keyevent', KEYS[key])
            time.sleep(.2)
        result.update(result='KEYS_SENT', next_step='verify_observed_focus_or_action')
    elif args.action == 'start-vpn':
        if not args.selected_confirmed:
            raise SafeError('operator_must_verify_client_profile_selection_first')
        resolved = command(args.serial, 'shell', 'cmd', 'package', 'resolve-activity', '--brief',
                           '-a', CLIENT + '.action.START', '-p', CLIENT)
        if b'com.follow.clash/.QuickActionActivity' not in resolved:
            raise SafeError('public_start_action_unavailable_use_client_ui')
        remote(args.serial, ['am', 'start', '-W', '-a', CLIENT + '.action.START', '-p', CLIENT])
        result.update(result='START_REQUEST_SENT', next_step='complete_system_authorization_and_verify_network')
    elif args.action in ('open-manager', 'open-client'):
        component = MANAGER + '/.ProxyActivity' if args.action == 'open-manager' else CLIENT + '/.MainActivity'
        remote(args.serial, ['am', 'start', '-W', '-n', component])
        result.update(result='OPEN_REQUEST_SENT')
    elif args.action == 'status':
        package = foreground(args.serial)
        status = None
        if package == MANAGER:
            text = ui_text(ui(args.serial))
            if '本应用当前网络使用 VPN' in text:
                status = True
            elif '本应用当前网络未检测到 VPN' in text:
                status = False
        result.update(result='OBSERVED', foreground_package=package, manager_current_network_uses_vpn=status)
    result['device_commands_executed'] = True
    return result


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        print(json.dumps(main(), ensure_ascii=False))
    except SafeError as error:
        print(json.dumps({'result': 'STOPPED', 'reason': str(error)}, ensure_ascii=False))
        sys.exit(1)
    except KeyboardInterrupt:
        print('{"result":"STOPPED","reason":"cancelled"}')
        sys.exit(130)
    except Exception:
        print('{"result":"STOPPED","reason":"unexpected_error_no_raw_details_saved"}')
        sys.exit(1)
