#!/usr/bin/env python3
"""Exercise four live TV panes over adb reverse without external websites.

Requires an already installed browser with system networking selected. Uses
only native UI, remote key events and a page reporting its own state to HTTP.
The optional --sequential-video mode pauses each of the first three videos
before leaving its pane. A pass in that mode does not prove simultaneous
four-video playback; the default mode retains that separate assertion.
"""
import argparse
import http.server
import json
from pathlib import Path
import re
import subprocess
import threading
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / 'build/qa/navigation-test.mp4'
HTML = rb'''<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Four pane fixture</title><style>body{background:#132333;color:white;font:20px sans-serif}button{font:inherit;padding:12px}video{display:block;width:100%;height:100px}section{height:2000px}</style>
<button id=popup>Open child pane</button><div id=media></div><section>Independent live page</section>
<script>var instance=String(Date.now())+'-'+Math.random(),ticks=0,openerReady=false,movie=null,mediaAdvance=0,lastTime=0,playError='';
if(/^\/[0-3]$/.test(location.pathname)){
media.innerHTML='<button id=play>Play pane '+location.pathname+'</button><button id=pause>Pause pane '+location.pathname+'</button><video id=movie controls muted loop playsinline webkit-playsinline preload=auto src=/navigation-test.mp4></video>';
movie=document.getElementById('movie');movie.muted=true;
document.getElementById('play').onclick=function(){movie.play().catch(function(e){playError=String(e);});};
document.getElementById('pause').onclick=function(){movie.pause();};
}
popup.onclick=function(){var depth=Number(location.pathname.replace('/popup',''))||0;window.open('/popup'+(depth+1),'_blank');};
try{if(window.opener){window.opener.document.documentElement.dataset.fromChild=location.pathname;openerReady=true;}}catch(e){}
setInterval(function(){if(movie){var delta=movie.currentTime-lastTime;if(delta>0)mediaAdvance+=delta;else if(delta < -1 && isFinite(movie.duration))mediaAdvance+=movie.duration+delta;lastTime=movie.currentTime;}
fetch('/metrics',{method:'POST',body:JSON.stringify({path:location.pathname,instance:instance,ticks:++ticks,y:scrollY,rootY:(document.scrollingElement||document.documentElement).scrollTop,viewport:innerHeight,openerReady:openerReady,childMessage:document.documentElement.dataset.fromChild||'',mediaTime:movie?movie.currentTime:0,mediaAdvance:mediaAdvance,paused:movie?movie.paused:true,muted:movie?movie.muted:false,readyState:movie?movie.readyState:0,playError:playError})}).catch(function(){});},200);</script>'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--serial', default='emulator-5584')
    p.add_argument('--physical-device', action='store_true', help='Explicitly allow native UI testing on a physical device')
    p.add_argument('--sequential-video', action='store_true',
                   help='Test videos one at a time with four live JS panes; does not test simultaneous four-video playback')
    p.add_argument('--output-prefix', default='', help='Safe filename prefix for the result artifact')
    args = p.parse_args()
    physical_device = not args.serial.startswith('emulator-')
    if physical_device and not args.physical_device:
        raise RuntimeError('Physical-device UI testing requires --physical-device')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        raise ValueError('Output prefix must be a filename prefix')
    if not VIDEO.is_file():
        raise RuntimeError('Missing local synthetic video: run scripts/remote-navigation-smoke.py once to generate build/qa/navigation-test.mp4')
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial]
    seen, checks = {}, []
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def do_GET(self):
            data = VIDEO.read_bytes() if self.path == '/navigation-test.mp4' else HTML
            self.send_response(200); self.send_header('Content-Type', 'video/mp4' if self.path == '/navigation-test.mp4' else 'text/html')
            self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
        def do_POST(self):
            value = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            value['received'] = time.monotonic(); seen[value['path']] = value
            self.send_response(204); self.end_headers()
    def adb(*parts):
        result = subprocess.run(base + list(parts), capture_output=True, timeout=30)
        if result.returncode: raise RuntimeError(result.stderr.decode('utf-8', 'replace'))
        return result.stdout
    def key(code): adb('shell', 'input', 'keyevent', str(code)); time.sleep(.16)
    def ui():
        last_error = None
        for _ in range(4):
            try:
                adb('shell', 'uiautomator', 'dump', '/sdcard/four-pane.xml')
                return ET.fromstring(adb('shell', 'cat', '/sdcard/four-pane.xml').decode('utf-8'))
            except (RuntimeError, ET.ParseError) as error:
                last_error = error
                time.sleep(.4)
        raise RuntimeError('Native UI hierarchy unavailable after four attempts') from last_error
    def click(label):
        for _ in range(10):
            for node in ui().iter('node'):
                if label in node.get('text', ''):
                    bounds = list(map(int, re.findall(r'\d+', node.get('bounds', ''))))
                    if len(bounds) == 4:
                        adb('shell', 'input', 'tap', str((bounds[0]+bounds[2])//2), str((bounds[1]+bounds[3])//2)); time.sleep(.25); return
            # Native tools list can exceed one TV screen.
            adb('shell', 'input', 'swipe', '700', '650', '700', '230', '300')
        raise AssertionError('UI item unavailable: ' + label)
    def submit_address(path, slot):
        expected = f'http://127.0.0.1:{port}{path}'
        title = '窗口 ' + str(slot + 1) + ' · 网址 / 搜索'
        fields = []
        for _ in range(4):
            nodes = list(ui().iter('node'))
            fields = [node for node in nodes if node.get('class') == 'android.widget.EditText'
                      and node.get('focused') == 'true']
            if fields and any(node.get('text') == title for node in nodes):
                break
            time.sleep(.3)
        else:
            raise AssertionError('Address dialog for intended pane is not focused: ' + title)
        # Paced native input avoids vendor IME races when a whole URL is
        # injected at once. Verify the exact field before submitting so an
        # input typo cannot be mistaken for a pane/network failure.
        if fields[0].get('text'):
            key(123)
            for _ in range(len(fields[0].get('text', '')) + 1):
                key(67)
        for character in expected:
            adb('shell', 'input', 'text', character)
            time.sleep(.04)
        fields = [node for node in ui().iter('node') if node.get('class') == 'android.widget.EditText']
        if len(fields) != 1 or fields[0].get('text') != expected:
            raise AssertionError('Native address text differs from intended fixture URL')
        click('前往')
    def wait(predicate, message, timeout=10):
        end = time.monotonic()+timeout
        while time.monotonic() < end:
            if predicate(): checks.append(message); return
            time.sleep(.2)
        raise AssertionError(message + ': ' + repr(seen))
    output = ROOT / ('build/device-checks/' + args.output_prefix + 'four-window-result.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    result = {'passed': False, 'checks': checks, 'pane_count': 4, 'serial': args.serial,
              'physical_device': physical_device, 'synthetic_muted_video_samples': {},
              'video_mode': 'sequential' if args.sequential_video else 'simultaneous',
              'simultaneous_video_tested': False,
              'sequential_video_samples': {},
              'scope': ('Four live JS panes with sequential, one-at-a-time local 320x180 synthetic H.264 playback; '
                        'does not establish simultaneous four-video playback, high-bitrate, DRM, or performance on other devices'
                        if args.sequential_video else
                        'Local 320x180 synthetic H.264 fixture with simultaneous four-video playback; '
                        'does not establish high-bitrate, DRM, or performance on other devices')}
    def sequential_play(path):
        # Use the same actual native click as the default test, and require
        # measured media progress instead of treating play() as success.
        identity = seen[path]['instance']
        before_advance = seen[path]['mediaAdvance']
        click('Play pane ' + path)
        wait(lambda: seen[path]['instance'] == identity and not seen[path]['paused']
             and seen[path]['muted'] and seen[path]['mediaAdvance'] > before_advance + .3,
             path + ' sequential video advances after gesture')
        sample = {'instance': identity, 'before': before_advance,
                  'after_play': seen[path]['mediaAdvance']}
        result['sequential_video_samples'][path] = sample
        if path == '/2':
            return  # Keep the last selected pane playing for later checks.
        click('Pause pane ' + path)
        wait(lambda: seen[path]['instance'] == identity and seen[path]['paused'],
             path + ' sequential video pauses before leaving pane')
        paused_advance = seen[path]['mediaAdvance']
        paused_ticks = seen[path]['ticks']
        time.sleep(1)
        wait(lambda: seen[path]['ticks'] > paused_ticks,
             path + ' paused pane sends a fresh JS report')
        if (seen[path]['instance'] != identity or not seen[path]['paused']
                or abs(seen[path]['mediaAdvance'] - paused_advance) > .1):
            raise AssertionError(path + ' sequential video did not retain its paused position')
        sample['paused_advance'] = paused_advance
        sample['after_pause'] = seen[path]['mediaAdvance']
        checks.append(path + ' sequential pause retains media position before leaving pane')
    primary_error = None
    reverse_added = False
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = server.server_address[1]; threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        adb('reverse', 'tcp:'+str(port), 'tcp:'+str(port))
        reverse_added = True
        adb('shell', 'am', 'start', '-a', 'android.intent.action.VIEW', '-d', f'http://127.0.0.1:{port}/launch', 'com.lantern.tvbrowser')
        wait(lambda: '/launch' in seen, 'single page loaded')
        parent_instance = seen['/launch']['instance']
        click('Open child pane')
        wait(lambda: seen.get('/popup1',{}).get('openerReady') and seen.get('/launch',{}).get('childMessage') == '/popup1', 'main popup retains live window.opener')
        if seen['/launch']['instance'] != parent_instance: raise AssertionError('main popup reloaded its opener')
        key(82); click('关闭全部弹窗')
        wait(lambda: '网页弹窗 ·' not in ''.join(n.get('text','') for n in ui().iter('node')), 'main popup closes back to parent')
        seen.pop('/popup1', None)
        key(82); click('全部工具'); click('四窗口浏览')
        wait(lambda: '选窗：' in ''.join(n.get('text','') for n in ui().iter('node')), 'four-window activity opened')
        key(82); click('网址 / 搜索')
        submit_address('/0', 0)
        wait(lambda: seen.get('/0', {}).get('ticks', 0) > 2, 'first pane live')
        if args.sequential_video:
            sequential_play('/0')
        else:
            click('Play pane /0'); wait(lambda: seen['/0']['mediaTime'] > .2 and not seen['/0']['paused'], 'pane /0 video plays after gesture')
        key(4)
        # Selection starts top-left. Populate the remaining three panes with D-pad.
        for path, direction in [('/1',22),('/3',20),('/2',21)]:
            key(direction); key(23)
            submit_address(path, int(path[1:]))
            wait(lambda path=path: path in seen, path + ' loaded independently')
            if args.sequential_video:
                sequential_play(path)
            else:
                click('Play pane ' + path)
                wait(lambda path=path: seen[path]['mediaTime'] > .2 and not seen[path]['paused'], path + ' video plays after gesture')
            key(4)
        identities = {path: seen[path]['instance'] for path in ['/0','/1','/2','/3']}
        before = {path: seen[path]['ticks'] for path in identities}
        time.sleep(1)
        wait(lambda: all(seen[path]['instance'] == identities[path] and seen[path]['ticks'] > before[path] for path in identities), 'all four live JS contexts retained')
        video_before = {path: seen[path]['mediaAdvance'] for path in identities}
        if args.sequential_video:
            wait(lambda: seen['/2']['instance'] == identities['/2'] and not seen['/2']['paused']
                 and seen['/2']['muted'] and seen['/2']['mediaAdvance'] > video_before['/2'] + .5
                 and all(seen[path]['instance'] == identities[path] and seen[path]['paused']
                         and abs(seen[path]['mediaAdvance'] - result['sequential_video_samples'][path]['paused_advance']) <= .1
                         for path in ['/0', '/1', '/3']),
                 'sequential mode retains three paused videos while selected video advances', timeout=20)
        else:
            result['simultaneous_video_tested'] = True
            wait(lambda: all(not seen[path]['paused'] and seen[path]['muted'] and seen[path]['mediaAdvance'] > video_before[path] + .5 for path in identities), 'four muted synthetic videos advance independently', timeout=20)
        video_samples = {path: {'before': video_before[path], 'after': seen[path]['mediaAdvance'], 'currentTime': seen[path]['mediaTime']} for path in identities}
        result['synthetic_muted_video_samples'] = video_samples
        key(23); click('Pause pane /2')
        wait(lambda: seen['/2']['paused'], 'selected pane video pauses')
        paused_time = seen['/2']['mediaAdvance']; time.sleep(1)
        if abs(seen['/2']['mediaAdvance']-paused_time) > .1: raise AssertionError('paused video time advanced')
        key(4); key(22); key(23); key(4); key(21); key(23)
        wait(lambda: seen['/2']['paused'] and abs(seen['/2']['mediaAdvance']-paused_time) < .1 and seen['/2']['instance'] == identities['/2'], 'pane switch retains paused video state')
        click('Play pane /2')
        wait(lambda: not seen['/2']['paused'] and seen['/2']['mediaAdvance'] > paused_time + .3, 'paused pane resumes from retained media position')
        # Bottom-left is selected; enter and scroll through the native page action.
        baseline_y = max(seen['/2'].get('y', 0), seen['/2'].get('rootY', 0))
        viewport = seen['/2'].get('viewport', 0)
        if viewport <= 0: raise AssertionError('selected pane viewport is unavailable')
        key(82); click('向下翻页（退出视频全屏）')
        wait(lambda: max(seen['/2'].get('y', 0), seen['/2'].get('rootY', 0)) > baseline_y + viewport * .5, 'selected pane scrolls')
        time.sleep(1.2)  # Include native animation, correction and late fallback timers.
        down_y = max(seen['/2'].get('y', 0), seen['/2'].get('rootY', 0))
        if seen['/2']['instance'] != identities['/2'] or not viewport * .5 < down_y - baseline_y <= viewport * 1.10 + 8:
            raise AssertionError('one pane page-down exceeded one viewport or changed document')
        checks.append('one pane page-down remains within one viewport')
        key(82); click('向上翻页')
        wait(lambda: max(seen['/2'].get('y', 0), seen['/2'].get('rootY', 0)) < down_y - viewport * .4, 'pane page-up reverses page-down')
        time.sleep(1.2)
        up_y = max(seen['/2'].get('y', 0), seen['/2'].get('rootY', 0))
        if (seen['/2']['instance'] != identities['/2'] or
                not viewport * .4 < down_y - up_y <= viewport * 1.10 + 8 or
                abs(up_y - baseline_y) > viewport * .35 + 8):
            raise AssertionError('pane reverse paging overshot or received a stale forward scroll')
        checks.append('reverse pane paging remains bounded after all fallback timers')
        result['pane_paging_samples'] = {'viewport': viewport, 'baseline_y': baseline_y,
                                         'down_y': down_y, 'up_y': up_y}
        # Leave a nonzero position for the existing pane-switch preservation check.
        key(82); click('向下翻页（退出视频全屏）')
        wait(lambda: max(seen['/2'].get('y', 0), seen['/2'].get('rootY', 0)) > baseline_y + viewport * .5, 'pane scrolls again after reverse paging')
        time.sleep(1.2)
        key(4); key(22); key(23); key(4); key(21); key(23)
        wait(lambda: max(seen['/2'].get('y', 0), seen['/2'].get('rootY', 0)) > 0 and seen['/2']['instance'] == identities['/2'], 'pane switch preserves scroll and JS context')
        key(82); click('关闭当前窗口')
        time.sleep(1); closed = seen['/2']['received']; time.sleep(1)
        if seen['/2']['received'] != closed: raise AssertionError('closed pane still executes JS')
        checks.append('closed pane stops JS; other panes remain live')
        if not all(time.monotonic()-seen[path]['received'] < 2 for path in ['/0','/1','/3']): raise AssertionError('closing one pane stopped another')
        remaining_before = {path: seen[path]['mediaAdvance'] for path in ['/0','/1','/3']}
        if args.sequential_video:
            remaining_ticks = {path: seen[path]['ticks'] for path in remaining_before}
            time.sleep(1)
            wait(lambda: all(seen[path]['instance'] == identities[path]
                             and seen[path]['ticks'] > remaining_ticks[path]
                             and seen[path]['paused']
                             and abs(seen[path]['mediaAdvance'] - remaining_before[path]) <= .1
                             for path in remaining_before),
                 'sequential mode closing one pane preserves three live JS contexts and paused videos')
        else:
            wait(lambda: all(not seen[path]['paused'] and seen[path]['mediaAdvance'] > remaining_before[path] + .3 for path in remaining_before), 'closing one video preserves three playing videos')
        key(19); key(23); click('Open child pane')
        wait(lambda: seen.get('/popup1',{}).get('openerReady'), 'user popup uses free pane and retains window.opener')
        if seen['/0']['instance'] != identities['/0']: raise AssertionError('popup replaced its opener')
        checks.append('popup preserves opener JS context')
        key(4)
        key(4)
        wait(lambda: any('MainActivity' in line and 'ResumedActivity' in line for line in adb('shell','dumpsys','activity','activities').decode('utf-8','replace').splitlines()), 'returns to single-window browser')
        result['passed'] = True
    except Exception as error:
        primary_error = error
        result['error'] = str(error)
        result['error_type'] = type(error).__name__
        try:
            data = adb('exec-out', 'screencap', '-p')
            start = data.find(b'\x89PNG\r\n\x1a\n')
            if start < 0:
                raise RuntimeError('Failure screenshot did not contain PNG data')
            screenshot = output.with_name(args.output_prefix + 'four-window-failure.png')
            screenshot.write_bytes(data[start:])
            result['failure_screenshot'] = screenshot.name
        except Exception as screenshot_error:
            result['screenshot_error'] = str(screenshot_error)
        raise
    finally:
        result['last_fixture_states'] = seen.copy()
        cleanup_errors = []
        for label, action in [
            ('remove adb reverse', lambda: adb('reverse', '--remove', 'tcp:' + str(port)) if reverse_added else None),
            ('remove UI dump', lambda: adb('shell', 'rm', '-f', '/sdcard/four-pane.xml') if reverse_added else None),
            ('stop fixture server', server.shutdown),
            ('close fixture server', server.server_close),
        ]:
            try:
                action()
            except Exception as error:
                cleanup_errors.append(label + ': ' + str(error))
        if cleanup_errors:
            result['cleanup_errors'] = cleanup_errors
            result['passed'] = False
        try:
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        except Exception as error:
            cleanup_errors.append('write result report: ' + str(error))
        if cleanup_errors and primary_error is None:
            raise RuntimeError('; '.join(cleanup_errors))
        if primary_error is None:
            print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__': main()
