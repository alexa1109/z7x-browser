#!/usr/bin/env python3
"""Native four-pane fullscreen-owner lifecycle regression, emulator by default.

A fixture user gesture opens a window.open child. The child requests div
fullscreen and closes itself on a timer while it owns fullscreen. Native grid
restoration, a closed child and a live unchanged opener are required. A second
user popup must reuse the pane and enter/exit another fullscreen session.
No video decoding, JS injection, private app files or preferences are used.
--self-test uses no ADB, HTTP listener or file writes. UI execution requires
an explicit emulator serial and --disposable-emulator-page. Physical IPv4 ADB
targets require both --physical-device and --disposable-device-page. The
selected target page is intentionally replaced by an owned localhost fixture.
"""
import argparse
import hashlib
import http.server
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
PACKAGE = 'com.lantern.tvbrowser'
ROLES = ('launch', 'opener', 'child1', 'child2')
TITLES = {role: 'Fullscreen ' + role for role in ROLES}
OPEN = 'Fixture open child'
AUTO = 'Fixture fullscreen auto-close'
RETURN = 'Fixture fullscreen return'
PROBE = 'Fixture layout probe'
SELECT_HINT = '选窗：方向键切换 · 确认进入 / 新建 · 菜单键操作 · 返回单窗口'
ACTIVE_HINT = '窗口 {slot} 操作中 · 返回键选窗 · 菜单 / 长按确认：工具'
KNOWN_DIALOGS = ('浏览工具', '浏览工具 · 网页与窗口',
                 '窗口 1 · 四窗口工具', '窗口 1 · 网址 / 搜索')
DOC_ID = re.compile(r'[0-9]+-[0-9a-f]{1,20}\Z')
MAX_BODY = 8192

HTML = r'''<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title><style>
html,body{margin:0;background:#142631;color:white;font:18px sans-serif}
button{display:block;font:inherit;padding:12px;margin:10px;min-height:44px}
#box{background:#196582;color:white;padding:10px;min-height:60px}
#box:fullscreen,#box:-webkit-full-screen{width:100%;height:100%;box-sizing:border-box}
</style></head><body><div id="content"></div><div id="box">Fullscreen lifecycle fixture</div>
<script>
(function(){'use strict';
var run=__RUN__,role=__ROLE__,base=__BASE__,closeDelay=__CLOSE_DELAY__,
 id=String(Date.now())+'-'+Math.floor(Math.random()*0xffffffffff).toString(16),
 sequence=0,child=null,openCount=0,popupBlocked=false,requested=0,entries=0,exits=0,
 closeRequested=false,layoutClicks=0,closeTimer=null,lastFullscreen=false,
 childMessage='none',childMessageRole='none',requestError='none';
var content=document.getElementById('content'),box=document.getElementById('box');
function fullscreen(){return !!(document.fullscreenElement||document.webkitFullscreenElement);}
function notify(kind){try{if(window.opener)window.opener.postMessage({run:run,role:role,kind:kind},location.origin);}catch(e){}}
function report(){var s={run:run,role:role,docId:id,sequence:++sequence,ready:document.readyState,
 fullscreen:fullscreen(),requests:requested,entries:entries,exits:exits,
 closeRequested:closeRequested,openerPresent:!!window.opener,openCount:openCount,
 childClosed:!!child&&child.closed,popupBlocked:popupBlocked,layoutClicks:layoutClicks,
 childMessage:childMessage,childMessageRole:childMessageRole,requestError:requestError};
 try{var x=new XMLHttpRequest();x.open('POST',base+'metrics');x.send(JSON.stringify(s));}catch(e){}}
function changed(){var active=fullscreen();
 if(active&&!lastFullscreen){entries++;notify('entered');
  if(role==='child1'&&closeTimer===null)closeTimer=setTimeout(function(){
   closeRequested=true;notify('closing');report();setTimeout(function(){window.close();},250);
  },closeDelay);
 }
 if(!active&&lastFullscreen){exits++;notify('exited');}
 lastFullscreen=active;report();
}
document.addEventListener('fullscreenchange',changed);
document.addEventListener('webkitfullscreenchange',changed);
window.addEventListener('message',function(e){
 if(e.origin!==location.origin||!e.data||e.data.run!==run)return;
 if(['child1','child2'].indexOf(e.data.role)<0||['entered','exited','closing'].indexOf(e.data.kind)<0)return;
 childMessage=e.data.kind;childMessageRole=e.data.role;report();
});
function enter(){requested++;requestError='none';
 var method=box.requestFullscreen||box.webkitRequestFullscreen;
 if(!method){requestError='unsupported';report();return;}
 try{var p=method.call(box);if(p&&p.catch)p.catch(function(){requestError='rejected';report();});}
 catch(e){requestError='threw';}report();
}
if(role==='opener'){
 content.innerHTML='<button id="open">Fixture open child</button>';
 document.getElementById('open').onclick=function(){
  if(openCount>=2){popupBlocked=true;report();return;}
  openCount++;child=window.open(base+'child'+openCount,'_blank');popupBlocked=!child;report();
 };
}else if(role==='child1'||role==='child2'){
 content.innerHTML='<button id="enter">'+(role==='child1'?'Fixture fullscreen auto-close':'Fixture fullscreen return')+'</button>'
  +'<button id="probe">Fixture layout probe</button>';
 document.getElementById('enter').onclick=enter;
 document.getElementById('probe').onclick=function(){layoutClicks++;report();};
}else content.textContent='Local fullscreen lifecycle launcher';
setInterval(report,150);report();
})();</script></body></html>'''


class Failure(RuntimeError):
    """Only static, non-private failure reasons are persisted."""


def emulator_serial(value):
    return isinstance(value, str) and re.fullmatch(r'emulator-[0-9]{1,6}', value) is not None


def physical_serial(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9.]+:[0-9]{1,5}', value):
        return False
    host, port = value.rsplit(':', 1)
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.version == 4 and 0 < int(port) <= 65535


def target_kind(serial, physical_opt_in):
    if physical_opt_in:
        return 'physical' if physical_serial(serial) else None
    return 'emulator' if emulator_serial(serial) else None


def target_preflight(kind, adb_state, qemu):
    return adb_state == b'device' and (kind == 'emulator' and qemu == b'1'
                                     or kind == 'physical' and qemu in (b'', b'0'))


def safe_int(value, maximum=1_000_000_000):
    return type(value) is int and 0 <= value <= maximum


def sanitize_metrics(value, run):
    if not isinstance(value, dict) or value.get('run') != run or value.get('role') not in ROLES:
        return None
    if not isinstance(value.get('docId'), str) or not DOC_ID.fullmatch(value['docId']):
        return None
    numbers = ('sequence', 'requests', 'entries', 'exits', 'openCount', 'layoutClicks')
    booleans = ('fullscreen', 'closeRequested', 'openerPresent', 'childClosed', 'popupBlocked')
    if (any(not safe_int(value.get(k)) for k in numbers)
            or any(type(value.get(k)) is not bool for k in booleans)
            or value.get('ready') not in ('loading', 'interactive', 'complete')
            or value.get('childMessage') not in ('none', 'entered', 'exited', 'closing')
            or value.get('childMessageRole') not in ('none', 'child1', 'child2')
            or value.get('requestError') not in ('none', 'unsupported', 'rejected', 'threw')):
        return None
    keys = ('role', 'docId', 'ready', 'childMessage', 'childMessageRole', 'requestError') + numbers + booleans
    return {k: value[k] for k in keys}


def fixture_response(method, path, run, close_delay):
    base = '/' + run + '/'
    if method not in ('GET', 'HEAD'):
        return 405, b''
    if path not in tuple(base + role for role in ROLES):
        return 404, b''
    role = path[len(base):]
    text = HTML.replace('__TITLE__', TITLES[role]).replace('__RUN__', json.dumps(run))
    text = text.replace('__ROLE__', json.dumps(role)).replace('__BASE__', json.dumps(base))
    text = text.replace('__CLOSE_DELAY__', str(close_delay))
    return 200, b'' if method == 'HEAD' else text.encode('utf-8')


def native_nodes(root):
    parents = {id(child): node for node in root.iter() for child in node}
    result = []
    for node in root.iter('node'):
        ancestor = node
        while ancestor is not None and not ancestor.get('class', '').endswith('WebView'):
            ancestor = parents.get(id(ancestor))
        if ancestor is None:
            result.append(node)
    return result


def layout_observation(root):
    """Known native labels only; DOM lookalikes and arbitrary UI are omitted."""
    nodes = native_nodes(root)
    labels = [n.get('text', '') for n in nodes]
    slots, empty = set(), set()
    allowed_titles = tuple(TITLES.values()) + ('空闲',)
    unexpected = False
    for text in labels:
        match = re.fullmatch(r'窗口 ([1-4]) · (.*)', text)
        if match and not text.endswith(('四窗口工具', '网址 / 搜索')):
            if match[2] not in allowed_titles:
                unexpected = True
            else:
                slots.add(int(match[1]))
                if match[2] == '空闲':
                    empty.add(int(match[1]))
    hint = SELECT_HINT in labels or any(ACTIVE_HINT.format(slot=i) in labels for i in range(1, 5))
    return {'caption_slots': sorted(slots), 'empty_slots': sorted(empty),
            'hint_visible': hint, 'unexpected_caption': unexpected,
            'grid_visible': slots == {1, 2, 3, 4} and hint and not unexpected}


def fullscreen_native_observed(observed):
    return not observed['caption_slots'] and not observed['hint_visible'] and not observed['unexpected_caption']


def fresh_same_document(before, after):
    return bool(before and after and before.get('docId') == after.get('docId')
                and after.get('sequence', -1) > before.get('sequence', -1)
                and after.get('ready') == 'complete')


def fixture_ready(state, now):
    return (state.get('ready') == 'complete'
            and 0 <= now - state.get('received', -10) <= 3)


def owner_close_observed(before, parent, child, now):
    return (fresh_same_document(before, parent) and parent.get('openCount') == 1
            and parent.get('childClosed') is True and child.get('closeRequested') is True
            and now - child.get('received', now) >= 1.2)


def bounds(node):
    match = re.fullmatch(r'\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\]', node.get('bounds', ''))
    if not match:
        raise Failure('known_ui_target_has_no_bounds')
    left, top, right, bottom = map(int, match.groups())
    if right <= left or bottom <= top:
        raise Failure('known_ui_target_is_not_visible')
    return left, top, right, bottom


def host_self_test():
    checks = []

    def check(name, condition):
        if not condition:
            raise Failure('host_self_test_' + name)
        checks.append(name)

    check('explicit_emulator_serial', emulator_serial('emulator-5584'))
    check('physical_serial_refused', not any(emulator_serial(x) for x in (None, '', '192.0.2.1:5555', 'emulator-5584;echo')))
    check('physical_requires_optin', target_kind('192.0.2.1:5555', False) is None)
    check('physical_optin_explicit_ipv4', target_kind('192.0.2.1:5555', True) == 'physical')
    check('physical_optin_emulator_refused', target_kind('emulator-5584', True) is None)
    check('physical_optin_malformed_refused', not any(physical_serial(x) for x in (
        None, '', '192.0.2.256:5555', '192.0.2.1:0', '192.0.2.1:65536', '192.0.2.1:5555;echo')))
    check('emulator_requires_actual_emulator', target_preflight('emulator', b'device', b'1')
          and not target_preflight('emulator', b'device', b''))
    check('physical_refuses_actual_emulator', target_preflight('physical', b'device', b'')
          and not target_preflight('physical', b'device', b'1'))
    check('offline_target_refused', not target_preflight('physical', b'offline', b''))
    run = 'qa-fullscreen-0123456789ab'
    state = {'run': run, 'role': 'opener', 'docId': '1234-abcd', 'sequence': 1, 'ready': 'complete',
             'requests': 0, 'entries': 0, 'exits': 0, 'openCount': 1, 'layoutClicks': 0,
             'fullscreen': False, 'closeRequested': False, 'openerPresent': False,
             'childClosed': True, 'popupBlocked': False, 'childMessage': 'none',
             'childMessageRole': 'none', 'requestError': 'none', 'private_text': 'omitted'}
    cleaned = sanitize_metrics(state, run)
    check('bounded_allowlist', cleaned is not None and 'private_text' not in cleaned and 'run' not in cleaned)
    check('foreign_run_refused', sanitize_metrics(state, 'another-run') is None)
    check('arbitrary_role_refused', sanitize_metrics(dict(state, role='https://example.invalid/private'), run) is None)
    check('boolean_sequence_refused', sanitize_metrics(dict(state, sequence=True), run) is None)
    check('arbitrary_error_refused', sanitize_metrics(dict(state, requestError='private text'), run) is None)
    code, body = fixture_response('GET', '/' + run + '/child1', run, 12000)
    check('local_child_route', code == 200 and b'window.close()' in body and b'webkitRequestFullscreen' in body)
    check('user_gesture_popup', b"document.getElementById('open').onclick" in body and b'window.open(base+' in body)
    check('no_decoder_dependency', b'<video' not in body and b'.play(' not in body)
    check('unknown_route_refused', fixture_response('GET', '/other', run, 12000)[0] == 404)
    check('head_has_no_body', fixture_response('HEAD', '/' + run + '/opener', run, 12000) == (200, b''))
    root = ET.Element('hierarchy')
    for i in range(1, 5):
        ET.SubElement(root, 'node', {'class': 'android.widget.TextView', 'text': '窗口 ' + str(i) + ' · 空闲'})
    ET.SubElement(root, 'node', {'class': 'android.widget.TextView', 'text': SELECT_HINT})
    check('native_grid_known_labels', layout_observation(root)['grid_visible'])
    web = ET.Element('hierarchy'); parent = ET.SubElement(web, 'node', {'class': 'android.webkit.WebView'})
    for node in root:
        ET.SubElement(parent, 'node', dict(node.attrib))
    check('dom_native_label_spoof_refused', not layout_observation(web)['grid_visible'])
    check('native_fullscreen_requires_hidden_layout', fullscreen_native_observed(layout_observation(web))
          and not fullscreen_native_observed(layout_observation(root)))
    newer = dict(cleaned, sequence=2)
    check('fresh_opener_identity', fresh_same_document(cleaned, newer) and not fresh_same_document(cleaned, dict(newer, docId='9999-ffff')))
    check('fixture_ready_requires_complete', not fixture_ready({'ready': 'loading', 'received': 10}, 10.1))
    check('fixture_ready_requires_fresh', not fixture_ready({'ready': 'complete', 'received': 10}, 14))
    check('fixture_ready_accepts_live_complete', fixture_ready({'ready': 'complete', 'received': 10}, 10.1))
    child = {'closeRequested': True, 'received': 10}
    check('owner_close_requires_quiet_child', owner_close_observed(cleaned, newer, child, 12)
          and not owner_close_observed(cleaned, newer, child, 10.5)
          and not owner_close_observed(cleaned, dict(newer, childClosed=False), child, 12))
    check('bounds_come_from_known_node', bounds(ET.Element('node', {'bounds': '[10,20][90,80]'})) == (10, 20, 90, 80))
    print(json.dumps({'result': 'PASS', 'checks': len(checks), 'check_names': checks,
                      'device_commands_executed': 0, 'network_listeners_created': 0, 'files_written': 0}))


def execute(args):
    kind = target_kind(args.serial, args.physical_device)
    result = {'result': 'FAIL', 'serial': args.serial, 'checks': [],
              'physical_device': kind == 'physical',
              'scope': 'Native div-fullscreen owner lifecycle only; no video decoding, subscriptions, all-node or general device acceptance.',
              'selected_target_page_disposable': True,
              'selected_emulator_page_disposable': kind == 'emulator', 'navigation_mode_changed': False,
              'video_decoding_tested': False}
    base = [str(ADB), '-s', args.serial]
    run = 'qa-fullscreen-' + hashlib.sha256(str(time.time_ns()).encode()).hexdigest()[:12]
    dump = '/sdcard/' + run + '.xml'
    seen, lock = {}, threading.Lock()
    server = None
    reverse_added = verified = fixture_loaded = False
    last_layout = None
    output = ROOT / 'build/device-checks' / (args.output_prefix + 'four-window-fullscreen-result.json')

    def adb(*parts):
        completed = subprocess.run(base + list(parts), capture_output=True, timeout=30)
        if completed.returncode:
            raise Failure('adb_operation_failed')
        return completed.stdout

    def foreground(activity):
        data = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
        match = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', data)
        return bool(match and re.search(r'\bcom\.lantern\.tvbrowser/(?:com\.lantern\.tvbrowser\.)?\.?'+activity+r'\b', match[1]))

    def require_foreground(activity):
        if not foreground(activity):
            raise Failure('expected_browser_activity_not_foreground')

    def key(code, activity):
        require_foreground(activity)
        adb('shell', 'input', 'keyevent', str(code))
        time.sleep(.12)

    def ui(activity):
        require_foreground(activity)
        for _ in range(3):
            try:
                adb('shell', 'uiautomator', 'dump', '--compressed', dump)
                raw = adb('exec-out', 'cat', dump)
                root = ET.fromstring(raw)
                if root.tag == 'hierarchy' and list(root.iter('node')):
                    return root
            except (Failure, ET.ParseError):
                pass
            time.sleep(.2)
        raise Failure('native_hierarchy_unavailable_contents_omitted')

    def observe_layout():
        nonlocal last_layout
        last_layout = layout_observation(ui('MultiWindowActivity'))
        return last_layout

    def tap_node(node, activity):
        if node.get('enabled') != 'true' or node.get('password') == 'true':
            raise Failure('known_ui_target_not_enabled')
        left, top, right, bottom = bounds(node)
        require_foreground(activity)
        adb('shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2))

    def dialog_nodes(title, activity):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            nodes = native_nodes(ui(activity))
            titles = [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]
            if titles == [title]:
                return nodes
            if any(value not in KNOWN_DIALOGS for value in titles):
                raise Failure('unexpected_native_dialog_no_action_attempted')
            time.sleep(.15)
        raise Failure('native_dialog_title_does_not_match')

    def native_choose(title, label, activity):
        if title not in KNOWN_DIALOGS or label not in ('网页与窗口', '四窗口浏览（2 × 2）', '网址 / 搜索', '前往'):
            raise Failure('unknown_native_fixture_command')
        for _ in range(24):
            nodes = dialog_nodes(title, activity)
            choices = [n for n in nodes if n.get('text') == label and n.get('enabled') == 'true']
            if len(choices) == 1:
                tap_node(choices[0], activity)
                return
            if choices:
                raise Failure('native_command_not_unique')
            key(20, activity)
        raise Failure('known_native_command_not_visible')

    def get(role):
        with lock:
            return dict(seen.get(role, {}))

    def wait(predicate, reason, timeout=14):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(.1)
        raise Failure(reason)

    def passed(name):
        result['checks'].append(name)

    def dom_click(role, label):
        if (role, label) not in (('opener', OPEN), ('child1', AUTO), ('child2', RETURN), ('child2', PROBE)):
            raise Failure('unknown_dom_fixture_action')
        wait(lambda: fixture_ready(get(role), time.monotonic()), 'known_fixture_not_fresh_before_click')
        root = ui('MultiWindowActivity')
        targets = [n for n in root.iter('node') if n.get('text') == label and n.get('package') == PACKAGE
                   and n.get('enabled') == 'true']
        if len(targets) != 1:
            raise Failure('known_fixture_button_not_unique')
        tap_node(targets[0], 'MultiWindowActivity')

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            status, body = fixture_response('GET', self.path, run, args.owner_close_delay_ms)
            self.send_response(status); self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_HEAD(self):
            status, body = fixture_response('HEAD', self.path, run, args.owner_close_delay_ms)
            self.send_response(status); self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body)))
            self.end_headers()

        def do_POST(self):
            status = 400
            try:
                length = self.headers.get('Content-Length', '')
                if self.path == '/' + run + '/metrics' and re.fullmatch(r'[0-9]{1,6}', length) and 0 < int(length) <= MAX_BODY:
                    self.connection.settimeout(5)
                    state = sanitize_metrics(json.loads(self.rfile.read(int(length))), run)
                    if state is not None:
                        state['received'] = time.monotonic()
                        with lock:
                            previous = seen.get(state['role'])
                            if not previous or previous['docId'] != state['docId'] or state['sequence'] > previous['sequence']:
                                seen[state['role']] = state
                        status = 204
            except (ValueError, OSError, TypeError):
                pass
            self.send_response(status); self.end_headers()

    try:
        result['stage'] = 'target_read_only_preflight'
        if not target_preflight(kind, adb('get-state').strip(), adb('shell', 'getprop', 'ro.kernel.qemu').strip()):
            raise Failure('explicit_target_kind_not_verified_no_ui_action_attempted')
        verified = True
        package = adb('shell', 'dumpsys', 'package', PACKAGE).decode('utf-8', 'replace')
        version = re.search(r'(?m)^\s*versionName=([0-9]+(?:\.[0-9]+){1,3})\s*$', package)
        if not version or args.expected_version and version[1] != args.expected_version:
            raise Failure('installed_browser_version_not_expected')
        result['browser_version'] = version[1]
        passed('explicit serial and actual target kind verified before UI changes')
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.daemon_threads = True
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = 'http://127.0.0.1:' + str(port) + '/' + run + '/'
        adb('reverse', 'tcp:' + str(port), 'tcp:' + str(port)); reverse_added = True
        result['stage'] = 'native_four_window_entry'
        adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', url + 'launch')
        wait(lambda: foreground('MainActivity') and get('launch').get('ready') == 'complete', 'local_launcher_not_live')
        fixture_loaded = True
        key(82, 'MainActivity'); native_choose('浏览工具', '网页与窗口', 'MainActivity')
        native_choose('浏览工具 · 网页与窗口', '四窗口浏览（2 × 2）', 'MainActivity')
        wait(lambda: foreground('MultiWindowActivity'), 'four_window_activity_not_foreground')
        wait(lambda: observe_layout()['grid_visible'], 'four_window_native_grid_not_visible')
        passed('four-window activity opened through known native tools labels')
        key(82, 'MultiWindowActivity'); native_choose('窗口 1 · 四窗口工具', '网址 / 搜索', 'MultiWindowActivity')
        nodes = dialog_nodes('窗口 1 · 网址 / 搜索', 'MultiWindowActivity')
        if [n.get('text') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')] != ['窗口 1 · 网址 / 搜索']:
            raise Failure('fixture_address_dialog_not_expected')
        fields = [n for n in nodes if n.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('text') != url + 'launch':
            raise Failure('address_does_not_contain_our_launcher')
        # Collapse the native selection at the end, then delete only our URL.
        key(123, 'MultiWindowActivity')
        adb('shell', 'input', 'keyevent', *(['67'] * (len(url + 'launch') + 1)))
        adb('shell', 'input', 'text', url + 'opener')
        fields = [n for n in native_nodes(ui('MultiWindowActivity')) if n.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('text') != url + 'opener':
            raise Failure('exact_fixture_address_readback_failed')
        native_choose('窗口 1 · 网址 / 搜索', '前往', 'MultiWindowActivity')
        wait(lambda: get('opener').get('ready') == 'complete', 'opener_fixture_not_live')
        opener_before = get('opener')
        passed('pane one contains exact independent local opener fixture')

        result['stage'] = 'fullscreen_owner_closes_itself'
        dom_click('opener', OPEN)
        wait(lambda: get('child1').get('openerPresent') and get('opener').get('openCount') == 1
             and not get('opener').get('popupBlocked'), 'user_gesture_child_not_created')
        passed('user gesture window.open creates a pane with a live opener')
        dom_click('child1', AUTO)
        wait(lambda: get('child1').get('fullscreen') and get('child1').get('entries', 0) >= 1, 'div_fullscreen_not_entered_or_unsupported')
        if not fullscreen_native_observed(observe_layout()):
            raise Failure('native_grid_did_not_hide_for_fullscreen_owner')
        passed('child div fullscreen hides native grid without using a decoder')
        wait(lambda: owner_close_observed(opener_before, get('opener'), get('child1'), time.monotonic()),
             'timed_fullscreen_owner_close_not_observed', args.owner_close_delay_ms / 1000 + 16)
        wait(lambda: observe_layout()['grid_visible'] and 2 in last_layout['empty_slots'],
             'closed_fullscreen_owner_left_native_layout_hidden_or_pane_live')
        passed('timed owner window.close releases fullscreen and restores its empty native pane')
        parent_after = get('opener')
        wait(lambda: fresh_same_document(parent_after, get('opener')), 'opener_did_not_continue_after_owner_closed')
        passed('closed child stops reporting while its unchanged opener remains live')

        result['stage'] = 'reopened_pane_fullscreen_and_back'
        key(21, 'MultiWindowActivity'); key(23, 'MultiWindowActivity')
        dom_click('opener', OPEN)
        wait(lambda: get('child2').get('openerPresent') and get('opener').get('openCount') == 2, 'free_pane_not_reused_by_second_user_popup')
        passed('a second user popup reuses the pane freed by the fullscreen owner')
        dom_click('child2', RETURN)
        wait(lambda: get('child2').get('fullscreen') and get('child2').get('entries', 0) >= 1, 'replacement_owner_fullscreen_not_entered')
        if not fullscreen_native_observed(observe_layout()):
            raise Failure('replacement_fullscreen_native_layout_not_hidden')
        passed('replacement pane can own a fresh native fullscreen session')
        key(4, 'MultiWindowActivity')
        wait(lambda: get('child2').get('fullscreen') is False and get('child2').get('exits', 0) >= 1, 'native_back_did_not_exit_replacement_fullscreen')
        wait(lambda: observe_layout()['grid_visible'], 'native_grid_not_restored_after_replacement_back')
        passed('native Back exits replacement fullscreen and restores the normal four-pane layout')
        old = get('child2'); dom_click('child2', PROBE)
        wait(lambda: fresh_same_document(old, get('child2')) and get('child2').get('layoutClicks') == 1, 'restored_pane_not_interactive')
        passed('restored pane responds to a real known fixture click')
        key(4, 'MultiWindowActivity'); key(4, 'MultiWindowActivity')
        wait(lambda: foreground('MainActivity'), 'normal_exit_did_not_return_to_single_window_browser')
        passed('four-window activity exits through native Back to the single-window browser')
        result['result'] = 'PASS'
    except Exception as error:
        result['failure_stage'] = result.get('stage')
        result['failure_type'] = type(error).__name__
        result['failure_reason'] = str(error) if isinstance(error, Failure) else 'unexpected_error_details_omitted'
    finally:
        result['last_native_layout'] = last_layout
        with lock:
            result['fixture_states'] = {role: {k: v for k, v in state.items() if k != 'received'} for role, state in seen.items()}
        cleanup = []
        if verified and fixture_loaded:
            try:
                for _ in range(5):
                    if foreground('MainActivity'):
                        break
                    if not foreground('MultiWindowActivity'):
                        raise Failure('cleanup_browser_activity_not_expected')
                    key(4, 'MultiWindowActivity')
                if not foreground('MainActivity'):
                    raise Failure('cleanup_did_not_leave_four_window_activity')
                result['returned_to_main'] = True
            except Exception as error:
                cleanup.append({'action': 'return_to_main', 'error_type': type(error).__name__})
        if reverse_added:
            for action, command in [('remove_reverse', ('reverse', '--remove', 'tcp:' + str(port))),
                                    ('remove_owned_ui_dump', ('shell', 'rm', '-f', dump))]:
                try:
                    adb(*command)
                except Exception as error:
                    cleanup.append({'action': action, 'error_type': type(error).__name__})
        if server is not None:
            server.shutdown(); server.server_close()
        result['cleanup_errors'] = cleanup
        if cleanup:
            result['result'] = 'FAIL'
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'result': result['result'], 'checks': len(result['checks']),
                          'failure_stage': result.get('failure_stage'), 'failure_reason': result.get('failure_reason'),
                          'cleanup_error_count': len(cleanup), 'report': output.name}, ensure_ascii=False))
    return 0 if result['result'] == 'PASS' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--serial', help='Required explicit emulator-NNNN serial, or IPv4:port with physical opt-in')
    parser.add_argument('--physical-device', action='store_true',
                        help='Explicit opt-in for the named physical IPv4 ADB target; refused by default')
    parser.add_argument('--disposable-emulator-page', action='store_true',
                        help='Acknowledge replacing the selected emulator page with an owned localhost fixture')
    parser.add_argument('--disposable-device-page', action='store_true',
                        help='Required physical opt-in acknowledgement: replace selected target page with owned fixture')
    parser.add_argument('--expected-version', help='Optional exact installed browser version guard, e.g. 1.3.5')
    parser.add_argument('--owner-close-delay-ms', type=int, default=12000)
    parser.add_argument('--output-prefix', default='')
    args = parser.parse_args()
    if args.self_test:
        host_self_test(); return 0
    kind = target_kind(args.serial, args.physical_device)
    if kind is None:
        parser.error('explicit emulator serial required, or physical IPv4:port with --physical-device; no device command was sent')
    if kind == 'physical' and not args.disposable_device_page:
        parser.error('--disposable-device-page is required for a physical target; no device command was sent')
    if kind == 'emulator' and not args.disposable_emulator_page:
        parser.error('--disposable-emulator-page is required; no device command was sent')
    if not re.fullmatch(r'[A-Za-z0-9_.-]{0,80}', args.output_prefix):
        parser.error('output prefix must be a bounded safe filename prefix')
    if args.expected_version is not None and not re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}', args.expected_version):
        parser.error('expected version must be a numeric dotted version')
    if not 8000 <= args.owner_close_delay_ms <= 30000:
        parser.error('owner close delay must be between 8000 and 30000 milliseconds')
    return execute(args)


if __name__ == '__main__':
    sys.exit(main())
