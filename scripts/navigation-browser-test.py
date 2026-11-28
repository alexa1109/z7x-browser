#!/usr/bin/env python3
"""DOM integration checks. Requires Playwright and local Chrome/Edge.

--public checks public Bilibili pages using a fresh context, not personal cookies.
Desktop results do not substitute for projector or Android WebView tests.
"""
import argparse
import base64
import json
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/device-checks'
CSS = '<style>body{margin:30px;font:24px sans-serif}button,a,input,[role],.card{display:inline-block;padding:20px;margin:10px;min-width:180px;min-height:30px}a,.card{cursor:pointer}</style>'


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

        cases = [('script-bound pointer cards and real click', custom_cards), ('negative tabindex and ARIA roles', negative_tabindex),
                 ('generic app root does not trap child controls', generic_root),
                 ('covered control excluded', covered), ('focus recovers when a popup covers the page', dynamic_overlay),
                 ('offscreen content before distant fixed corner buttons', fixed_corner),
                 ('transparent ancestor excluded', hidden_parent), ('dynamic card discovery', dynamic),
                 ('same-origin iframe and click coordinates', frame), ('open shadow root', shadow), ('nested scroll and parent chaining', nested),
                 ('locked body app scroller', body_locked_panel), ('player wheel interception bypassed', wheel_trap),
                 ('TV scroll without controls', long_text), ('offscreen target clickable', offscreen), ('playing inline video scroll', playback_scroll)]
        for name, function in cases:
            try:
                function(); checks.append({'name': name, 'result': 'PASS'})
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
