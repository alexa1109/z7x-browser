#!/usr/bin/env python3
"""Native TV webpage widget regression using D-pad keys and fixture HTTP metrics.

No DevTools, JavaScript bridge, private app files, root, or real user data.
The fixture reports its own DOM state over adb reverse. Physical devices require
an explicit --physical-device flag. Run only after installing the new APK.
"""
import argparse
import http.server
import json
from pathlib import Path
import re
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'
OUT = ROOT / 'build/device-checks'
VIDEO = ROOT / 'build/qa/widgets-test.mp4'

HTML = r'''<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>TV widgets fixture</title>
<style>
body{margin:0;background:#10171d;color:#fff;font:22px sans-serif;padding:24px;box-sizing:border-box}
input,textarea,select,button{font:24px sans-serif;margin:12px;padding:16px;max-width:85vw;box-sizing:border-box}
input:not([type=checkbox]):not([type=radio]),textarea,select{width:70vw}
input[type=range]{height:70px}video{width:75vw;height:240px;display:block;margin:12px}
#modal{position:fixed;top:12px;right:12px;bottom:12px;left:12px;background:#234;z-index:1000;padding:25px}
iframe{border:0;width:90vw;height:390px}#shadow{display:block}
</style></head><body><div id=root></div><script>
(function(){
var q={};location.search.slice(1).split('&').forEach(function(p){var a=p.split('=');q[a[0]]=decodeURIComponent(a[1]||'');});
var kind=q.kind||'text',context=q.context||'plain',run=q.run||'',root=document.getElementById('root'),target,events=[],background=0,playAttempts=0,playError='',trustedClicks=0;
function content(){
 if(kind==='text')return '<input id=widget type=text value=12 aria-label="Test text">';
 if(kind==='password')return '<input id=widget type=password value=12 aria-label="Test password">';
 if(kind==='textarea')return '<textarea id=widget aria-label="Test textarea">12</textarea>';
 if(kind==='select')return '<select id=widget aria-label="Test single select"><option value=a>Alpha</option><option value=b disabled>Disabled Beta</option><option value=c>Gamma</option></select>';
 if(kind==='multiple')return '<select id=widget multiple aria-label="Test multiple select"><option value=a selected>Alpha</option><option value=b>Beta</option><option value=c>Gamma</option></select>';
 if(kind==='range')return '<input id=widget type=range min=0 max=100 step=5 value=20 aria-label="Test range">';
 if(kind==='checkbox')return '<input id=widget type=checkbox aria-label="Test checkbox">';
 if(kind==='radio')return '<input id=widget type=radio name=sample aria-label="Test radio">';
 return '<video id=widget controls preload=auto playsinline webkit-playsinline src=/widgets-test.mp4></video>';
}
if(context==='iframe'){
 root.innerHTML='<iframe id=frame title="Widget frame" src="/frame?kind='+kind+'&context=plain&run='+run+'"></iframe>';
 window.addEventListener('message',function(e){if(e.source===document.getElementById('frame').contentWindow&&e.origin===location.origin&&e.data&&e.data.run===run){var x=new XMLHttpRequest();x.open('POST','/metrics');x.send(JSON.stringify(e.data));}});return;
}
if(context==='modal'){
 root.innerHTML='<button id=background>Background control</button><div id=modal role=dialog aria-modal=true><h2>Modal widget</h2>'+content()+'</div>';
 document.getElementById('background').onclick=function(){background++;};target=document.getElementById('widget');
}else if(context==='shadow'){
 root.innerHTML='<div id=shadow></div>';var shadow=document.getElementById('shadow').attachShadow({mode:'open'});
 shadow.innerHTML='<style>input,select,textarea{font:24px sans-serif;padding:18px;margin:20px;width:70vw}video{width:70vw;height:220px}</style>'+content();target=shadow.querySelector('#widget');
}else{root.innerHTML=content();target=document.getElementById('widget');}
['input','change','click','play','pause','seeked','volumechange'].forEach(function(type){target.addEventListener(type,function(){events.push({type:type,value:target.value||'',time:Date.now()});if(events.length>80)events.shift();});});
if(kind==='video'){
 var originalPlay=target.play;target.play=function(){playAttempts++;var result=originalPlay.apply(this,arguments);if(result&&result.catch)result.catch(function(error){playError=String(error&&error.name)+': '+String(error&&error.message);});return result;};
 target.addEventListener('loadedmetadata',function(){target.currentTime=12;});
}
target.addEventListener('click',function(event){if(event.isTrusted)trustedClicks++;},true);
function report(){var state={run:run,kind:kind,context:context,focus:target.getAttribute('data-lantern-tv-focus')==='on',background:background,events:events,value:target.value||'',checked:!!target.checked};
 if(target.options){state.selected=[];for(var i=0;i<target.options.length;i++)if(target.options[i].selected)state.selected.push(target.options[i].value);}
 if(kind==='video'){state.time=target.currentTime;state.paused=target.paused;state.muted=target.muted;state.duration=isFinite(target.duration)?target.duration:0;state.playAttempts=playAttempts;state.playError=playError;state.trustedClicks=trustedClicks;}
 if(parent!==window){parent.postMessage(state,location.origin);return;}
 var x=new XMLHttpRequest();x.open('POST','/metrics');x.send(JSON.stringify(state));}
setInterval(report,120);report();
})();</script></body></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--physical-device', action='store_true')
    parser.add_argument('--output-prefix', default='')
    parser.add_argument('--skip-video', action='store_true', help='Report video as skipped; do not claim full coverage')
    parser.add_argument('--only-video', action='store_true', help='Run only video controls; report other widgets as skipped')
    args = parser.parse_args()
    physical = not args.serial.startswith('emulator-')
    if physical and not args.physical_device:
        raise RuntimeError('Physical-device UI testing requires --physical-device')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        raise ValueError('Output prefix must be a filename prefix')
    OUT.mkdir(parents=True, exist_ok=True)
    base = [str(ADB), '-s', args.serial]
    latest, checks, skipped = {}, [], []
    lock = threading.Lock()
    current_run = ''
    original_mode = None
    reverse_added = False
    crash_before = None
    ui_path = '/sdcard/lantern-widgets-ui.xml'

    def adb(*parts, check=True):
        result = subprocess.run(base + list(parts), capture_output=True, timeout=35)
        if check and result.returncode:
            raise RuntimeError(result.stderr.decode('utf-8', 'replace'))
        return result.stdout

    def key(code, count=1):
        for _ in range(count):
            adb('shell', 'input', 'keyevent', str(code))
            time.sleep(.10)

    def snapshot():
        with lock:
            return json.loads(json.dumps(latest))

    def wait(predicate, reason, timeout=10):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            state = snapshot()
            if state.get('run') == current_run and predicate(state):
                return state
            time.sleep(.12)
        raise AssertionError(reason + ': ' + json.dumps(snapshot(), ensure_ascii=False))

    def nodes():
        for _ in range(3):
            adb('shell', 'rm', '-f', ui_path)
            adb('shell', 'uiautomator', 'dump', '--compressed', ui_path)
            data = adb('exec-out', 'cat', ui_path, check=False)
            if data.lstrip().startswith(b'<?xml'):
                return list(ET.fromstring(data).iter('node'))
            time.sleep(.25)
        raise AssertionError('No valid UIAutomator hierarchy')

    def has_title(label):
        return any(label in n.get('text', '') for n in nodes())

    def focused_label(ns):
        labels = []
        for n in ns:
            if n.get('focused') == 'true' or n.get('selected') == 'true':
                labels.append(n.get('text', ''))
                labels.append(n.get('content-desc', ''))
        return labels

    def choose(label, direction=20, max_steps=18, exact=True):
        # Dialog actions are exercised with arrows and Confirm, never a touch.
        previous, stuck = None, 0
        for _ in range(max_steps):
            ns = nodes()
            names = focused_label(ns)
            if any((s == label if exact else label in s) for s in names):
                key(23)
                return
            signature = repr(names)
            stuck = stuck + 1 if signature == previous else 0
            previous = signature
            targets = [n for n in ns if (n.get('text') == label or n.get('content-desc') == label)]
            focused = [n for n in ns if n.get('focused') == 'true' and n.get('text')]
            def center(n):
                coordinates = [int(v) for v in re.findall(r'\d+', n.get('bounds', ''))]
                return ((coordinates[0] + coordinates[2]) / 2, (coordinates[1] + coordinates[3]) / 2) if len(coordinates) == 4 else None
            target_xy = center(targets[0]) if targets else None
            focus_xy = center(focused[0]) if focused else None
            if target_xy and focus_xy:
                dy = target_xy[1] - focus_xy[1]
                dx = target_xy[0] - focus_xy[0]
                if abs(dy) < 25 and abs(dx) >= 8:
                    key(21 if dx < 0 else 22)
                elif abs(dy) >= 25:
                    key(19 if dy < 0 else 20)
                else:
                    key((22 if stuck % 4 == 2 else 21) if stuck >= 2 else direction)
            else:
                key((22 if stuck % 4 == 2 else 21) if stuck >= 2 else direction)
        raise AssertionError('Cannot reach native action with D-pad: ' + label + '; focus=' + repr(focused_label(nodes())))

    def choose_any(labels, direction=20, max_steps=18):
        ns = nodes()
        text = [n.get('text', '') for n in ns]
        label = next((label for label in labels if label in text), None)
        if label is None:
            raise AssertionError('Expected dialog action missing: ' + repr(labels) + '; UI=' + repr(text))
        choose(label, direction=direction, max_steps=max_steps)
        return label

    def mode_dialog():
        key(82)
        if any(n.get('text') == '全部工具' for n in nodes()):
            choose('全部工具')
        if not has_title('浏览工具'):
            raise AssertionError('Tools menu did not open')
        key(20); key(19, 25); key(20, 8); key(23)
        ns = nodes()
        choices = [n for n in ns if n.get('class') == 'android.widget.CheckedTextView']
        if len(choices) != 3:
            raise AssertionError('Navigation mode dialog missing')
        selected = next((i for i, n in enumerate(choices) if n.get('checked') == 'true'), None)
        if selected is None:
            raise AssertionError('Cannot read original navigation mode')
        return selected

    def set_mode(index):
        mode_dialog()
        key(19, 4)
        key(20, index); key(23)
        time.sleep(.2)

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            length = int(self.headers.get('Content-Length', '0'))
            if self.path != '/metrics' or not 0 < length < 131072:
                self.send_error(400)
                return
            try:
                value = json.loads(self.rfile.read(length))
                if value.get('run') == current_run:
                    with lock:
                        latest.clear(); latest.update(value)
            except (ValueError, TypeError):
                self.send_error(400)
                return
            self.send_response(204); self.end_headers()

        def do_GET(self):
            if urlsplit(self.path).path == '/widgets-test.mp4':
                data = VIDEO.read_bytes()
                start, end = 0, len(data) - 1
                ranges = re.fullmatch(r'bytes=([0-9]+)-([0-9]*)', self.headers.get('Range', ''))
                if ranges:
                    start = int(ranges[1]); end = min(end, int(ranges[2])) if ranges[2] else end
                if start >= len(data) or end < start:
                    self.send_response(416); self.send_header('Content-Range', 'bytes */' + str(len(data))); self.end_headers(); return
                self.send_response(206 if ranges else 200)
                self.send_header('Content-Type', 'video/mp4'); self.send_header('Accept-Ranges', 'bytes')
                if ranges:
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, len(data)))
                data = data[start:end + 1]
            else:
                data = HTML.encode('utf-8')
                self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data))); self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = str(server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def open_widget(kind, context='plain'):
        nonlocal current_run
        current_run = str(time.monotonic_ns())
        with lock:
            latest.clear()
        url = 'http://127.0.0.1:' + port + '/widgets?kind=' + kind + '&context=' + context + '&run=' + current_run
        # argv shell metacharacters must be quoted for Android's remote shell.
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', "'" + url + "'")
        wait(lambda s: s.get('kind') == kind, 'Widget fixture did not load')
        key(20)
        wait(lambda s: s.get('focus'), 'TV direction did not focus ' + context + '/' + kind)

    def open_native(title):
        if has_title(title):
            return
        key(23)
        if not has_title(title):
            raise AssertionError('Confirm did not open ' + title)

    def event_count(state, name):
        return sum(e.get('type') == name for e in state.get('events', []))

    def passed(name):
        checks.append(name)
        print('PASS: ' + name, flush=True)

    def submit():
        choose_any(['确定', '保存', '应用', '完成'])

    def test_text(kind, context='plain', cancel=False):
        open_widget(kind, context)
        before = snapshot()
        open_native('网页输入')
        edits = [n for n in nodes() if n.get('class') == 'android.widget.EditText']
        if not edits:
            raise AssertionError('Native webpage input has no EditText')
        # The fixture starts with two digits, so two Delete events avoid Ctrl+A
        # support differences on vendor input methods. Use digits to avoid IME case/composition.
        key(67, 2)
        adb('shell', 'input', 'text', '2749')
        # Some TVs show no soft keyboard, so an unconditional Back would cancel
        # the editor. Dismiss only a keyboard reported visible by Android.
        ime = adb('shell', 'dumpsys', 'input_method').decode('utf-8', 'replace')
        if re.search(r'(?:mInputShown|isInputViewShown)=true', ime):
            key(4)
        if not has_title('网页输入'):
            raise AssertionError('Native editor disappeared while editing')
        if cancel:
            choose_any(['取消', '返回'])
            state = wait(lambda s: s.get('value') == '12', 'Cancel modified the DOM value')
            if event_count(state, 'input') != event_count(before, 'input') or event_count(state, 'change') != event_count(before, 'change'):
                raise AssertionError('Cancelled native input emitted DOM editing events')
        else:
            submit()
            state = wait(lambda s: s.get('value') == '2749' and event_count(s, 'input') >= 1 and event_count(s, 'change') >= 1,
                         'Native editing did not update DOM with input/change')
        if state.get('background') != 0:
            raise AssertionError('Modal background control was activated')
        passed(context + '/' + kind + (' cancel preserves DOM and events' if cancel else ' native editor updates DOM and input/change'))

    def test_select(multiple=False, context='plain'):
        open_widget('multiple' if multiple else 'select', context)
        open_native('网页选项')
        if not multiple:
            choose('Disabled Beta（不可用）')
            if not has_title('网页选项'):
                raise AssertionError('Disabled select option closed the dialog')
            state = snapshot()
            if state.get('selected') != ['a'] or event_count(state, 'input') or event_count(state, 'change'):
                raise AssertionError('Disabled select option changed DOM or emitted events')
        choose('Beta' if multiple else 'Gamma')
        if multiple:
            submit()
        expected = ['a', 'b'] if multiple else ['c']
        state = wait(lambda s: s.get('selected') == expected and event_count(s, 'input') >= 1 and event_count(s, 'change') >= 1,
                     'Select values or input/change events missing')
        if state.get('background') != 0:
            raise AssertionError('Select activated modal background')
        passed(context + (' multiple select' if multiple else ' select skips disabled option') + ' updates selected DOM and input/change')

    def test_range(context='plain'):
        open_widget('range', context)
        open_native('调整滑块')
        # SeekBar is the editor's initial focus; right changes its native progress.
        key(22, 2)
        submit()
        wait(lambda s: float(s.get('value', 0)) > 20 and event_count(s, 'input') >= 1 and event_count(s, 'change') >= 1,
             'Range dialog did not change DOM and dispatch input/change')
        passed(context + '/range arrows change slider DOM and input/change')

    def test_video():
        open_widget('video')
        wait(lambda s: s.get('duration', 0) >= 35 and s.get('time', 0) >= 11, 'Video fixture not ready')
        open_native('视频控制')
        choose_any(['播放', '播放 / 暂停', '播放/暂停', '播放 / 暂停视频'])
        state = wait(lambda s: not s.get('paused', True) and s.get('time', 0) > 12.2, 'Native video play did not start actual playback')
        passed('video native Play starts actual HTML5 playback')
        open_native('视频控制')
        choose_any(['暂停', '播放 / 暂停', '播放/暂停', '播放 / 暂停视频'])
        state = wait(lambda s: s.get('paused') is True, 'Native video Pause did not pause')
        paused_at = state['time']; time.sleep(.5)
        if abs(snapshot().get('time', 0) - paused_at) > .15:
            raise AssertionError('Video time advanced after Pause')
        passed('video native Pause stops actual HTML5 playback')
        open_native('视频控制')
        choose_any(['前进 10 秒', '快进 10 秒', '向前 10 秒', '前进10秒'])
        after = wait(lambda s: s.get('time', 0) >= paused_at + 8.5, 'Native forward seek did not advance currentTime')['time']
        open_native('视频控制')
        choose_any(['后退 10 秒', '快退 10 秒', '向后 10 秒', '后退10秒'])
        wait(lambda s: s.get('time', 0) <= after - 8.5, 'Native backward seek did not reduce currentTime')
        passed('video native +/-10 second seek changes actual currentTime')
        open_native('视频控制')
        choose_any(['静音', '切换静音'])
        wait(lambda s: s.get('muted') is True, 'Native Mute did not update video.muted')
        passed('video native Mute changes actual muted state')
        open_native('视频控制')
        for _ in range(14):
            if any(n.get('focused') == 'true' and n.get('class') == 'android.widget.SeekBar' for n in nodes()):
                break
            key(20)
        else:
            raise AssertionError('D-pad did not reach video progress SeekBar')
        before = snapshot()
        key(22, 4); choose('跳转到所选进度')
        wait(lambda s: event_count(s, 'seeked') > event_count(before, 'seeked') and abs(s.get('time', 0) - before.get('time', 0)) > .05,
             'Video progress editor did not seek')
        choose('返回网页')
        passed('video native progress editor changes playback position')

    result = {'result': 'FAIL', 'serial': args.serial, 'projector_test': physical, 'checks': checks, 'skipped': skipped}
    try:
        if not args.skip_video and not VIDEO.exists():
            import imageio_ffmpeg
            VIDEO.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error', '-y',
                            '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=8', '-t', '40', '-an',
                            '-c:v', 'libx264', '-profile:v', 'baseline', '-pix_fmt', 'yuv420p',
                            '-movflags', '+faststart', str(VIDEO)], check=True, timeout=60)
        adb('reverse', 'tcp:' + port, 'tcp:' + port); reverse_added = True
        crash_before = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')
        current_run = str(time.monotonic_ns())
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', 'http://127.0.0.1:' + port + '/widgets?run=' + current_run)
        wait(lambda s: s.get('kind') == 'text', 'Initial fixture did not load')
        original_mode = mode_dialog(); key(4)
        set_mode(0)
        if args.only_video:
            skipped.append('non-video widgets (--only-video)')
        else:
            for kind in ('text', 'password', 'textarea'):
                test_text(kind)
            test_text('text', cancel=True)
            test_select(); test_select(multiple=True); test_range()
            for kind in ('checkbox', 'radio'):
                open_widget(kind); key(23)
                wait(lambda s: s.get('checked') and event_count(s, 'input') >= 1 and event_count(s, 'change') >= 1,
                     kind + ' confirm did not toggle DOM and emit input/change')
                passed(kind + ' confirm toggles actual DOM with input/change')
            for context in ('modal', 'iframe', 'shadow'):
                test_text('text', context)
                test_select(context=context)
                test_range(context)
        if args.skip_video:
            skipped.append('video controls (--skip-video)')
        else:
            test_video()
        after = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')
        if after > crash_before:
            raise AssertionError('New browser crash record')
        passed('no new browser crash records during native widget regression')
        result['result'] = 'PASS_WITH_SKIPS' if skipped else 'PASS'
    except Exception as error:
        result['error'] = str(error)
        try:
            image = adb('exec-out', 'screencap', '-p')
            marker = bytes([137, 80, 78, 71, 13, 10, 26, 10])
            start = image.find(marker)
            if start >= 0:
                (OUT / (args.output_prefix + 'widgets-failure.png')).write_bytes(image[start:])
        except Exception:
            pass
        raise
    finally:
        result['metrics'] = snapshot()
        if original_mode is not None:
            try:
                key(4); set_mode(original_mode)
                result['restored_mode'] = ['tv', 'cursor', 'scroll'][original_mode]
            except Exception as error:
                result['restore_error'] = str(error); result['result'] = 'FAIL'
        if reverse_added:
            adb('reverse', '--remove', 'tcp:' + port, check=False)
        adb('shell', 'rm', '-f', ui_path, check=False)
        server.shutdown(); server.server_close()
        (OUT / (args.output_prefix + 'widgets-result.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False), flush=True)
    if result['result'] == 'FAIL':
        raise RuntimeError('Widget regression cleanup failed; see result JSON')


if __name__ == '__main__':
    main()
