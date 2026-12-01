#!/usr/bin/env python3
"""Verify proxy profile add, edit, refresh, and delete flows on an emulator."""
import http.server
import hashlib
import json
from pathlib import Path
import re
import subprocess
import threading
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
SERIAL = 'emulator-5584'
PROFILE_INDEX = '/data/user/0/com.lantern.tvproxy/files/profiles/profiles.json'
RESULT = ROOT / 'build/device-checks/proxy-profile-ui-result.json'
RESPONSES = {
    '/first': b'proxies:\n  - name: first-marker\n    type: ss\n',
    '/second': b'proxies:\n  - name: second-marker\n    type: ss\n',
    '/invalid': b'this is not a Clash configuration\n',
}
REQUESTS = []
CHECKS = []
TOKEN = 'QA' + format(time.time_ns() & 0xffffff, '06x')


def adb(*parts):
    return subprocess.check_output([str(ADB), '-s', SERIAL, *parts], stderr=subprocess.STDOUT, timeout=30)


def ui():
    adb('shell', 'uiautomator', 'dump', '--compressed', '/sdcard/proxy-profile-smoke.xml')
    return list(ET.fromstring(adb('exec-out', 'cat', '/sdcard/proxy-profile-smoke.xml')).iter('node'))


def center(node):
    points = list(map(int, re.findall(r'\d+', node.get('bounds', ''))))
    if len(points) != 4:
        raise RuntimeError('UI node has no screen bounds')
    return (points[0] + points[2]) // 2, (points[1] + points[3]) // 2


def click_node(node):
    x, y = center(node)
    adb('shell', 'input', 'tap', str(x), str(y))
    time.sleep(.5)


def click_text(value, *, exact=False, clickable=True):
    size = re.findall(r'(\d+)x(\d+)', adb('shell', 'wm', 'size').decode())[-1]
    width, height = map(int, size)
    for attempt in range(13):
        for node in ui():
            text = node.get('text', '')
            if (text == value if exact else value in text) and (not clickable or node.get('clickable') == 'true'):
                points = list(map(int, re.findall(r'\d+', node.get('bounds', ''))))
                if len(points) == 4 and points[2] > points[0] and points[3] - points[1] >= 32 and node.get('enabled') == 'true':
                    click_node(node)
                    return
        # Return to the top, then search the full TV page downward.
        start, end = (height // 3, height * 4 // 5) if attempt < 4 else (height * 4 // 5, height // 3)
        adb('shell', 'input', 'swipe', str(width * 3 // 4), str(start), str(width * 3 // 4), str(end), '180')
    raise RuntimeError('UI text not found: ' + value)


def wait_for(check, message, timeout=10):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if check():
                return
        except (subprocess.CalledProcessError, ET.ParseError):
            pass
        time.sleep(.2)
    raise RuntimeError(message)


def fields():
    return [node for node in ui() if node.get('class') == 'android.widget.EditText']


def type_field(index, value):
    nodes = fields()
    if len(nodes) <= index:
        raise RuntimeError('Expected editable field ' + str(index))
    click_node(nodes[index])
    adb('shell', 'input', 'text', value)
    time.sleep(.2)


def hide_keyboard():
    adb('shell', 'input', 'keyevent', '4')
    time.sleep(.25)


def scroll_top():
    width, height = map(int, re.findall(r'(\d+)x(\d+)', adb('shell', 'wm', 'size').decode())[-1])
    for _ in range(4):
        adb('shell', 'input', 'swipe', str(width * 3 // 4), str(height // 3), str(width * 3 // 4), str(height * 4 // 5), '180')


def profiles():
    try:
        raw = adb('exec-out', 'cat', PROFILE_INDEX).decode('utf-8')
    except subprocess.CalledProcessError:
        return []
    return json.loads(raw)


def profile_by_name(name):
    return next((p for p in profiles() if p.get('name') == name), None)


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    CHECKS.append(message)
    print('PASS:', message, flush=True)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        REQUESTS.append(self.path)
        body = RESPONSES.get(self.path, b'not found\n')
        self.send_response(200 if self.path in RESPONSES else 404)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


def cleanup_profile(name):
    try:
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvproxy/.ProxyActivity')
        click_text(name)
        click_text('删除选中配置')
        click_text('删除', exact=True)
        wait_for(lambda: profile_by_name(name) is None, 'cleanup did not complete')
    except Exception:
        pass


def main():
    global SERIAL
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', default=SERIAL)
    args = parser.parse_args()
    SERIAL = args.serial
    if not SERIAL.startswith('emulator-'):
        raise RuntimeError('Use a disposable emulator, not a physical device')
    if adb('shell', 'id', '-u').strip() != b'0':
        raise RuntimeError('This emulator smoke test needs adb root to inspect and clean its own test profile')
    installed_path = adb('shell', 'pm', 'path', 'com.lantern.tvproxy').decode().strip().removeprefix('package:')
    if not installed_path.startswith('/data/app/') or '\n' in installed_path:
        raise RuntimeError('Expected exactly one installed proxy APK')
    installed_sha = hashlib.sha256(adb('exec-out', 'cat', installed_path)).hexdigest()

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = 'http://127.0.0.1:' + str(port)
    reverse_added = False
    try:
        adb('reverse', 'tcp:' + str(port), 'tcp:' + str(port))
        reverse_added = True
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvproxy/.ProxyActivity')

        click_text('添加订阅 URL')
        wait_for(lambda: len(fields()) >= 2, 'add subscription dialog did not open')
        type_field(0, TOKEN)
        type_field(1, base_url + '/first')
        hide_keyboard()
        click_text('导入', exact=True)
        wait_for(lambda: profile_by_name(TOKEN) is not None and '/first' in REQUESTS, 'subscription import failed')
        click_text('稍后', exact=True)
        first = profile_by_name(TOKEN)
        first_yaml = adb('exec-out', 'cat', '/data/user/0/com.lantern.tvproxy/files/profiles/' + first['id'] + '.yaml')
        check(b'first-marker' in first_yaml, 'subscription URL imported and its configuration stored')

        # A deep link and URL with identical HTTP identity must reuse the saved record.
        RESPONSES['/first'] = b'proxies:\n  - name: repeated-marker\n    type: ss\n'
        click_text('添加订阅 URL')
        wait_for(lambda: len(fields()) >= 2, 'repeat import dialog did not open')
        type_field(0, TOKEN + 'Duplicate')
        import urllib.parse
        type_field(1, 'clashmeta://install-config?url=' + urllib.parse.quote(base_url + '/first', safe=''))
        hide_keyboard()
        click_text('导入', exact=True)
        wait_for(lambda: REQUESTS.count('/first') >= 2, 'repeat import was not requested')
        wait_for(lambda: b'repeated-marker' in adb('exec-out', 'cat', '/data/user/0/com.lantern.tvproxy/files/profiles/' + first['id'] + '.yaml'), 'repeat import did not replace saved bytes')
        check(profile_by_name(TOKEN + 'Duplicate') is None and profile_by_name(TOKEN)['id'] == first['id'], 'same URL via Clash Meta deep link reuses the existing profile ID')
        first_yaml = adb('exec-out', 'cat', '/data/user/0/com.lantern.tvproxy/files/profiles/' + first['id'] + '.yaml')

        adb('shell', 'am', 'force-stop', 'com.lantern.tvproxy')
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvproxy/.ProxyActivity')
        check(profile_by_name(TOKEN)['id'] == first['id'], 'import survives process restart')
        selected_xml = adb('exec-out', 'cat', '/data/user/0/com.lantern.tvproxy/shared_prefs/proxy-selection.xml')
        selected_node = ET.fromstring(selected_xml).find("string[@name='selected']")
        check(selected_node is not None and selected_node.text == first['id'], 'selected imported profile is durably stored across restart')

        click_text('编辑选中配置')
        wait_for(lambda: len(fields()) >= 2, 'profile edit dialog did not open')
        type_field(0, TOKEN + 'Bad')
        type_field(1, base_url + '/invalid')
        hide_keyboard()
        click_text('保存', exact=True)
        wait_for(lambda: '/invalid' in REQUESTS, 'edited URL was not requested')
        scroll_top()
        wait_for(lambda: any('配置内容不像' in n.get('text', '') for n in ui()), 'invalid edited URL did not report validation failure')
        unchanged = profile_by_name(TOKEN)
        check(unchanged is not None and unchanged['source'] == base_url + '/first', 'invalid edit preserves the previous subscription and profile name')
        old_yaml = adb('exec-out', 'cat', '/data/user/0/com.lantern.tvproxy/files/profiles/' + first['id'] + '.yaml')
        check(old_yaml == first_yaml, 'invalid edit preserves the previous configuration file byte-for-byte')

        click_text('编辑选中配置')
        wait_for(lambda: len(fields()) >= 2, 'second profile edit dialog did not open')
        type_field(0, TOKEN + 'Edited')
        type_field(1, base_url + '/second')
        hide_keyboard()
        click_text('保存', exact=True)
        wait_for(lambda: profile_by_name(TOKEN + 'Edited') is not None and '/second' in REQUESTS, 'valid profile edit did not save')
        edited = profile_by_name(TOKEN + 'Edited')
        new_yaml = adb('exec-out', 'cat', '/data/user/0/com.lantern.tvproxy/files/profiles/' + edited['id'] + '.yaml')
        check(edited['source'] == base_url + '/second' and b'second-marker' in new_yaml, 'valid edit updates the name, URL, and downloaded configuration')

        before_refresh = REQUESTS.count('/second')
        click_text('更新选中配置')
        wait_for(lambda: REQUESTS.count('/second') > before_refresh, 'refresh did not fetch the edited URL')
        check(True, 'refresh uses the newly saved subscription URL')
        # A valid update changes stored bytes; a later HTTP failure leaves them intact.
        RESPONSES['/second'] = b'proxies:\n  - name: refreshed-marker\n    type: ss\n'
        click_text('更新选中配置')
        config_path = '/data/user/0/com.lantern.tvproxy/files/profiles/' + edited['id'] + '.yaml'
        wait_for(lambda: b'refreshed-marker' in adb('exec-out', 'cat', config_path), 'refresh did not save the new configuration')
        refreshed = adb('exec-out', 'cat', config_path)
        check(b'refreshed-marker' in refreshed, 'refresh replaces the selected configuration bytes')
        before_failure = REQUESTS.count('/second')
        del RESPONSES['/second']
        click_text('更新选中配置')
        wait_for(lambda: REQUESTS.count('/second') > before_failure, 'failure test did not request subscription')
        scroll_top()
        wait_for(lambda: any('HTTP 404' in n.get('text', '') for n in ui()), 'HTTP failure did not report status')
        check(adb('exec-out', 'cat', config_path) == refreshed, 'HTTP 404 preserves the previous configuration byte-for-byte')

        # Handoff is tested separately from import success or VPN activation.
        click_text('交给客户端导入选中订阅')
        wait_for(lambda: re.search(r'mCurrentFocus=.*com.follow.clash/', adb('shell', 'dumpsys', 'window', 'windows').decode()) is not None, 'FlClash did not receive the import link')
        check(True, 'compatible FlClash package receives subscription handoff')
        # Do not wait for Flutter accessibility idle while it tries the deliberate 404.
        # This emulator-only test stops the receiver without importing or starting VPN.
        adb('shell', 'am', 'force-stop', 'com.follow.clash')
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvproxy/.ProxyActivity')
        check(any('尚未验证' in n.get('text', '') or '未检测到 VPN' in n.get('text', '') for n in ui()), 'fixed system status does not claim subscription handoff activated VPN')
        adb('shell', 'am', 'force-stop', 'com.lantern.tvproxy')
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvproxy/.ProxyActivity')

        click_text('删除选中配置')
        click_text('删除', exact=True)
        wait_for(lambda: profile_by_name(TOKEN + 'Edited') is None, 'profile delete did not remove the profile')
        check(True, 'profile deletion removes the test subscription')
        RESULT.parent.mkdir(parents=True, exist_ok=True)
        RESULT.write_text(json.dumps({'result': 'PASS', 'serial': SERIAL, 'checks': CHECKS,
                                      'requests': REQUESTS, 'apk_sha256': installed_sha}, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'result': 'PASS', 'serial': SERIAL, 'checks': CHECKS, 'requests': REQUESTS}, ensure_ascii=False), flush=True)
    finally:
        if profile_by_name(TOKEN) is not None or profile_by_name(TOKEN + 'Edited') is not None or profile_by_name(TOKEN + 'Bad') is not None:
            cleanup_profile(TOKEN)
            cleanup_profile(TOKEN + 'Edited')
            cleanup_profile(TOKEN + 'Bad')
        if reverse_added:
            adb('reverse', '--remove', 'tcp:' + str(port))
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        RESULT.parent.mkdir(parents=True, exist_ok=True)
        RESULT.write_text(json.dumps({'result': 'FAIL', 'serial': SERIAL, 'checks': CHECKS,
                                     'error': str(error)}, ensure_ascii=False, indent=2), encoding='utf-8')
        raise
