#!/usr/bin/env python3
"""Use actual D-pad events to test TV webpage focus on a specified Android device."""
import argparse
import http.server
import json
from pathlib import Path
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
HTML = b'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TV focus remote test</title><style>
body{margin:35px;background:#10171d;color:#f2f7fa;font:24px sans-serif}h1{font-size:34px}
.grid{display:grid;grid-template-columns:380px 380px;gap:35px;width:795px;margin-top:30px}
a,button,input{box-sizing:border-box;font:26px sans-serif;color:#f2f7fa;background:#1b2831;border:2px solid #45606d;padding:15px;min-height:70px;border-radius:8px}
a{display:block;text-decoration:none}input{width:380px}#check{width:40px;height:40px;margin:35px 10px 0 0;vertical-align:middle}#bottom{margin-top:1100px;width:795px;margin-bottom:50px}
</style><h1>TV MODE / REMOTE FOCUS TEST</h1><p>Use D-pad arrows to select controls. No pointer required.</p>
<div class=grid><a id=a href="#" onclick="event.preventDefault();report('click','a')">A - Link</a>
<button id=b onclick="report('click','b');this.textContent='B - CLICKED'">B - Button</button>
<input id=c placeholder="C - Input" oninput="report('input',this.value)">
<button id=d onclick="report('click','d')">D - Button</button></div>
<label><input id=check type=checkbox onchange="report('check',this.checked)">Checkbox</label>
<a id=bottom href="#" onclick="event.preventDefault();report('click','bottom')">Bottom link - scroll follows focus</a>
<script>function report(type,id){new Image().src='/event?type='+type+'&id='+encodeURIComponent(id)+'&time='+Date.now();}
document.addEventListener('focusin',function(e){report('focus',e.target.id);});
window.addEventListener('scroll',function(){report('scroll',Math.round(scrollY));});report('ready','1');</script>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', required=True)
    parser.add_argument('--output', default='tv-focus-result.json')
    args = parser.parse_args()
    events = []

    def adb(*parts):
        r = subprocess.run([str(ADB), '-s', args.serial, *parts], capture_output=True, timeout=30)
        if r.returncode:
            raise RuntimeError(r.stderr.decode('utf-8', 'replace'))
        return r.stdout

    def wait_for(kind, value=None, *, start=0, timeout=6):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if any(e.get('type') == kind and (value is None or e.get('id') == value) for e in events[start:]):
                return
            time.sleep(0.1)
        raise RuntimeError('No expected event: ' + str((kind, value)) + '; events=' + json.dumps(events))

    def key(code):
        adb('shell', 'input', 'keyevent', str(code))

    def shot(name):
        data = adb('exec-out', 'screencap', '-p')
        start = data.find(bytes([137, 80, 78, 71, 13, 10, 26, 10]))
        if start < 0:
            raise RuntimeError('No PNG from device')
        prefix = '' if args.output == 'tv-focus-result.json' else 'emulator-1.1.1-'
        (ROOT / 'build/device-checks' / (prefix + name)).write_bytes(data[start:])

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *parts):
            pass

        def do_GET(self):
            parts = urlsplit(self.path)
            if parts.path == '/event':
                query = parse_qs(parts.query)
                events.append({key: value[0] for key, value in query.items() if key in ('type', 'id')})
            body = HTML if parts.path == '/focus' else b'OK'
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = str(server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    before = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash')
    checks = []
    try:
        adb('reverse', 'tcp:' + port, 'tcp:' + port)
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', 'http://127.0.0.1:' + port + '/focus')
        wait_for('ready', '1')
        time.sleep(0.4)
        key(22); wait_for('focus', 'a')
        key(22); wait_for('focus', 'b')
        shot('tv-mode-button-focus.png')
        key(23); wait_for('click', 'b')
        checks.append('D-pad right selects link then button; confirm clicks focused button')
        key(20); wait_for('focus', 'd')
        key(21); wait_for('focus', 'c')
        key(23)
        time.sleep(0.7)
        adb('shell', 'input', 'text', 'tv_focus_test')
        # The vendor Chinese IME may change case/full-width punctuation or keep
        # the last syllable in composition. Test editing, not that IME's spelling.
        wait_for('input')
        checks.append('D-pad down/left selects input; confirm and system keyboard input work')
        key(4)
        time.sleep(0.4)
        key(20); wait_for('focus', 'check')
        key(23); wait_for('check', 'true')
        checks.append('Focused checkbox toggles with confirm')
        start = len(events)
        for _ in range(8):
            key(20); time.sleep(.2)
            if any(e.get('type') == 'focus' and e.get('id') == 'bottom' for e in events[start:]):
                break
        wait_for('focus', 'bottom', start=start); wait_for('scroll', start=start)
        shot('tv-mode-bottom-focus.png')
        checks.append('Repeated down scrolls incrementally until off-screen link receives focus')
        clicks = sum(e.get('type') == 'click' for e in events)
        adb('shell', 'input', 'keyevent', '--longpress', '23')
        adb('shell', 'uiautomator', 'dump', '/sdcard/lantern-ui.xml')
        data = adb('exec-out', 'cat', '/sdcard/lantern-ui.xml')
        root = ET.fromstring(data)
        if not any('TV / ' in n.get('text', '') for n in root.iter('node')):
            raise RuntimeError('Operation-mode item missing from remote menu')
        if sum(e.get('type') == 'click' for e in events) != clicks:
            raise RuntimeError('Long press activated the webpage')
        checks.append('Long confirm opens native TV menu without clicking the webpage')
        key(4)
        after = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash')
        if after.count(b'Package: com.lantern.tvbrowser') > before.count(b'Package: com.lantern.tvbrowser'):
            raise RuntimeError('New browser crash')
        result = {'result': 'PASS', 'serial': args.serial, 'checks': checks, 'events': events}
        (ROOT / 'build/device-checks' / args.output).write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result), flush=True)
    finally:
        adb('reverse', '--remove', 'tcp:' + port)
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
