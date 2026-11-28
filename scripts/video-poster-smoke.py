#!/usr/bin/env python3
"""Exercise video posters on a connected Android device without external sites."""
import argparse
import http.server
import json
from pathlib import Path
import subprocess
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
HTML = b'''<!doctype html><meta name=viewport content="width=device-width">
<title>Video poster regression</title><style>body{background:#10171d;color:white;font:26px sans-serif}video{width:32%;height:240px}button{padding:24px;font:inherit}</style>
<h1>Video poster regression</h1><p>Videos deliberately have no poster resource.</p>
<div id=videos></div><button onclick="add()">Add another video</button>
<script>function add(){var v=document.createElement('video');v.controls=true;v.preload='none';document.getElementById('videos').appendChild(v);}add();add();add();
setTimeout(function(){add();new Image().src='/ready';},700);</script>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', required=True)
    args = parser.parse_args()
    def adb(*cmd):
        return subprocess.check_output([str(ADB), '-s', args.serial, *cmd], timeout=25).decode('utf-8', 'replace').strip()
    requests = []
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            body = HTML if self.path == '/video' else b'OK'
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *args):
            pass
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    before = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash')
    try:
        adb('reverse', 'tcp:' + str(port), 'tcp:' + str(port))
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity', '-a', 'android.intent.action.VIEW', '-d', 'http://127.0.0.1:' + str(port) + '/video')
        deadline = time.monotonic() + 12
        while '/ready' not in requests and time.monotonic() < deadline:
            time.sleep(0.3)
        if '/video' not in requests or '/ready' not in requests:
            raise RuntimeError('Video fixture or JavaScript did not load')
        for _ in range(6):
            time.sleep(1)
            if not adb('shell', 'pidof', 'com.lantern.tvbrowser'):
                raise RuntimeError('Browser exited during video poster test')
        after = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash')
        if after.count('Package: com.lantern.tvbrowser') > before.count('Package: com.lantern.tvbrowser'):
            raise RuntimeError('New browser crash recorded')
        result = {'serial': args.serial, 'result': 'PASS', 'checks': ['four video elements with no poster loaded', 'JavaScript completed', 'browser remained alive', 'no additional browser crash record'], 'requests': requests}
        path = ROOT / 'build/device-checks/video-poster-result.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False))
    finally:
        adb('reverse', '--remove', 'tcp:' + str(port))
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
