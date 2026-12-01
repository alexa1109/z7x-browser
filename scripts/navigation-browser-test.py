#!/usr/bin/env python3
"""DOM integration checks. Requires Playwright and local Chrome/Edge.

--public checks public Bilibili pages using a fresh context, not personal cookies.
Desktop results do not substitute for projector or Android WebView tests.
Native scroll callback checks also use the existing .toolchain JDK/json-test.jar.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urljoin, urlsplit, urlunsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/device-checks'
CSS = '<style>body{margin:30px;font:24px sans-serif}button,a,input,[role],.card{display:inline-block;padding:20px;margin:10px;min-width:180px;min-height:30px}a,.card{cursor:pointer}</style>'


def java_block(source, opening):
    """Extract balanced Java braces, ignoring strings, chars and comments."""
    depth, quote, comment, escaped = 0, None, None, False
    i = opening
    while i < len(source):
        c, following = source[i], source[i:i + 2]
        if comment == '//':
            if c == '\n':
                comment = None
        elif comment == '/*':
            if following == '*/':
                comment = None
                i += 1
        elif quote:
            if escaped:
                escaped = False
            elif c == '\\':
                escaped = True
            elif c == quote:
                quote = None
        elif following in ('//', '/*'):
            comment = following
            i += 1
        elif c in ('"', "'"):
            quote = c
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return source[opening + 1:i]
        i += 1
    raise AssertionError('Cannot extract balanced production Java block')


def production_scroll_program(source, method, direction=1):
    declaration = re.search(r'\bvoid\s+' + re.escape(method) + r'\s*\(', source)
    if not declaration:
        raise AssertionError('Production scroll method is missing: ' + method)
    body = java_block(source, source.index('{', declaration.end()))
    calls = list(re.finditer(r'evaluateJavascript\(\s*(.*?)\s*,\s*value\s*->\s*\{', body, re.S))
    if len(calls) != 1:
        raise AssertionError('Expected one production scroll JavaScript callback: ' + method)
    expression = calls[0][1]
    amount_match = re.search(r'final\s+double\s+amount\s*=\s*direction\s*<\s*0\s*\?\s*(-?[\d.]+)\s*:\s*(-?[\d.]+)\s*;', body)
    amount = amount_match[1 if direction < 0 else 2] if amount_match else None
    tokens = list(re.finditer(r'"(?:\\.|[^"\\])*"|\bamount\b|\+', expression))
    if re.sub(r'\s+', '', re.sub(r'"(?:\\.|[^"\\])*"|\bamount\b|\+', '', expression)):
        raise AssertionError('Unsupported production JavaScript concatenation: ' + method)
    parts = []
    for index, token in enumerate(tokens):
        value = token[0]
        if index % 2:
            if value != '+':
                raise AssertionError('Malformed production JavaScript concatenation')
        elif value.startswith('"'):
            parts.append(json.loads(value))
        elif value == 'amount' and amount is not None:
            parts.append(amount)
        else:
            raise AssertionError('Unresolved production JavaScript expression')
    callback = java_block(body, calls[0].end() - 1)
    return ''.join(parts), callback


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--script', default='app/src/main/assets/tv-navigation.js')
    parser.add_argument('--output', default='navigation-browser-result.json')
    parser.add_argument('--public', action='store_true')
    args = parser.parse_args()
    script = (ROOT / args.script).read_text(encoding='utf-8-sig')
    checks, public = [], []
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        exe = next(x for x in [Path('C:/Program Files/Google/Chrome/Application/chrome.exe'),
                   Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')] if x.exists())
        browser = p.chromium.launch(executable_path=str(exe), headless=True)
        page = browser.new_page(viewport={'width': 1280, 'height': 720})
        if not args.public:
            # Preserve a real cross-origin frame without contacting its host.
            # All default fixtures must remain independent of public networks.
            page.route(re.compile(r'^https?://'), lambda route: route.fulfill(
                status=200, content_type='text/html', body='<!doctype html><title>Local frame fixture</title>'))

        def fixture(body):
            page.goto('about:blank')
            page.set_content('<!doctype html><meta charset=utf-8>' + CSS + body)
            page.evaluate(script)
            page.evaluate('window.__lanternTvFocusV1.setEnabled(true)')

        def api(method, *values):
            return page.evaluate('v => window.__lanternTvFocusV1[v[0]].apply(null,v.slice(1))', [method, *values])

        def selected():
            return page.evaluate('document.querySelector(\'[data-lantern-tv-focus="on"]\')?.id || null')

        def expect(value, reason):
            if not value:
                raise AssertionError(reason)

        def custom_cards():
            fixture('<div id=a class=card><span>A</span></div><div id=b class=card><span>B</span></div>'
                    '<script>window.clicked="";b.addEventListener("click",()=>window.clicked="b")</script>')
            api('move', 'down'); expect(selected() == 'a', 'script-bound card A not selected')
            api('move', 'right'); expect(selected() == 'b', 'script-bound card B not selected')
            pt = api('point'); expect(bool(pt), 'no click point')
            page.mouse.click(pt['x'] * 1280, pt['y'] * 720)
            expect(page.evaluate('window.clicked') == 'b', 'point did not activate selected card')

        def tiny_controls():
            fixture('<button id=tiny style="padding:0;border:0;width:4px;height:4px">T</button>'
                    '<div style="height:120px"></div><button id=normal>Normal</button>')
            api('move', 'down'); expect(selected() == 'tiny', 'small button was filtered from TV candidates')
            pt = api('point'); expect(pt and 0 < pt['x'] < 1 and 0 < pt['y'] < 1, 'small button has no safe hit point')
            page.mouse.click(pt['x'] * 1280, pt['y'] * 720)
            api('move', 'down'); expect(selected() == 'normal', 'navigation left small button geometry')

        def custom_element_pointer():
            fixture('<x-tv-action id=x style="display:inline-block;cursor:pointer;padding:12px">Custom action</x-tv-action>'
                    '<button id=normal>Normal</button><script>window.customClicked=false;x.addEventListener("click",()=>window.customClicked=true)</script>')
            api('move', 'down'); expect(selected() == 'x', 'custom pointer element was skipped')
            pt = api('point'); expect(pt, 'custom element has no activation point')
            page.mouse.click(pt['x'] * 1280, pt['y'] * 720)
            expect(page.evaluate('window.customClicked'), 'custom pointer element did not activate')

        def negative_tabindex():
            fixture('<div id=a role=menuitem tabindex=-1>Menu</div><button id=b tabindex=-1>Button</button>')
            api('move', 'down'); expect(selected() == 'a', 'ARIA menuitem with tabindex=-1 skipped')
            api('move', 'right'); expect(selected() == 'b', 'button with tabindex=-1 skipped')
            api('setEnabled', False)
            expect(page.locator('#a').get_attribute('tabindex') == '-1', 'site tabindex changed')

        def generic_root():
            for tab in ['-1', '0']:
                fixture('<div id=app tabindex=' + tab + ' style="min-height:900px"><button id=inside>Real control</button></div>')
                api('move', 'down')
                expect(selected() == 'inside', 'generic app root captured all its child controls')

        def covered():
            fixture('<button id=covered style="position:fixed;left:30px;top:30px">Covered</button>'
                    '<div style="position:fixed;inset:0;background:white;z-index:10"><button id=modal>Modal</button></div>')
            api('move', 'down'); expect(selected() == 'modal', 'covered background control selected')

        def hidden_parent():
            fixture('<div style="opacity:0"><button id=hidden>Hidden</button></div><button id=visible>Visible</button>')
            api('move', 'down'); expect(selected() == 'visible', 'transparent ancestor ignored')

        def dynamic_overlay():
            fixture('<button id=behind>Background</button><div style="height:1400px"></div><button id=bottom>Offscreen background</button>')
            api('move', 'down')
            page.evaluate("""document.body.insertAdjacentHTML('beforeend',
                '<div style="position:fixed;inset:0;background:white;z-index:10"><button id=modal style="margin-top:180px">Modal</button></div>')""")
            page.wait_for_timeout(310)
            api('move', 'down'); expect(selected() == 'modal', 'covered old focus did not recover into popup')
            api('move', 'down')
            expect(selected() == 'modal', 'offscreen background stole focus from popup')

        def fixed_corner():
            fixture('<button id=a>Top content</button><div style="height:800px"></div><button id=b>Next content</button>'
                    '<button id=corner style="position:fixed;bottom:5px;right:0;min-width:30px">Top</button>')
            api('move', 'down'); expect(selected() == 'a', 'top content not selected')
            api('move', 'down')
            expect(page.evaluate('scrollY') > 0 and selected() != 'corner', 'fixed corner button trapped down navigation')
            for _ in range(8):
                api('move', 'down')
                if selected() == 'b':
                    break
            expect(selected() == 'b' and api('point'), 'next content did not become reachable')

        def dynamic():
            fixture('<button id=a>A</button><div id=slot></div>')
            api('move', 'down')
            page.evaluate('slot.innerHTML=\'<div id=b class=card>Added later</div>\'')
            page.wait_for_timeout(310); api('move', 'down')
            expect(selected() == 'b', 'dynamic card unreachable')

        def frame():
            fixture('<iframe id=f style="width:650px;height:330px" srcdoc="<button id=inside style=\'margin:30px;padding:35px\' onclick=\'parent.frameClicked=true\'>Inside</button>"></iframe>')
            page.wait_for_function('document.querySelector("iframe").contentDocument.querySelector("button")')
            api('move', 'down')
            expect(page.evaluate('f.contentDocument.querySelector(\'[data-lantern-tv-focus="on"]\')?.id') == 'inside', 'iframe interior not selected')
            pt = api('point'); page.mouse.click(pt['x'] * 1280, pt['y'] * 720)
            expect(page.evaluate('window.frameClicked === true'), 'iframe click coordinates incorrect')

        def cross_origin_frame():
            # Cross-origin DOM cannot be inspected by design. The iframe itself
            # must still be a reachable target with a safe activation point.
            fixture('<iframe id=cross style="width:420px;height:180px" src="https://example.com/"></iframe>')
            api('move', 'down')
            expect(selected() == 'cross', 'cross-origin iframe target was skipped')
            pt = api('point'); expect(pt and 0 < pt['x'] < 1 and 0 < pt['y'] < 1, 'cross-origin iframe point missing')

        def covered_cross_origin_frame():
            fixture('<iframe id=cross sandbox srcdoc="Blocked frame" style="position:fixed;left:40px;top:40px;width:400px;height:200px;border:0"></iframe>'
                    '<div style="position:fixed;left:40px;top:40px;width:400px;height:200px;z-index:10"></div>'
                    '<button id=available style="position:fixed;left:40px;top:300px">Available</button>')
            api('move', 'down')
            expect(selected() == 'available', 'fully covered cross-origin frame captured focus')

        def partly_covered_cross_origin_frame():
            fixture('<iframe id=cross sandbox srcdoc="Partly covered frame" style="position:fixed;left:40px;top:40px;width:400px;height:200px;border:0"></iframe>'
                    '<div style="position:fixed;left:120px;top:70px;width:240px;height:140px;z-index:10"></div>')
            api('move', 'down'); expect(selected() == 'cross', 'partly visible frame was dropped')
            pt = api('point'); expect(pt, 'partly visible frame has no uncovered point')
            expect(page.evaluate('(p)=>document.elementFromPoint(p.x*innerWidth,p.y*innerHeight)===cross', pt),
                   'frame activation point is behind an overlay')

        def ancestor_hit_is_not_child():
            fixture('<style>#mask:after{content:"";position:absolute;inset:0;z-index:10}</style>'
                    '<div id=mask style="position:fixed;left:20px;top:20px;width:350px;height:180px"><button id=covered>Covered child</button></div>'
                    '<button id=available style="position:fixed;left:450px;top:40px">Available</button>')
            api('move', 'down')
            expect(selected() == 'available', 'hit on ancestor pseudo-element accepted as child click')

        def nonblocking_overlay():
            fixture('<button id=under>Clickable</button>'
                    '<div style="position:fixed;inset:0;pointer-events:none;z-index:10"></div>')
            api('move', 'down')
            expect(selected() == 'under' and api('point'), 'pointer-events:none overlay blocked a reachable control')

        def shadow():
            fixture('<div id=host></div><script>host.attachShadow({mode:"open"}).innerHTML="<button id=inside style=padding:40px>Inside</button>"</script>')
            api('move', 'down')
            expect(page.evaluate('host.shadowRoot.querySelector(\'[data-lantern-tv-focus="on"]\')?.id') == 'inside', 'shadow root not navigated')

        def nested():
            fixture('<div id=panel style="height:400px;width:700px;overflow:auto"><div style="height:1800px">Panel</div></div><div style="height:1500px">Outer</div>')
            r = api('scrollByAt', 0, 270, .3, .25, False)
            expect(r['moved'] and page.evaluate('panel.scrollTop') >= 260, 'nested panel not scrolled')
            expect(page.evaluate('scrollY') == 0, 'outer page moved before panel')
            page.evaluate('panel.scrollTop=panel.scrollHeight')
            api('scrollByAt', 0, 250, .3, .25, False)
            expect(page.evaluate('scrollY') >= 240, 'no parent chaining at boundary')

        def body_locked_panel():
            fixture('<style>html,body{height:100%;overflow:hidden;margin:0}</style><div id=panel style="height:100%;overflow:auto"><div style="height:2400px">Feed</div></div>')
            api('remoteScroll', 0, .65, .5, .5, False)
            expect(page.evaluate('panel.scrollTop') > 400, 'app scroller not moved')
            expect(page.evaluate('scrollY') == 0, 'locked background moved')

        def wheel_trap():
            fixture('<video id=movie controls style="height:900px;width:100%;background:#222"></video><div style="height:1600px">Below</div>'
                    '<script>movie.addEventListener("wheel",e=>e.preventDefault(),{passive:false})</script>')
            page.mouse.move(600, 350); page.mouse.wheel(0, 300); page.wait_for_timeout(200)
            expect(page.evaluate('scrollY') == 0, 'fixture did not reproduce consumed wheel')
            api('remoteScroll', 0, .65, .5, .5, False)
            expect(page.evaluate('scrollY') >= 400, 'remote trapped by player wheel handler')

        def long_text():
            fixture('<article style="height:2800px">Content without links</article>')
            api('move', 'down'); expect(page.evaluate('scrollY') > 350, 'no-target down scroll failed')
            api('move', 'up'); expect(page.evaluate('scrollY') < 10, 'up scroll failed')

        def offscreen():
            fixture('<button id=a>Top</button><div style="height:1700px">Article</div><button id=b>Bottom</button>')
            api('move', 'down')
            for _ in range(6):
                api('move', 'down')
                if selected() == 'b':
                    break
            expect(selected() == 'b' and api('point'), 'offscreen control not clickable')

        def playback_scroll():
            sample = ROOT / 'build/qa/navigation-test.mp4'
            if not sample.exists():
                raise RuntimeError('Local generated test video is missing')
            src = base64.b64encode(sample.read_bytes()).decode('ascii')
            fixture('<video id=movie muted loop playsinline controls style="height:680px;width:100%" src="data:video/mp4;base64,' + src + '"></video><div style="height:1700px">Below</div>')
            page.evaluate('movie.play()'); page.wait_for_function('movie.currentTime > 0.2 && !movie.paused')
            before = page.evaluate('movie.currentTime')
            api('remoteScroll', 0, .72, .5, .7, True); page.wait_for_timeout(300)
            expect(page.evaluate('scrollY') > 400, 'cannot scroll below playing video')
            expect(page.evaluate('movie.paused === false && movie.currentTime') > before, 'playback stopped')
            page.screenshot(path=str(OUT / 'local-inline-video-scroll.png'))
            page.evaluate('scrollTo(0,0)'); api('move', 'down'); api('activation')
            state = api('mediaState')
            expect(state and state['kind'] == 'media' and not state['paused'], 'media state reader lost active video')
            page.evaluate('movie.remove()')
            expect(api('mediaState') is None and api('media', 'pause', 0) is False, 'removed video remained controllable')

        def native_text():
            fixture('<input id=a value="old"><script>window.events=[];a.addEventListener("input",()=>events.push("input"));a.addEventListener("change",()=>events.push("change"))</script>')
            api('move', 'down'); control = api('activation')
            expect(control['kind'] == 'text' and control['value'] == 'old', 'text editor descriptor missing')
            value = '中文 "quotes"\nUnicode 🌙'
            expect(api('setValue', value), 'text edit not accepted')
            expect(page.locator('#a').input_value() == value.replace('\n', ''), 'text edit escaping failed')
            expect(page.evaluate('events') == ['input', 'change'], 'text did not emit browser input/change')
            page.evaluate('a.remove()')
            expect(api('setValue', 'stale') is False, 'detached editor remained writable')

        def native_select():
            fixture('<select id=a multiple><option selected>A</option><optgroup disabled label=Disabled><option>B</option></optgroup><option>C</option></select>'
                    '<script>window.events=[];a.addEventListener("input",()=>events.push("input"));a.addEventListener("change",()=>events.push("change"))</script>')
            api('move', 'down'); control = api('activation')
            expect(control['kind'] == 'select' and control['options'][1]['disabled'], 'disabled optgroup not described')
            expect(api('setSelect', [1]) is False and not page.evaluate('events.length'), 'disabled option was applied')
            expect(api('setSelect', [0, 2]), 'multiple selection rejected')
            expect(page.evaluate('[...a.selectedOptions].map(x=>x.text)') == ['A', 'C'], 'multiple select values wrong')
            expect(page.evaluate('events') == ['input', 'change'], 'select missing input/change')
            page.evaluate('a.options[1].selected=true')
            expect(api('setSelect', [1, 2]), 'existing disabled selection blocked valid multi-select edit')
            expect(page.evaluate('[...a.selectedOptions].map(x=>x.text)') == ['B', 'C'], 'existing disabled selection was lost')

        def native_range():
            fixture('<input id=a type=range min="-2" max="2" step="0.25" value="0">')
            api('move', 'down'); control = api('activation')
            expect(control['kind'] == 'range' and control['step'] == '0.25', 'range constraints missing')
            expect(api('setValue', '-1.25') and page.locator('#a').input_value() == '-1.25', 'fractional range value corrupted')

        def disabled_fieldset():
            fixture('<fieldset disabled><input id=disabled value=hidden></fieldset><button id=visible>Enabled</button>')
            api('move', 'down'); expect(selected() == 'visible', 'disabled fieldset child took focus')

        def transparent_modal():
            fixture('<button id=behind>Background</button><div style="height:1800px"></div>'
                    '<div role=dialog aria-modal=true style="position:fixed;right:0;top:180px;padding:20px"><button id=modal>Modal</button></div>')
            api('move', 'down'); expect(selected() == 'modal', 'transparent ARIA modal allowed background focus')
            for _ in range(4):
                api('remoteScroll', 0, .72, .5, .5, True)
            expect(page.evaluate('scrollY') == 0, 'page scrolled behind modal')
            page.evaluate('document.querySelector("[aria-modal]").remove()')
            page.wait_for_timeout(10); api('move', 'down')
            expect(selected() == 'behind', 'focus did not recover when modal closed')

        def native_frame_reflow():
            fixture('<button id=a>A</button>'); api('setEnabled', True, True); api('move', 'down')
            expect(page.locator('#a').evaluate('e=>getComputedStyle(e).outlineStyle') == 'none', 'native frame drew duplicate DOM outline')
            old = api('bounds'); page.set_viewport_size({'width': 640, 'height': 360})
            now = api('bounds'); expect(now and abs(now['right'] - old['right']) > .05, 'focus bounds stale after resize')
            page.set_viewport_size({'width': 1280, 'height': 720})

        def keyboard_custom_widget():
            fixture('<div id=a aria-haspopup=listbox>Popup trigger</div><div id=b aria-expanded=false>Disclosure</div>')
            api('move', 'down'); expect(selected() == 'a', 'custom popup trigger skipped')
            api('move', 'down'); expect(selected() == 'b', 'custom disclosure skipped')

        def native_scroll_callback_contract():
            # Execute the actual Java-embedded programs in Chromium, then pass
            # evaluateJavascript's one JSON layer to the actual Java callbacks.
            # Only Android lifecycle checks / scheduling are stubbed on host.
            source = (ROOT / 'app/src/main/java/com/lantern/tvbrowser/RemoteWebView.java').read_text(encoding='utf-8-sig')
            _, document_callback = production_scroll_program(source, 'scrollDocumentPage')
            host = subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'scripts/scroll-page-host-test.py'), '--json'],
                                  cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=90, check=True)
            host_result = json.loads(host.stdout)
            expect(host_result['result'] == 'PASS', 'Actual scrollPage scheduler/callback host checks failed')
            expect(host_result.get('accepted_native_immediate') is True
                   and host_result.get('false_fallback_retained') is True
                   and host_result.get('native_owner_negative_control') == 'PASS',
                   'Native ownership asynchronous/rejected-native regression coverage is missing')
            java = Path(os.environ.get('Z7X_JAVA_HOME', str(ROOT / '.toolchain/jdk')))
            json_jar = ROOT / '.toolchain/libraries/json-test.jar'
            expect(json_jar.is_file(), 'Existing host JSONObject test library is missing')
            host_source = '''import org.json.JSONObject;
public final class ScrollCallbackProbe {
    int pageGeneration=1, fallbacks=0, scheduledRetries=0;
    boolean isAttachedToWindow(){return true;}
    void scrollDocumentPage(int direction){fallbacks++;}
    void postDelayed(Runnable action,long delay){scheduledRetries++;}
    void document(final String value){final int generation=1;final int[] retries={0};
        new Runnable(){public void run(){
''' + document_callback + '''
        }}.run();
    }
    public static void main(String[] args){
        ScrollCallbackProbe probe=new ScrollCallbackProbe();
        probe.document(args[1]);
        System.out.println("{\\"fallbacks\\":"+probe.fallbacks+",\\"retries\\":"+probe.scheduledRetries+"}");
    }
}
'''
            work = ROOT / 'build/qa'
            work.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='scroll-callback-', dir=work) as directory:
                probe = Path(directory) / 'ScrollCallbackProbe.java'
                probe.write_text(host_source, encoding='utf-8')
                subprocess.run([str(java / 'bin/javac.exe'), '-encoding', 'UTF-8', '-cp', str(json_jar),
                                '-d', directory, str(probe)], capture_output=True, text=True, check=True)

                def consume(kind, wire):
                    run = subprocess.run([str(java / 'bin/java.exe'), '-cp', directory + os.pathsep + str(json_jar),
                                          'ScrollCallbackProbe', kind, wire], capture_output=True, text=True, check=True)
                    return json.loads(run.stdout)

                def encode(program):
                    # Returning JSON.stringify(object) from the production
                    # program makes this result a JSON string, not an object.
                    wire = page.evaluate('(program)=>JSON.stringify((0,eval)(program))', program)
                    parsed = json.loads(wire)
                    expect(isinstance(parsed, dict), 'Native scroll JavaScript returned a string instead of an object (double JSON encoding)')
                    return wire, parsed

                details = []
                for direction in (1, -1):
                    fixture('<div style="height:5200px">Native document scroll callback fixture</div>')
                    page.evaluate('scrollTo(0,1200)')
                    page.evaluate('''()=>{window.__scrollCalls=[];window.__originalScrollBy=window.scrollBy;
                        window.scrollBy=function(x,y){__scrollCalls.push([x,y]);return __originalScrollBy.call(window,x,y)};}''')
                    program, _ = production_scroll_program(source, 'scrollDocumentPage', direction)
                    wire, state = encode(program)
                    delta = (state['after'] - state['before']) * direction
                    height = page.evaluate('innerHeight')
                    expect(state['before'] == 1200 and height * .70 < delta < height * .90,
                           'Native document scroll did not report one signed page step')
                    dom = page.evaluate('({y:scrollY,calls:__scrollCalls})')
                    expect(dom['y'] == state['after'] and len(dom['calls']) == 1,
                           'Native document scroll result mismatches DOM or scrolls more than once: '
                           + json.dumps({'state': state, 'dom': dom}))
                    expect(consume('document', wire) == {'fallbacks': 0, 'retries': 0},
                           'Successful document scroll callback scheduled another fallback scroll')
                    expect(consume('document', json.dumps(wire))['retries'] == 1,
                           'Double-encoding negative control did not exercise the real JSONObject retry path')
                    details.append({'direction': direction, 'before': state['before'], 'after': state['after'],
                                    'document_retries': 0, 'page_fallbacks': 0})
                # Keep legitimate no-movement fallback/retry behavior covered.
                page.evaluate('scrollTo(0,0)')
                wire, state = encode(production_scroll_program(source, 'scrollDocumentPage', -1)[0])
                expect(state == {'before': 0, 'after': 0} and consume('document', wire)['retries'] == 1,
                       'Stationary boundary no longer retains the bounded retry path')
                original_viewport = dict(page.viewport_size)
                signed_cases = []
                try:
                    page.set_viewport_size({'width': 1280, 'height': 621})
                    for case in host_result['programs']:
                        fixture('<style>html,body{margin:0;padding:0}</style><div style="height:3463px">Signed page fixture</div>')
                        page.evaluate('(y)=>scrollTo(0,y)', case['before'])
                        _, baseline = encode(case['baseline'])
                        expect(abs(baseline['y'] - case['before']) <= 1
                               and baseline['viewport'] == 621 and baseline['maximum'] == 2842,
                               'CSS baseline geometry differs from host inputs: ' + case['name'])
                        page.evaluate('''(y)=>{scrollTo(0,y);window.__pageScrollWrites=[];
                            window.__originalScrollTo=window.scrollTo;window.scrollTo=function(x,y){
                                __pageScrollWrites.push(y);return __originalScrollTo.call(window,x,y);};}''', case['current'])
                        wire, corrected = encode(case['correction'])
                        after = page.evaluate('({y:scrollY,writes:__pageScrollWrites})')
                        expect(abs(corrected['y'] - case['expected']) <= 1
                               and abs(after['y'] - corrected['y']) <= 1,
                               'Actual fixed-target correction failed: ' + case['name'])
                        expected_writes = 0 if case['current'] == case['expected'] else 1
                        expect(len(after['writes']) == expected_writes,
                               'Native success duplicated a page or partial correction repeated: ' + case['name'])
                        # Re-observing the same fixed target must be idempotent.
                        encode(case['correction'])
                        expect(page.evaluate('__pageScrollWrites.length') == expected_writes,
                               'Repeating fixed-target correction added another relative page: ' + case['name'])
                        page.evaluate("window.__lanternPageScrollRequest='newer-request'")
                        stale = page.evaluate('(program)=>(0,eval)(program)', case['correction'])
                        expect(stale is None and page.evaluate('__pageScrollWrites.length') == expected_writes,
                               'Old renderer program changed a newer request: ' + case['name'])
                        signed_cases.append({'name': case['name'], 'before': case['before'],
                                             'native_observed_y': case['current'], 'after': after['y'],
                                             'document_writes': expected_writes, 'stale_program_blocked': True})
                finally:
                    page.set_viewport_size(original_viewport)
                return {'actual_java_callbacks': True, 'single_json_layer': True, 'scrolls': details,
                        'double_encoding_negative_controls': 'PASS', 'stationary_fallback_controls': 'PASS',
                        'accepted_native_async': True, 'native_owner_negative_control': 'PASS',
                        'scroll_page_host_assertions': host_result['assertions'], 'signed_page_cases': signed_cases}

        cases = [('script-bound pointer cards and real click', custom_cards), ('small controls retain a hit point', tiny_controls),
                 ('custom pointer elements are focusable', custom_element_pointer), ('negative tabindex and ARIA roles', negative_tabindex),
                 ('generic app root does not trap child controls', generic_root),
                 ('covered control excluded', covered), ('focus recovers when a popup covers the page', dynamic_overlay),
                 ('offscreen content before distant fixed corner buttons', fixed_corner),
                 ('transparent ancestor excluded', hidden_parent), ('dynamic card discovery', dynamic),
                 ('same-origin iframe and click coordinates', frame), ('cross-origin iframe remains reachable', cross_origin_frame),
                 ('fully covered cross-origin frame excluded', covered_cross_origin_frame),
                 ('partly covered frame uses an uncovered hit point', partly_covered_cross_origin_frame),
                 ('ancestor hit does not activate covered child', ancestor_hit_is_not_child),
                 ('nonblocking transparent overlay preserves target', nonblocking_overlay),
                 ('open shadow root', shadow), ('nested scroll and parent chaining', nested),
                 ('locked body app scroller', body_locked_panel), ('player wheel interception bypassed', wheel_trap),
                 ('TV scroll without controls', long_text), ('offscreen target clickable', offscreen), ('playing inline video scroll', playback_scroll),
                 ('native text edits emit input/change and reject stale controls', native_text),
                 ('native select honors disabled groups and multiple values', native_select),
                 ('native range preserves negative fractional steps', native_range),
                 ('disabled fieldset descendants excluded', disabled_fieldset),
                 ('transparent modal traps focus and scrolling', transparent_modal),
                 ('native frame has no duplicate outline and follows resize', native_frame_reflow),
                 ('ARIA popup and disclosure controls discovered', keyboard_custom_widget),
                 ('native scroll JSON callbacks avoid duplicate fallback scrolling', native_scroll_callback_contract)]
        for name, function in cases:
            try:
                details = function(); checks.append({'name': name, 'result': 'PASS'})
                if details is not None:
                    checks[-1]['details'] = details
            except Exception as e:
                checks.append({'name': name, 'result': 'FAIL', 'detail': str(e)[:500]})
            print(json.dumps(checks[-1]), flush=True)

        if args.public:
            page.close()
            for url in ['https://www.bilibili.com/', 'https://m.bilibili.com/']:
                page = browser.new_page(viewport={'width': 1280, 'height': 720})
                result = {'url': url, 'environment': 'desktop Chrome, fresh context'}
                try:
                    response = page.goto(url, wait_until='domcontentloaded', timeout=25000)
                    page.wait_for_timeout(4000)
                    result.update(http_status=response.status if response else None, title=page.title(),
                                  video_links=page.locator('a[href*="/video/"]').count())
                    if not response or response.status >= 400 or not result['video_links']:
                        result['result'] = 'BLOCKED_OR_NOT_RENDERED'
                    else:
                        page.evaluate(script); page.evaluate('window.__lanternTvFocusV1.setEnabled(true)')
                        points, steps = [], []
                        for d in ['down', 'right', 'right', 'down', 'down']:
                            page.evaluate('(d)=>window.__lanternTvFocusV1.move(d)', d)
                            points.append(page.evaluate('window.__lanternTvFocusV1.point()'))
                            steps.append(page.evaluate("""() => {
                                const e=document.querySelector('[data-lantern-tv-focus="on"]');
                                return {tag:e?.tagName, text:e?.textContent?.trim().slice(0,70), y:scrollY};
                            }"""))
                        y = page.evaluate('scrollY')
                        for _ in range(3):
                            page.evaluate('window.__lanternTvFocusV1.remoteScroll(0,.72,.5,.5,true)')
                        result.update(scroll_before=y, scroll_after=page.evaluate('scrollY'),
                                      focus_points=sum(bool(x) for x in points), navigation_steps=steps)
                        page.screenshot(path=str(OUT / ('bilibili-mobile-local.png' if '://m.' in url else 'bilibili-desktop-local.png')))
                        page.evaluate('window.__lanternTvFocusV1.remoteScroll(0,-5,.5,.5,true)')
                        page.evaluate('window.__lanternTvFocusV1.setEnabled(false);window.__lanternTvFocusV1.setEnabled(true)')
                        selected_video = None
                        path = ['down'] * 12 + ['right', 'down'] * 6
                        for step, direction in enumerate(path):
                            page.evaluate('(d)=>window.__lanternTvFocusV1.move(d)', direction)
                            candidate = page.evaluate("""() => {
                                const e=document.querySelector('[data-lantern-tv-focus="on"]');
                                const a=e?.closest('a[href*="/video/"]');
                                const pt=window.__lanternTvFocusV1.point();
                                return a && pt ? {href:a.href, target:a.target, point:pt} : null;
                            }""")
                            if candidate:
                                selected_video = candidate
                                result['video_card_focus_step'] = step + 1
                                break
                            page.wait_for_timeout(120)
                        result['video_card_reachable'] = bool(selected_video)
                        page.screenshot(path=str(OUT / ('bilibili-mobile-card-focus.png' if '://m.' in url else 'bilibili-desktop-card-focus.png')))
                        result['result'] = 'PASS' if (
                            result['focus_points'] >= 3 and result['scroll_after'] > y and selected_video) else 'FAIL'
                        if '://www.' in url and selected_video:
                            parsed = urlsplit(urljoin(url, selected_video['href']))
                            video_url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, '', ''))
                            video_page = None
                            vr = {'url': video_url, 'environment': 'desktop Chrome, fresh context'}
                            try:
                                # Confirm using the actual selected hit point, not direct URL navigation.
                                pt = page.evaluate('window.__lanternTvFocusV1.point()')
                                if not pt:
                                    raise AssertionError('Selected video card no longer has a clickable point')
                                if selected_video['target'] == '_blank':
                                    with page.expect_popup(timeout=15000) as opened:
                                        page.mouse.click(pt['x'] * 1280, pt['y'] * 720)
                                    video_page = opened.value
                                else:
                                    page.mouse.click(pt['x'] * 1280, pt['y'] * 720)
                                    video_page = page
                                video_page.wait_for_load_state('domcontentloaded', timeout=25000)
                                video_page.wait_for_url('**/video/**', timeout=15000)
                                vr['opened_by_focused_card'] = True
                                video_page.wait_for_timeout(4000)
                                vr['title'] = video_page.title()
                                already_playing = video_page.locator('video').evaluate_all('(vs)=>vs.some(v=>!v.paused)')
                                if not already_playing:
                                    player = video_page.locator('.bpx-player-container').first
                                    try:
                                        if player.count():
                                            player.hover(timeout=2000)
                                        play = video_page.locator('.bpx-player-ctrl-play').first
                                        if play.count() and play.is_visible():
                                            play.click(timeout=3000)
                                            vr['play_action'] = 'normal visible play-control click'
                                        else:
                                            vr['play_action'] = 'no visible play control'
                                    except Exception as e:
                                        vr['play_action'] = 'unavailable: ' + str(e)[:350]
                                try:
                                    video_page.wait_for_function(
                                        'Array.from(document.querySelectorAll("video")).some(v=>v.currentTime>.2&&!v.paused)',
                                        timeout=10000)
                                except Exception:
                                    vr['playback_wait'] = 'not observed within 10 seconds'
                                video_state = '(vs)=>vs.map(v=>({time:v.currentTime,paused:v.paused,readyState:v.readyState,error:v.error?v.error.code:null}))'
                                video_page.screenshot(path=str(OUT / 'bilibili-video-before-scroll.png'))
                                video_page.evaluate(script); video_page.evaluate('window.__lanternTvFocusV1.setEnabled(true)')
                                points2 = []
                                for d in ['down', 'right', 'down', 'down', 'down']:
                                    video_page.evaluate('(d)=>window.__lanternTvFocusV1.move(d)', d)
                                    points2.append(video_page.evaluate('window.__lanternTvFocusV1.point()'))
                                before_y = video_page.evaluate('scrollY')
                                vr['videos_before_scroll'] = video_page.locator('video').evaluate_all(video_state)
                                for _ in range(3):
                                    video_page.evaluate('window.__lanternTvFocusV1.remoteScroll(0,.72,.5,.5,true)')
                                    video_page.wait_for_timeout(250)
                                vr['videos_after_scroll'] = video_page.locator('video').evaluate_all(video_state)
                                vr.update(scroll_before=before_y, scroll_after=video_page.evaluate('scrollY'),
                                          focus_points=sum(bool(x) for x in points2))
                                vr['playback_observed'] = any(
                                    not a['paused'] and not b['paused'] and b['time'] > a['time'] + .2
                                    for a, b in zip(vr['videos_before_scroll'], vr['videos_after_scroll']))
                                vr['result'] = ('PASS' if vr['playback_observed'] else 'PAGE_SCROLL_PASS') if (
                                    vr['scroll_after'] > before_y and vr['focus_points'] >= 3) else 'FAIL'
                                video_page.screenshot(path=str(OUT / 'bilibili-video-local.png'))
                            except Exception as e:
                                vr.update(result='BLOCKED_OR_NOT_RENDERED', detail=str(e)[:300])
                            if video_page and video_page != page:
                                video_page.close()
                            public.append(vr); print(json.dumps(vr, ensure_ascii=True), flush=True)
                except Exception as e:
                    result.update(result='BLOCKED_OR_NOT_RENDERED', detail=str(e)[:300])
                page.close()
                public.append(result); print(json.dumps(result, ensure_ascii=True), flush=True)
        browser.close()
    fixture_result = 'PASS' if all(x['result'] == 'PASS' for x in checks) else 'FAIL'
    public_result = ('FAIL' if any(x['result'] == 'FAIL' for x in public) else
                     'PASS' if public and all(x['result'] == 'PASS' for x in public) else
                     'PARTIAL' if public else 'NOT_RUN')
    overall = 'FAIL' if 'FAIL' in [fixture_result, public_result] else 'PARTIAL' if public_result == 'PARTIAL' else 'PASS'
    result = {'result': overall, 'fixture_result': fixture_result, 'public_result': public_result,
              'environment': 'desktop Chromium DOM integration, not projector', 'checks': checks, 'public_pages': public}
    (OUT / args.output).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    raise SystemExit(0 if overall == 'PASS' else 2 if overall == 'PARTIAL' else 1)


if __name__ == '__main__':
    main()
