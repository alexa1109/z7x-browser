#!/usr/bin/env python3
"""Real Android D-pad / pointer / video checks on an emulator or opted-in device.

No WebView debugging or JavaScript bridge is enabled. The controlled page
reports its own scroll/playback state to a loopback HTTP server over adb reverse.
Requires Pillow for native cursor observations and imageio-ffmpeg if the fixture video is absent.
Emulators and physical devices use native dialogs and restore the original
navigation mode; neither reads private application files nor requests root.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import threading
import time
import http.server
from urllib.parse import urlsplit, parse_qs
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/device-checks'
MENU_GROUPS = ('网页与窗口', '收藏与记录', '外观与设置', '网络与投屏', '全部工具')
MENU_ACTIONS = (
    ('输入网址 / 搜索',), ('后退',), ('前进',), ('重新加载',), ('返回主页',),
    ('收藏当前网页',), ('我的收藏',), ('最近访问',), ('网页操作模式（TV / 光标 / 翻页）',),
    ('切换为移动版网页', '切换为桌面版网页'), ('网页缩放 / 文字大小',), ('FlClash · 订阅与 VPN',),
    ('隐私、备份与兼容性',), ('退出全屏浏览', '全屏浏览'), ('电脑投屏',),
    ('退出视频全屏并向下翻页', '向下翻页（越过播放器）'), ('向上翻页',), ('标签页管理',),
    ('在网页中查找',), ('下载管理',), ('搜索引擎',), ('Google 账号与收藏同步',),
    ('打开 FlClash',), ('添加当前页到首页快捷入口',), ('四窗口浏览（2 × 2）',), ('外观与布局',),
    ('手机遥控（本地网络）', '手机遥控设置（已开启）'))
MODE_LABELS = ('TV 焦点（兼容）：部分网页控件需改用光标',
               '光标模式（推荐）：短按微调，长按加速，边缘滚动', '翻页模式：方向键滚动页面')
MENU_TITLES = {'groups': '浏览工具', 'actions': '浏览工具 · 全部工具', 'mode': '网页操作模式'}
PLAY_STATES = frozenset(('not_requested', 'pending', 'fulfilled', 'rejected', 'unavailable', 'threw'))
PLAY_ERRORS = frozenset(('', 'AbortError', 'NotAllowedError', 'NotSupportedError', 'InvalidStateError',
                         'SecurityError', 'NetworkError', 'TypeError', 'OtherError'))
FRAME_SOURCES = frozenset(('webkit_decoded_frames', 'quality_non_dropped_frames', 'unavailable'))


def menu_choices(scope):
    if scope == 'groups':
        return tuple((label,) for label in MENU_GROUPS)
    if scope == 'mode':
        return tuple((label,) for label in MODE_LABELS)
    if scope == 'actions':
        return MENU_ACTIONS
    raise AssertionError('Unknown native menu scope')


def native_menu_nodes(nodes):
    """Do not let DOM accessibility labels prove native dialog selection."""
    parents = {id(child): node for node in nodes for child in node}
    result = []
    for node in nodes:
        ancestor, visited, web = node, set(), False
        while ancestor is not None and id(ancestor) not in visited:
            visited.add(id(ancestor))
            if ancestor.get('class', '').endswith('WebView'):
                web = True
                break
            ancestor = parents.get(id(ancestor))
        if not web:
            result.append(node)
    return result


def menu_observation(nodes, scope):
    """Only known public labels/indices and booleans; never arbitrary UI text."""
    nodes = native_menu_nodes(nodes)
    titles = [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]
    title_scope = next((name for name, title in MENU_TITLES.items() if titles == [title]),
                       'none' if not titles else 'other')
    lists = [n for n in nodes if n.get('class') == 'android.widget.ListView'
             and n.get('resource-id', '').endswith('/select_dialog_listview')]
    observation = {'scope': scope, 'title_scope': title_scope, 'ready': False,
                   'list_count': len(lists), 'selected_index': None, 'selected_label': None,
                   'visible_indices': [], 'unknown_selected_row': False, 'list_owns_focus': False,
                   'footer_focused': any(n.get('class') == 'android.widget.Button'
                                         and n.get('focused') == 'true' for n in nodes)}
    if title_scope != scope or len(lists) != 1:
        return observation
    labels = menu_choices(scope)
    observation['list_owns_focus'] = any(n.get('focused') == 'true' for n in lists[0].iter('node'))
    lookup = {label: index for index, choices in enumerate(labels) for label in choices}
    rows = [n for n in lists[0] if n.tag == 'node']
    selected = []
    for row in rows:
        children = list(row.iter('node'))
        known = {(lookup[n.get('text')], n.get('text')) for n in children if n.get('text') in lookup}
        row_active = any(n.get('selected') == 'true' or n.get('focused') == 'true' for n in children)
        if len(known) == 1:
            index, label = next(iter(known))
            observation['visible_indices'].append(index)
            if row_active:
                selected.append((index, label))
        elif row_active:
            observation['unknown_selected_row'] = True
    if (len(selected) == 1 and not observation['unknown_selected_row']
            and observation['list_owns_focus'] and not observation['footer_focused']):
        observation['selected_index'], observation['selected_label'] = selected[0]
    elif len(selected) > 1:
        observation['unknown_selected_row'] = True
    observation['ready'] = bool(rows) and not observation['unknown_selected_row']
    return observation


def menu_navigation_key(observed, scope, target_index):
    """Center needs matching native scope, focus, public index AND label."""
    choices = menu_choices(scope)
    if type(target_index) is not int or not 0 <= target_index < len(choices):
        raise AssertionError('Invalid native menu target; no keys sent')
    if observed.get('title_scope') != scope or not observed.get('ready'):
        raise AssertionError('Native menu selection is unavailable or ambiguous; no Center sent')
    selected = observed.get('selected_index')
    if selected is not None:
        if (type(selected) is not int or not 0 <= selected < len(choices)
                or observed.get('selected_label') not in choices[selected]
                or not observed.get('list_owns_focus') or observed.get('footer_focused')):
            raise AssertionError('Native row label, index or focus disagrees; no Center sent')
        return 23 if selected == target_index else (20 if selected < target_index else 19)
    return 19 if observed.get('footer_focused') else 20


def proxy_checkbox_observation(nodes):
    """Known native proxy dialog state only; never arbitrary UI text."""
    nodes = native_menu_nodes(nodes)
    titles = [n.get('text', '') for n in nodes if n.get('resource-id', '').endswith('/alertTitle')]
    boxes = [n for n in nodes if n.get('class') == 'android.widget.CheckBox']
    exact = [n for n in boxes if n.get('text') == '高级：启用本浏览器的应用代理']
    expand = [n for n in nodes if n.get('class') == 'android.widget.Button'
              and n.get('text') == '高级设置 · 应用代理 / 旧版配置']
    collapse = [n for n in nodes if n.get('class') == 'android.widget.Button'
                and n.get('text') in ('收起高级设置', '收起高级设置（应用代理已启用）')]
    owned = titles == ['FlClash · 订阅与 VPN']
    valid = (len(exact) == 1 and all(exact[0].get(k) in ('true', 'false')
                                   for k in ('checked', 'enabled')))
    ready = owned and len(boxes) == 1 and valid
    observed = {'owned_dialog': owned, 'ready': ready, 'native_checkbox_count': len(boxes),
                'exact_checkbox_count': len(exact), 'expand_button_count': len(expand),
                'collapse_button_count': len(collapse), 'checkbox_attributes_valid': valid}
    if ready:
        observed['checkbox'] = {k: exact[0].get(k) == 'true' for k in ('checked', 'enabled')}
    return observed


def safe_scroll_sample(state):
    """Allowlisted fixture identity and numeric/boolean page telemetry only."""
    sample = {}
    fixture = state.get('test')
    if fixture in ('/cards', '/pointer-edges', '/video', '/nested', '/plain'):
        sample['fixture'] = fixture
    nav = state.get('navigationId')
    if isinstance(nav, str) and re.fullmatch(r'[0-9]+', nav):
        sample['navigation_id'] = nav
    for key in ('reportSequence', 'y', 'panel', 'time', 'documentHeight'):
        value = state.get(key)
        if type(value) in (int, float) and math.isfinite(value):
            sample[key] = value
    for key in ('paused', 'fullscreen'):
        if type(state.get(key)) is bool:
            sample[key] = state[key]
    viewport = state.get('viewport')
    height = viewport.get('height') if isinstance(viewport, dict) else None
    if type(height) in (int, float) and math.isfinite(height):
        sample['viewport_height'] = height
    return sample


def safe_media_diagnostic(value):
    """Bounded fixture telemetry only; never media URLs or exception messages."""
    if not isinstance(value, dict):
        return {}
    sample = {}
    limits = {'readyState': 4, 'networkState': 3, 'errorCode': 4, 'playClicks': 1_000_000,
              'fullscreenRequests': 1_000_000, 'decodedFrames': 1_000_000_000,
              'droppedFrames': 1_000_000_000, 'totalVideoFrames': 1_000_000_000}
    for key, maximum in limits.items():
        item = value.get(key)
        if type(item) is int and 0 <= item <= maximum:
            sample[key] = item
        elif item is None and key in ('decodedFrames', 'droppedFrames', 'totalVideoFrames'):
            sample[key] = None
    for key in ('fullscreenRequested', 'ended', 'seeking', 'sourceIsFixture'):
        if type(value.get(key)) is bool:
            sample[key] = value[key]
    for key, allowed in (('playPromiseState', PLAY_STATES), ('playErrorName', PLAY_ERRORS),
                         ('frameCounterSource', FRAME_SOURCES)):
        item = value.get(key)
        if isinstance(item, str):
            if item in allowed:
                sample[key] = item
            elif key == 'playErrorName':
                sample[key] = 'OtherError'
    for key in ('buffered', 'seekable'):
        ranges = value.get(key, [])
        sample[key] = [list(pair) for pair in ranges[:8]
                       if isinstance(pair, list) and len(pair) == 2
                       and all(type(n) in (int, float) and math.isfinite(n)
                               and 0 <= n <= 1_000_000_000 for n in pair)
                       and pair[0] <= pair[1]] if isinstance(ranges, list) else []
    return sample


def safe_media_sample(state):
    sample = safe_scroll_sample(state)
    if state.get('readyState') in ('loading', 'interactive', 'complete'):
        sample['document_ready_state'] = state['readyState']
    sample['mediaDiagnostic'] = safe_media_diagnostic(state.get('mediaDiagnostic'))
    return sample


def video_progress_matches(state, baseline, minimum_time, advance=0):
    """A fresh real click must advance both media time and decoded frames."""
    current, before = safe_media_sample(state), safe_media_sample(baseline)
    media, previous = current['mediaDiagnostic'], before['mediaDiagnostic']
    frames, previous_frames = media.get('decodedFrames'), previous.get('decodedFrames')
    return (fresh_scroll_report(state, baseline) and current.get('fixture') == '/video'
            and media.get('playClicks') == 1 and media.get('errorCode') == 0
            and media.get('playPromiseState') in ('fulfilled', 'unavailable')
            and media.get('frameCounterSource') in FRAME_SOURCES - {'unavailable'}
            and media.get('frameCounterSource') == previous.get('frameCounterSource')
            and type(frames) is int and type(previous_frames) is int and frames > previous_frames
            and current.get('paused') is False
            and current.get('time', 0) > max(minimum_time, before.get('time', 0) + advance))


def fresh_scroll_report(state, before):
    current, baseline = safe_scroll_sample(state), safe_scroll_sample(before)
    sequence, previous = current.get('reportSequence'), baseline.get('reportSequence')
    return (current.get('fixture') is not None and current.get('navigation_id') is not None
            and current.get('fixture') == baseline.get('fixture')
            and current.get('navigation_id') == baseline.get('navigation_id')
            and type(sequence) is int and type(previous) is int and sequence > previous
            and state.get('readyState') == 'complete')
HTML = r'''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Remote navigation regression</title><style>
html,body{margin:0;background:#10171d;color:white;font:24px sans-serif}
button,.card{display:inline-block;margin:25px;padding:22px;min-width:200px;border:2px solid #567;background:#234;color:white;font:24px sans-serif;cursor:pointer}
video{display:block;width:100%;height:900px;background:#222}#panel{height:100vh;overflow:auto}h1,p{padding:20px}
</style></head><body><div id=content></div><script>
var test=location.pathname, navigationMatch=/(?:^|&)navigation=([^&]*)/.exec(location.search.slice(1)),
 navigationId=navigationMatch?decodeURIComponent(navigationMatch[1]):null, reportSequence=0, clicks=[], hover=null, movie=null, panel=null,
 playClicks=0,playPromiseState='not_requested',playErrorName='',fullscreenRequests=0;
function finiteNumber(value){return typeof value==='number'&&isFinite(value)?value:null;}
function safeErrorName(error){var name=error&&error.name;return ['AbortError','NotAllowedError','NotSupportedError','InvalidStateError','SecurityError','NetworkError','TypeError'].indexOf(name)>=0?name:'OtherError';}
function mediaRanges(value){var result=[];try{for(var i=0;i<Math.min(value.length,8);i++)result.push([finiteNumber(value.start(i)),finiteNumber(value.end(i))]);}catch(e){}return result;}
function mediaDiagnostic(){
 var quality=null,frames=null,dropped=null,source='unavailable';
 try{if(movie&&movie.getVideoPlaybackQuality)quality=movie.getVideoPlaybackQuality();}catch(e){}
 if(movie&&typeof movie.webkitDecodedFrameCount==='number'){frames=finiteNumber(movie.webkitDecodedFrameCount);source='webkit_decoded_frames';}
 else if(quality&&finiteNumber(quality.totalVideoFrames)!==null&&finiteNumber(quality.droppedVideoFrames)!==null){frames=Math.max(0,quality.totalVideoFrames-quality.droppedVideoFrames);source='quality_non_dropped_frames';}
 if(quality)dropped=finiteNumber(quality.droppedVideoFrames);else if(movie)dropped=finiteNumber(movie.webkitDroppedFrameCount);
 return {readyState:movie?movie.readyState:0,networkState:movie?movie.networkState:0,errorCode:movie&&movie.error?movie.error.code:0,
  buffered:movie?mediaRanges(movie.buffered):[],seekable:movie?mediaRanges(movie.seekable):[],
  decodedFrames:frames,droppedFrames:dropped,totalVideoFrames:quality?finiteNumber(quality.totalVideoFrames):null,frameCounterSource:source,
  playClicks:playClicks,playPromiseState:playPromiseState,playErrorName:playErrorName,
  fullscreenRequests:fullscreenRequests,fullscreenRequested:fullscreenRequests>0,ended:movie?movie.ended:false,seeking:movie?movie.seeking:false,
  sourceIsFixture:!!(movie&&movie.currentSrc===location.protocol+'//'+location.host+'/navigation-test.mp4')};
}
if(test==='/cards'){
 content.innerHTML='<div id=a class=card><span>A custom card</span></div><div id=b class=card tabindex=-1 role=menuitem>B menu item</div><div style="height:1600px"></div>';
 document.getElementById('b').addEventListener('click',function(){clicks.push('b');});
}else if(test==='/nested'){
 document.documentElement.style.overflow='hidden';document.body.style.overflow='hidden';
 content.innerHTML='<div id=panel><h1>Overflow feed</h1><div style="height:2800px;background:linear-gradient(#123,#579)">Inner scrolling content</div></div>';
 panel=document.getElementById('panel');
}else if(test==='/pointer-edges'){
 document.documentElement.style.overflow='hidden';document.body.style.overflow='hidden';
 content.innerHTML='<style>.edge{position:fixed;box-sizing:border-box;margin:0;padding:0;min-width:0;width:16px;height:16px;font:9px sans-serif;border:1px solid white;background:#345}#edge-top{top:1px;left:calc(50% - 8px)}#edge-bottom{bottom:1px;left:calc(50% - 8px)}#edge-left{left:1px;top:calc(50% - 8px)}#edge-right{right:1px;top:calc(50% - 8px)}</style><button class=edge id=edge-top>T</button><button class=edge id=edge-bottom>B</button><button class=edge id=edge-left>L</button><button class=edge id=edge-right>R</button>';
 Array.prototype.forEach.call(document.querySelectorAll('.edge'),function(b){b.onclick=function(){clicks.push(b.id);};});
}else if(test==='/plain'){
 content.innerHTML='<h1>Text without controls</h1><div style="height:2800px;background:linear-gradient(#123,#579)">No interactive targets</div>';
}else{
 content.innerHTML='<button id=play>Play test video</button><button id=full>Fullscreen video</button><video id=movie controls loop playsinline webkit-playsinline preload=auto src=/navigation-test.mp4></video><div style="height:2400px;background:linear-gradient(#123,#579)"><h1>Content below video</h1></div>';
 movie=document.getElementById('movie');
 document.getElementById('play').onclick=function(){var attempt=++playClicks;playPromiseState='pending';playErrorName='';try{var promise=movie.play();if(promise&&typeof promise.then==='function')promise.then(function(){if(attempt===playClicks)playPromiseState='fulfilled';},function(error){if(attempt===playClicks){playPromiseState='rejected';playErrorName=safeErrorName(error);}});else playPromiseState='unavailable';}catch(error){playPromiseState='threw';playErrorName=safeErrorName(error);}};
 document.getElementById('full').onclick=function(){var f=movie.requestFullscreen||movie.webkitRequestFullscreen;if(f){fullscreenRequests++;f.call(movie);}};
 movie.addEventListener('wheel',function(e){e.preventDefault();},{passive:false});
}
document.addEventListener('mousemove',function(e){hover={x:e.clientX,y:e.clientY};});
function report(){var f=document.querySelector('[data-lantern-tv-focus="on"]'),rects={};
 Array.prototype.forEach.call(document.querySelectorAll('button'),function(b){var q=b.getBoundingClientRect();rects[b.id]={left:q.left,top:q.top,width:q.width,height:q.height};});
 var r={test:test,navigationId:navigationId,reportSequence:++reportSequence,readyState:document.readyState,
 y:Math.round(scrollY),panel:panel?Math.round(panel.scrollTop):0,
 time:movie?movie.currentTime:0,paused:movie?movie.paused:true,fullscreen:!!(document.fullscreenElement||document.webkitFullscreenElement),
 focus:f?f.id:null,clicks:clicks,hover:hover,viewport:{width:innerWidth,height:innerHeight,dpr:devicePixelRatio},
  documentHeight:Math.max(document.documentElement.scrollHeight,document.body.scrollHeight),rects:rects,mediaDiagnostic:mediaDiagnostic()};
 var x=new XMLHttpRequest();x.open('POST','/metrics');x.send(JSON.stringify(r));}
setInterval(report,160);report();</script></body></html>'''


def page_scroll_expectation(before, direction):
    """Require a meaningful page step, capped by remaining document space."""
    viewport = float(before.get('viewport', {}).get('height', 0))
    height = float(before.get('documentHeight', 0))
    y = float(before.get('y', 0))
    if direction not in (-1, 1) or viewport <= 0 or height < viewport:
        raise AssertionError('Missing or invalid page geometry for directional scroll check')
    maximum = max(0., height - viewport)
    if not -1 <= y <= maximum + 1:
        raise AssertionError('Starting scroll position is outside document bounds')
    available = y if direction < 0 else maximum - y
    if available <= 0:
        raise AssertionError('Cannot verify directional page movement at the destination boundary')
    return {'test': before.get('test'), 'direction': direction, 'before_y': y,
            'minimum_delta': min(available, max(1., viewport * .4)), 'maximum_y': maximum}


def page_scroll_matches(expected, state):
    if state.get('test') != expected['test'] or 'y' not in state:
        return False
    y = float(state['y'])
    viewport = float(state.get('viewport', {}).get('height', 0))
    height = float(state.get('documentHeight', 0))
    if (viewport <= 0 or height < viewport or not -1 <= y <= height - viewport + 1
            or not -1 <= y <= expected['maximum_y'] + 1):
        return False
    delta = (y - expected['before_y']) * expected['direction']
    return delta > 0 and delta >= expected['minimum_delta'] - 1


def android_vpn_state(connectivity, browser_uid):
    """Read current agents, not VPN installation or a historical dump entry.

    Android's system default can remain Wi-Fi while an eligible UID uses a VPN.
    NetworkCapabilities UID ranges must therefore be applied to the browser UID.
    Only compact network IDs/booleans are returned, never the raw network dump.
    """
    default = re.search(r'(?im)^\s*Active default network:\s*(\d+|none|undefined|null)', connectivity)
    if not default:
        raise AssertionError('Android connectivity dump has no readable active-default-network state')
    default_id = int(default[1]) if default[1].isdigit() else None
    starts = list(re.finditer(r'(?m)^[ \t]*(?:\d+:\s*)?NetworkAgentInfo[\[{]', connectivity))
    vpn_networks, eligible = [], []
    agents = []
    for i, match in enumerate(starts):
        block = connectivity[match.start():starts[i + 1].start() if i + 1 < len(starts) else len(connectivity)]
        # Agent descriptions are normally one line; a blank line ends the
        # multiline form before unrelated requests/policies and their UID ranges.
        block = re.split(r'\n[ \t]*\n', block, maxsplit=1)[0]
        if re.search(r'(?:Transports:|TRANSPORTS:)', block.splitlines()[0]):
            block = block.splitlines()[0]
        network = re.search(r'\bnetwork\{(\d+)\}|\bnetId[=: ]+(\d+)', block)
        if not network:
            raise AssertionError('Cannot identify a current Android network agent')
        network_id = int(next(value for value in network.groups() if value is not None))
        if re.search(r'\b(?:DISCONNECTED|DISCONNECTING)\b', block):
            continue
        transports = re.search(r'(?:Transports:|TRANSPORTS:)\s*([^\n]*?)(?:Capabilities:|CAPABILITIES:|\])', block)
        if not transports:
            raise AssertionError('Cannot read transports for current Android network ' + str(network_id))
        is_vpn = bool(re.search(r'\bVPN\b', transports[1]))
        agents.append(network_id)
        if not is_vpn:
            continue
        vpn_networks.append(network_id)
        uid_field = re.search(r'\bUids?:\s*(?:<\{([^}]*)\}>|\{([^}]*)\}|([0-9][0-9, \t-]*))', block)
        applies = True  # Null NetworkCapabilities UIDs means unrestricted.
        if uid_field:
            uid_text = next(value for value in uid_field.groups() if value is not None).strip()
            if uid_text and not re.fullmatch(r'\d+(?:\s*-\s*\d+)?(?:\s*,\s*\d+(?:\s*-\s*\d+)?)*', uid_text):
                raise AssertionError('VPN UID ranges could not be read')
            ranges = re.findall(r'(\d+)(?:\s*-\s*(\d+))?', uid_text)
            applies = any(int(low) <= browser_uid <= int(high or low) for low, high in ranges)
        elif re.search(r'\bUids?:', block):
            raise AssertionError('Unrecognized VPN UID range format')
        if applies:
            eligible.append(network_id)
    if default_id is not None and default_id not in agents:
        raise AssertionError('Active default network missing from current Android agents')
    if len(eligible) > 1:
        raise AssertionError('Multiple VPN networks apply to browser UID; active application network is ambiguous')
    return {'browser_uid': browser_uid, 'system_default_network': default_id,
            'vpn_networks': vpn_networks, 'browser_vpn_networks': eligible,
            'browser_active_network': eligible[0] if eligible else default_id,
            'browser_vpn_active': bool(eligible)}


class AdbActionError(RuntimeError):
    """Safe process diagnostics without command arguments or captured contents."""
    def __init__(self, details):
        self.details = details
        super().__init__('ADB action failed: ' + json.dumps(details, sort_keys=True))


def adb_action(parts):
    actions = [(('shell', 'uiautomator', 'dump'), 'uiautomator.dump'),
               (('exec-out', 'cat', '/sdcard/lantern-runtime.xml'), 'uiautomator.read'),
               (('shell', 'input', 'keyevent'), 'input.keyevent'),
               (('shell', 'input', 'tap'), 'input.tap'),
               (('shell', 'am', 'start'), 'activity.start'),
               (('shell', 'am', 'force-stop'), 'activity.force_stop'),
               (('shell', 'dumpsys'), 'system.dump'),
               (('exec-out', 'screencap'), 'screenshot.capture'),
               (('reverse',), 'network.reverse')]
    return next((name for prefix, name in actions if tuple(parts[:len(prefix)]) == prefix), 'adb.command')


def adb_output_status(value, action):
    if not value:
        return 'empty'
    if action == 'uiautomator.dump':
        normalized = b' '.join(value.lower().split())
        # Return our own fixed strings, never an excerpt containing a URL,
        # page title, XML node or other output appended to a matching line.
        signatures = [(b'could not get idle state', 'uiautomator could not get idle state'),
                      (b'null root node', 'uiautomator returned null root node'),
                      (b'could not get root node', 'uiautomator could not get root node'),
                      (b'could not dump window hierarchy', 'uiautomator could not dump window hierarchy')]
        for marker, safe in signatures:
            if marker in normalized:
                return safe
    return 'nonempty output omitted'


def checked_adb(base, parts, runner=subprocess.run):
    action = adb_action(parts)
    try:
        process = runner(base + list(parts), capture_output=True, timeout=30)
    except subprocess.TimeoutExpired as error:
        raise AdbActionError({'action': action, 'returncode': None, 'reason': 'timeout',
                              'stdout': adb_output_status(error.stdout, action),
                              'stderr': adb_output_status(error.stderr, action)}) from None
    if process.returncode:
        raise AdbActionError({'action': action, 'returncode': process.returncode, 'reason': 'nonzero_exit',
                              'stdout': adb_output_status(process.stdout, action),
                              'stderr': adb_output_status(process.stderr, action)})
    return process.stdout


def read_ui_hierarchy(adb, result, sleep=time.sleep):
    """Retry only read-only hierarchy acquisition; never replay user input."""
    result['ui_read_calls'] = result.get('ui_read_calls', 0) + 1
    call = result['ui_read_calls']
    last = None
    for attempt in range(1, 4):
        began = time.monotonic()
        try:
            adb('shell', 'uiautomator', 'dump', '--compressed', '/sdcard/lantern-runtime.xml')
            data = adb('exec-out', 'cat', '/sdcard/lantern-runtime.xml')
            if not data.lstrip().startswith(b'<?xml'):
                raise RuntimeError('Hierarchy output has no XML declaration; contents omitted')
            try:
                root = ET.fromstring(data)
            except ET.ParseError:
                raise RuntimeError('Hierarchy output is malformed XML; contents omitted') from None
            if root.tag != 'hierarchy':
                raise RuntimeError('Hierarchy output has an unexpected root element; contents omitted')
            nodes = list(root.iter('node'))
            if not nodes:
                raise RuntimeError('Hierarchy output has no nodes; contents omitted')
            if attempt > 1:
                result.setdefault('ui_read_attempts', []).append(
                    {'call': call, 'attempt': attempt, 'status': 'recovered',
                     'elapsed_ms': round((time.monotonic() - began) * 1000)})
            return nodes
        except AdbActionError as error:
            if error.details['action'] not in ('uiautomator.dump', 'uiautomator.read'):
                raise
            last = str(error)
            diagnostic = error.details
        except RuntimeError as error:
            last = str(error)
            diagnostic = {'action': 'uiautomator.parse', 'reason': last}
        result.setdefault('ui_read_attempts', []).append(
            {'call': call, 'attempt': attempt, 'status': 'failed', 'diagnostic': diagnostic,
             'elapsed_ms': round((time.monotonic() - began) * 1000)})
        if attempt < 3:
            result['ui_read_retries'] = result.get('ui_read_retries', 0) + 1
            sleep(.25)
    raise RuntimeError('UIAutomator hierarchy unavailable after 3 read attempts; last failure: ' + str(last))


def argument_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', default='emulator-5554')
    parser.add_argument('--physical-device', action='store_true')
    parser.add_argument('--host-self-test', action='store_true', help='Run offline pure driver checks and exit without ADB or files')
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--only-pointer', action='store_true', help='Run cursor precision, edge clicks and video/nested scrolling only')
    scope.add_argument('--skip-pointer', action='store_true', help='Run remaining navigation and VPN checks after a separate pointer regression')
    scope.add_argument('--only-video', action='store_true', help='Run one real remote-cursor single-video sentinel with time and decoded-frame progression')
    parser.add_argument('--keep-process', action='store_true', help='With --only-video only: require and preserve the already-running browser process')
    parser.add_argument('--output-prefix', default='')
    return parser


def parse_arguments(argv=None):
    parser = argument_parser()
    args = parser.parse_args(argv)
    if args.keep_process and not args.only_video:
        parser.error('--keep-process requires --only-video')
    return args


def browser_pid(output):
    """Read only the exact main-package numeric PID from Android ps output."""
    pids = []
    for line in output.decode('utf-8', 'replace').splitlines():
        columns = line.split()
        if (len(columns) >= 3 and columns[-1] == 'com.lantern.tvbrowser'
                and re.fullmatch(r'[0-9]{1,10}', columns[1])
                and 0 < int(columns[1]) < 2 ** 31):
            pids.append(int(columns[1]))
    if len(pids) > 1:
        raise AssertionError('Multiple main-browser process PIDs are ambiguous')
    return pids[0] if pids else None


def browser_process_observation(read_pid, phase, clock=time.time):
    """Best-effort identity evidence, separate from legacy cleanup PID fields."""
    phases = ('initial_launch_complete', 'video_launch_complete',
              'video_observation_pass_before_cleanup', 'video_observation_fail_before_cleanup',
              'test_body_end_before_cleanup')
    sample = {'phase': phase if phase in phases else 'unknown', 'pid': None,
              'status': 'unavailable', 'observed_at_unix_ms': None}
    try:
        pid = read_pid()
        if pid is None:
            sample['status'] = 'absent'
        elif type(pid) is int and 0 < pid < 2 ** 31:
            sample.update(pid=pid, status='observed')
        else:
            sample['reason'] = 'invalid_pid'
    except Exception:
        # Never serialize command output or mask the primary playback failure.
        sample['reason'] = 'pid_read_failed'
    try:
        timestamp = clock()
        if type(timestamp) in (int, float) and math.isfinite(timestamp) and 0 <= timestamp < 10 ** 12:
            sample['observed_at_unix_ms'] = int(timestamp * 1000)
    except Exception:
        pass
    return sample


def host_self_test():
    """Pure host checks: no ADB, fixture server, media generation or writes."""
    import unittest

    def hierarchy(scope='actions', indices=(14, 15, 16), selected=15, focused=True, footer=False):
        root = ET.Element('hierarchy')
        ET.SubElement(root, 'node', {'class': 'android.widget.TextView',
                                    'resource-id': 'android:id/alertTitle', 'text': MENU_TITLES[scope]})
        listing = ET.SubElement(root, 'node', {'class': 'android.widget.ListView',
                                             'resource-id': 'android:id/select_dialog_listview',
                                             'focused': str(focused).lower()})
        for index in indices:
            row = ET.SubElement(listing, 'node', {'class': 'android.widget.LinearLayout',
                                                'selected': str(index == selected).lower()})
            ET.SubElement(row, 'node', {'class': 'android.widget.CheckedTextView',
                                       'text': menu_choices(scope)[index][0],
                                       'checked': str(index == selected).lower()})
        if footer:
            ET.SubElement(root, 'node', {'class': 'android.widget.Button', 'focused': 'true',
                                        'text': 'PRIVATE_FOOTER_VALUE'})
        return root

    def observed(root, scope='actions'):
        return menu_observation(list(root.iter('node')), scope)

    def isolated_video_and_cleanup():
        # Compile only the real nested driver and cleanup; all device/file
        # dependencies are replaced by host mocks in the tests below.
        import ast
        tree = ast.parse(Path(__file__).read_text(encoding='utf-8'))
        main_node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        video_node = next(n for n in main_node.body
                          if isinstance(n, ast.FunctionDef) and n.name == 'start_video_fixture')
        test_node = next(n for n in main_node.body if isinstance(n, ast.Try) and n.finalbody)
        return (compile(ast.Module(body=[video_node], type_ignores=[]), '<host-video>', 'exec'),
                compile(ast.Module(body=test_node.finalbody, type_ignores=[]), '<host-cleanup>', 'exec'))

    class DriverChecks(unittest.TestCase):
        def test_public_label_absolute_index_and_real_focus(self):
            state = observed(hierarchy())
            self.assertEqual(state['visible_indices'], [14, 15, 16])
            self.assertEqual(state['selected_index'], 15)
            self.assertEqual(state['selected_label'], MENU_ACTIONS[15][0])
            self.assertEqual(menu_navigation_key(state, 'actions', 15), 23)
            self.assertEqual(menu_navigation_key(state, 'actions', 16), 20)
            self.assertEqual(menu_navigation_key(state, 'actions', 14), 19)
            state['selected_label'] = MENU_ACTIONS[16][0]
            with self.assertRaises(AssertionError):
                menu_navigation_key(state, 'actions', 15)

        def test_footer_does_not_activate_stale_selected_row(self):
            for focused in (False, True):
                state = observed(hierarchy(focused=focused, footer=True))
                self.assertIsNone(state['selected_index'])
                self.assertEqual(menu_navigation_key(state, 'actions', 15), 19)
                self.assertNotIn('PRIVATE_FOOTER_VALUE', json.dumps(state))

        def test_checked_mode_is_not_directional_focus(self):
            root = hierarchy('mode', (0, 1, 2), selected=1)
            for node in root.iter('node'):
                node.attrib.pop('selected', None)
            state = observed(root, 'mode')
            self.assertIsNone(state['selected_index'])
            self.assertEqual(menu_navigation_key(state, 'mode', 1), 20)
            self.assertIsNone(observed(hierarchy(focused=False))['selected_index'])

        def test_web_content_cannot_prove_native_menu(self):
            root = ET.Element('hierarchy')
            web = ET.SubElement(root, 'node', {'class': 'android.webkit.WebView'})
            for node in list(hierarchy()):
                web.append(node)
            state = observed(root)
            self.assertFalse(state['ready'])
            self.assertEqual(state['list_count'], 0)
            with self.assertRaises(AssertionError):
                menu_navigation_key(state, 'actions', 15)

        def test_unknown_or_ambiguous_selection_fails_without_text_leak(self):
            root = hierarchy()
            listing = root.find("node[@class='android.widget.ListView']")
            ET.SubElement(listing, 'node', {'class': 'android.widget.TextView', 'selected': 'true',
                                          'text': 'PRIVATE_EDITABLE_TOKEN', 'content-desc': 'PRIVATE_ACCOUNT'})
            state = observed(root)
            self.assertFalse(state['ready'])
            self.assertTrue(state['unknown_selected_row'])
            self.assertNotIn('PRIVATE_', json.dumps(state))
            with self.assertRaises(AssertionError):
                menu_navigation_key(state, 'actions', 15)
            root = hierarchy(selected=14)
            list(root.find("node[@class='android.widget.ListView']"))[1].set('selected', 'true')
            self.assertFalse(observed(root)['ready'])

        def test_dynamic_public_labels_and_scope_guard(self):
            root = hierarchy(indices=(15,), selected=15)
            root.find(".//node[@class='android.widget.CheckedTextView']").set('text', MENU_ACTIONS[15][1])
            self.assertEqual(menu_navigation_key(observed(root), 'actions', 15), 23)
            with self.assertRaises(AssertionError):
                menu_navigation_key(observed(root, 'groups'), 'groups', 4)
            with self.assertRaises(AssertionError):
                menu_navigation_key(observed(root), 'actions', -1)

        def test_meaningful_page_step_threshold_is_preserved(self):
            before = {'test': '/video', 'y': 0, 'viewport': {'height': 621}, 'documentHeight': 3463}
            expected = page_scroll_expectation(before, 1)
            self.assertAlmostEqual(expected['minimum_delta'], 248.4)
            for y in (0, 16, 150, 247):
                self.assertFalse(page_scroll_matches(expected, dict(before, y=y)))
            for y in (248, 249, 492, 597):
                self.assertTrue(page_scroll_matches(expected, dict(before, y=y)))
            up = dict(before, y=597)
            self.assertTrue(page_scroll_matches(page_scroll_expectation(up, -1), before))
            self.assertFalse(page_scroll_matches(page_scroll_expectation(up, -1), dict(before, y=598)))
            edge = dict(before, y=2800)
            self.assertEqual(page_scroll_expectation(edge, 1)['minimum_delta'], 42)

        def test_safe_sample_omits_text_urls_and_nonfinite_values(self):
            state = {'test': '/video', 'navigationId': '4', 'reportSequence': 9, 'y': 150,
                     'time': float('nan'), 'panel': float('inf'), 'paused': False, 'fullscreen': True,
                     'documentHeight': 3463, 'viewport': {'height': 621, 'url': 'PRIVATE_URL'},
                     'text': 'PRIVATE_TEXT', 'url': 'PRIVATE_SUBSCRIPTION', 'hover': {'x': 1}}
            sample = safe_scroll_sample(state)
            self.assertEqual(sample, {'fixture': '/video', 'navigation_id': '4', 'reportSequence': 9,
                                     'y': 150, 'paused': False, 'fullscreen': True,
                                     'documentHeight': 3463, 'viewport_height': 621})
            self.assertNotIn('PRIVATE_', json.dumps(sample, allow_nan=False))
            self.assertEqual(safe_scroll_sample({'test': 'PRIVATE_URL', 'navigationId': 'PRIVATE_TOKEN',
                                                 'viewport': None, 'y': True}), {})

        def test_fresh_report_requires_same_navigation_and_increasing_sequence(self):
            before = {'test': '/video', 'navigationId': '4', 'reportSequence': 9, 'readyState': 'complete'}
            self.assertTrue(fresh_scroll_report(dict(before, reportSequence=10), before))
            for changes in ({'reportSequence': 9}, {'reportSequence': 8}, {'reportSequence': True},
                            {'reportSequence': float('inf')}, {'reportSequence': 10, 'navigationId': '5'},
                            {'reportSequence': 10, 'test': '/plain'},
                            {'reportSequence': 10, 'readyState': 'loading'}):
                self.assertFalse(fresh_scroll_report(dict(before, **changes), before))
            self.assertFalse(fresh_scroll_report({}, {}))

        def test_media_diagnostics_serialize_only_bounded_allowlisted_values(self):
            state = {'test': '/video', 'navigationId': '7', 'reportSequence': 3,
                     'readyState': 'complete', 'time': .5, 'paused': False, 'url': 'PRIVATE_URL',
                     'mediaDiagnostic': {'readyState': 4, 'networkState': 2, 'errorCode': 0,
                         'playPromiseState': 'fulfilled', 'playErrorName': 'PRIVATE_EXCEPTION',
                         'decodedFrames': 7, 'droppedFrames': 0, 'totalVideoFrames': 7,
                         'frameCounterSource': 'webkit_decoded_frames', 'playClicks': 1,
                         'fullscreenRequests': 0, 'fullscreenRequested': False,
                         'buffered': [[0, 8], [8, 3], [0, float('nan')], ['PRIVATE_RANGE', 2]],
                         'seekable': [[0, 8]], 'sourceIsFixture': True, 'message': 'PRIVATE_ERROR'}}
            sample = safe_media_sample(state)
            self.assertEqual(sample['document_ready_state'], 'complete')
            self.assertEqual(state['readyState'], 'complete')
            self.assertEqual(sample['mediaDiagnostic']['readyState'], 4)
            self.assertEqual(sample['mediaDiagnostic']['buffered'], [[0, 8]])
            self.assertEqual(sample['mediaDiagnostic']['playErrorName'], 'OtherError')
            self.assertNotIn('PRIVATE_', json.dumps(sample, allow_nan=False))
            for name in PLAY_ERRORS:
                self.assertEqual(safe_media_diagnostic({'playErrorName': name})['playErrorName'], name)
            for name in PLAY_STATES:
                self.assertEqual(safe_media_diagnostic({'playPromiseState': name})['playPromiseState'], name)
            invalid = safe_media_diagnostic({'readyState': True, 'networkState': 4, 'errorCode': -1,
                'playPromiseState': 'PRIVATE_STATE', 'frameCounterSource': 'PRIVATE_SOURCE',
                'decodedFrames': float('inf'), 'playClicks': True, 'buffered': [[0, 1]] * 20})
            self.assertEqual(invalid, {'droppedFrames': None, 'totalVideoFrames': None,
                                       'buffered': [[0, 1]] * 8, 'seekable': []})
            self.assertEqual(safe_media_diagnostic('PRIVATE_MEDIA'), {})

        def test_video_progress_requires_real_single_click_time_frames_and_fresh_identity(self):
            baseline = {'test': '/video', 'navigationId': '7', 'reportSequence': 3,
                        'readyState': 'complete', 'time': 0, 'paused': True,
                        'mediaDiagnostic': {'decodedFrames': 1, 'frameCounterSource': 'webkit_decoded_frames',
                                            'playClicks': 0, 'playPromiseState': 'not_requested', 'errorCode': 0}}
            state = dict(baseline, reportSequence=4, time=.5, paused=False,
                         mediaDiagnostic=dict(baseline['mediaDiagnostic'], decodedFrames=6,
                                              playClicks=1, playPromiseState='fulfilled'))
            self.assertTrue(video_progress_matches(state, baseline, .35))
            continued = dict(state, reportSequence=5, time=.9,
                             mediaDiagnostic=dict(state['mediaDiagnostic'], decodedFrames=11))
            self.assertTrue(video_progress_matches(continued, state, .35, advance=.35))
            for changes in ({'decodedFrames': 1}, {'decodedFrames': None}, {'playClicks': 0},
                            {'playClicks': 2}, {'errorCode': 3}, {'playPromiseState': 'pending'},
                            {'playPromiseState': 'rejected'}, {'playPromiseState': 'threw'},
                            {'playPromiseState': 'PRIVATE_STATE'}, {'frameCounterSource': 'unavailable'}):
                failed = dict(state, mediaDiagnostic=dict(state['mediaDiagnostic'], **changes))
                self.assertFalse(video_progress_matches(failed, baseline, .35), changes)
            for changes in ({'time': 0}, {'time': .35}, {'paused': True}, {'navigationId': '8'},
                            {'reportSequence': 3}, {'readyState': 'loading'}):
                self.assertFalse(video_progress_matches(dict(state, **changes), baseline, .35), changes)
            self.assertFalse(video_progress_matches(dict(continued, time=.6), state, .35, advance=.35))
            self.assertFalse(video_progress_matches(dict(continued,
                mediaDiagnostic=dict(continued['mediaDiagnostic'], decodedFrames=6)), state, .35, advance=.35))

        def test_single_video_scope_and_keep_process_options_are_explicit(self):
            from contextlib import redirect_stderr
            args = parse_arguments(['--only-video', '--keep-process'])
            self.assertTrue(args.only_video and args.keep_process)
            self.assertFalse(args.only_pointer or args.skip_pointer)
            self.assertFalse(parse_arguments([]).keep_process)
            for options in (['--only-video', '--only-pointer'], ['--only-video', '--skip-pointer'],
                            ['--only-pointer', '--skip-pointer'], ['--keep-process'],
                            ['--keep-process', '--only-pointer'], ['--keep-process', '--skip-pointer']):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    parse_arguments(options)
                self.assertEqual(error.exception.code, 2)

        def test_browser_pid_is_exact_numeric_identity_only(self):
            output = (b'USER PID PPID VSZ RSS WCHAN ADDR S NAME\n'
                      b'u0_a1 123 1 0 0 0 0 S com.lantern.tvbrowser\n'
                      b'u0_a1 124 1 0 0 0 0 S com.lantern.tvbrowser:renderer\n'
                      b'PRIVATE_USER 125 1 0 0 0 0 S PRIVATE_PACKAGE\n')
            self.assertEqual(browser_pid(output), 123)
            self.assertIsNone(browser_pid(b'u0_a1 PRIVATE_PID 1 com.lantern.tvbrowser'))
            self.assertIsNone(browser_pid(b''))
            with self.assertRaises(AssertionError):
                browser_pid(output + b'u0_a1 126 1 0 0 0 0 S com.lantern.tvbrowser\n')

        def test_process_observation_is_bounded_sanitized_and_nonfatal(self):
            from unittest.mock import Mock
            for value, status in ((123, 'observed'), (None, 'absent'),
                                  (True, 'unavailable'), ('PRIVATE_PID', 'unavailable'),
                                  (-1, 'unavailable'), (2 ** 31, 'unavailable')):
                with self.subTest(value=value):
                    sample = browser_process_observation(lambda: value, 'video_launch_complete', lambda: 1.25)
                    self.assertEqual(sample['status'], status)
                    self.assertEqual(sample['pid'], 123 if status == 'observed' else None)
                    self.assertEqual(sample['observed_at_unix_ms'], 1250)
                    self.assertNotIn('PRIVATE_', json.dumps(sample, allow_nan=False))
            sample = browser_process_observation(Mock(side_effect=RuntimeError('PRIVATE_ADB_OUTPUT')),
                                                 'PRIVATE_PHASE', Mock(side_effect=RuntimeError('PRIVATE_CLOCK')))
            self.assertEqual(sample, {'phase': 'unknown', 'pid': None, 'status': 'unavailable',
                                     'reason': 'pid_read_failed', 'observed_at_unix_ms': None})
            for timestamp in (True, float('nan'), float('inf'), -1, 10 ** 12, 'PRIVATE_TIMESTAMP'):
                self.assertIsNone(browser_process_observation(lambda: 123, 'initial_launch_complete',
                                                             lambda: timestamp)['observed_at_unix_ms'])

        def test_actual_video_captures_before_cleanup_without_replacing_failure_or_legacy_pid(self):
            from types import SimpleNamespace
            from unittest.mock import Mock
            video_code, cleanup_code = isolated_video_and_cleanup()
            for fail_at in (None, 'open', 'initial_playback', 'continued_playback'):
                for diagnostic_fails in (False, True):
                    with self.subTest(fail_at=fail_at, diagnostic_fails=diagnostic_fails):
                        events, saved_reports = [], []
                        current_pid = [111]
                        primary = RuntimeError('PRIMARY_PLAYBACK_FAILURE')
                        report = {'result': 'PASS' if fail_at is None else 'FAIL',
                                  'pid_before': None, 'pid_after': 111,
                                  'pid_after_phase': 'test_body_complete_before_cleanup'}

                        def read_pid():
                            events.append(('read_pid', current_pid[0]))
                            if diagnostic_fails and current_pid[0] == 111:
                                raise RuntimeError('PRIVATE_DIAGNOSTIC_OUTPUT')
                            return current_pid[0]

                        def open_page(path):
                            events.append(('open', path))
                            if fail_at == 'open' and path == '/video':
                                raise primary
                            current_pid[0] = 111
                            return {}

                        def fake_adb(*parts):
                            events.append(('adb', parts))
                            if parts[:3] == ('shell', 'am', 'force-stop'):
                                current_pid[0] = None
                            elif parts[:3] == ('shell', 'am', 'start'):
                                current_pid[0] = 222

                        class ReportSink:
                            def __truediv__(self, name):
                                return self

                            def write_text(self, value, encoding):
                                saved_reports.append(json.loads(value))

                        waits = [{}, {}]
                        if fail_at in ('initial_playback', 'continued_playback'):
                            waits[0 if fail_at == 'initial_playback' else 1] = primary
                        namespace = {'result': report, 'latest': {}, 'open_page': open_page,
                            'read_browser_pid': read_pid, 'browser_process_observation': browser_process_observation,
                            'safe_media_sample': safe_media_sample, 'viewport_bounds': lambda: (),
                            'native_target': lambda *a: (), 'move_to': lambda *a: None,
                            'key': lambda *a: events.append(('key', a)),
                            'wait_next_report': lambda *a: {}, 'wait': Mock(side_effect=waits),
                            'video_progress_matches': video_progress_matches, 'original_mode': 0,
                            'args': SimpleNamespace(keep_process=False, output_prefix=''),
                            'adb': fake_adb, 'mode': lambda *a: None, 'wait_browser_window': lambda: None,
                            'reverse_added': False, 'port': '0',
                            'server': SimpleNamespace(shutdown=lambda: None, server_close=lambda: None),
                            'OUT': ReportSink(), 'json': json, 'time': SimpleNamespace(sleep=lambda *a: None),
                            'primary_error': primary if fail_at else None}
                        exec(video_code, namespace)
                        if fail_at:
                            with self.assertRaises(RuntimeError) as caught:
                                namespace['start_video_fixture']('host fixture', driver='cursor')
                            self.assertIs(caught.exception, primary)
                            events.append(('outer_failure_screenshot',))
                        else:
                            self.assertEqual(namespace['start_video_fixture']('host fixture', driver='cursor'), {})
                        sample = report['video_start_diagnostics'][0]
                        ending = sample['process_at_observation_end']
                        self.assertEqual(ending['phase'], 'video_observation_'
                                         + ('fail' if fail_at else 'pass') + '_before_cleanup')
                        self.assertEqual(ending['pid'], None if diagnostic_fails else 111)
                        self.assertEqual(ending['status'], 'unavailable' if diagnostic_fails else 'observed')
                        self.assertEqual('process_after_video_launch' in sample, fail_at != 'open')
                        if fail_at != 'open':
                            self.assertEqual(sample['process_after_video_launch']['phase'], 'video_launch_complete')
                        if fail_at:
                            screenshot_index = events.index(('outer_failure_screenshot',))
                            self.assertEqual(events[screenshot_index - 1], ('read_pid', 111))
                        exec(cleanup_code, namespace)
                        self.assertEqual(report['process_before_cleanup']['pid'], None if diagnostic_fails else 111)
                        self.assertEqual(report['process_before_cleanup']['phase'], 'test_body_end_before_cleanup')
                        self.assertEqual(report['pid_after'], 222)
                        self.assertEqual(report['pid_after_phase'], 'cleanup_final')
                        self.assertEqual(ending['pid'], None if diagnostic_fails else 111)
                        self.assertNotIn('cleanup_errors', report)
                        self.assertEqual(len(saved_reports), 1)
                        self.assertNotIn('PRIVATE_', json.dumps(saved_reports, allow_nan=False))

        def test_proxy_checkbox_accepts_disabled_exact_native_control(self):
            root = ET.Element('hierarchy')
            ET.SubElement(root, 'node', {'class': 'android.widget.TextView',
                'resource-id': 'android:id/alertTitle', 'text': 'FlClash · 订阅与 VPN'})
            ET.SubElement(root, 'node', {'class': 'android.widget.CheckBox',
                'text': '高级：启用本浏览器的应用代理', 'checked': 'false', 'enabled': 'false'})
            ET.SubElement(root, 'node', {'class': 'android.widget.EditText', 'text': 'PRIVATE_SETTING'})
            observed = proxy_checkbox_observation(list(root.iter('node')))
            self.assertTrue(observed['ready'])
            self.assertEqual(observed['checkbox'], {'checked': False, 'enabled': False})
            self.assertNotIn('PRIVATE_', json.dumps(observed))

        def test_proxy_checkbox_rejects_dom_spoof_and_wrong_title(self):
            root = ET.Element('hierarchy')
            title = ET.SubElement(root, 'node', {'class': 'android.widget.TextView',
                'resource-id': 'android:id/alertTitle', 'text': 'Other dialog'})
            box = ET.SubElement(root, 'node', {'class': 'android.widget.CheckBox',
                'text': '高级：启用本浏览器的应用代理', 'checked': 'true', 'enabled': 'true'})
            self.assertFalse(proxy_checkbox_observation(list(root.iter('node')))['ready'])
            root.remove(title); root.remove(box)
            web = ET.SubElement(root, 'node', {'class': 'android.webkit.WebView'})
            title.set('text', 'FlClash · 订阅与 VPN'); web.extend([title, box])
            observed = proxy_checkbox_observation(list(root.iter('node')))
            self.assertFalse(observed['ready'])
            self.assertEqual(observed['native_checkbox_count'], 0)

        def test_proxy_checkbox_rejects_ambiguity_unknown_label_and_invalid_flags(self):
            root = ET.Element('hierarchy')
            ET.SubElement(root, 'node', {'class': 'android.widget.TextView',
                'resource-id': 'android:id/alertTitle', 'text': 'FlClash · 订阅与 VPN'})
            box = ET.SubElement(root, 'node', {'class': 'android.widget.CheckBox',
                'text': 'Unknown checkbox', 'checked': 'false', 'enabled': 'false'})
            self.assertFalse(proxy_checkbox_observation(list(root.iter('node')))['ready'])
            box.set('text', '高级：启用本浏览器的应用代理'); box.set('enabled', 'invalid')
            self.assertFalse(proxy_checkbox_observation(list(root.iter('node')))['ready'])
            box.set('enabled', 'false')
            ET.SubElement(root, 'node', dict(box.attrib))
            observed = proxy_checkbox_observation(list(root.iter('node')))
            self.assertFalse(observed['ready'])
            self.assertEqual(observed['exact_checkbox_count'], 2)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(DriverChecks)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


def main():
    args = parse_arguments()
    if args.host_self_test:
        raise SystemExit(host_self_test())
    physical_device = not args.serial.startswith('emulator-')
    if physical_device and not args.physical_device:
        raise RuntimeError('Physical-device UI testing requires --physical-device')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        raise ValueError('Output prefix must be a filename prefix')
    OUT.mkdir(parents=True, exist_ok=True)
    media_path = ROOT / 'build/qa/navigation-test.mp4'
    if not media_path.exists():
        import imageio_ffmpeg
        media_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error', '-y',
                        '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=12', '-t', '8', '-an',
                        '-c:v', 'libx264', '-profile:v', 'baseline', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(media_path)], check=True)
    latest, checks = {}, []
    original_mode = None
    crash_before = None
    current_path = '/cards'
    current_navigation_id = None
    navigation_sequence = 0
    current_navigation_record = None
    fixture_lock = threading.Lock()
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial]

    def adb(*parts):
        return checked_adb(base, parts)

    def key(code, count=1):
        adb('shell', 'input', 'keyevent', *([str(code)] * count))

    def read_browser_pid():
        return browser_pid(adb('shell', 'ps', '-A'))

    def wait(predicate, reason, timeout=9):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            state = latest.copy()
            if predicate(state):
                return state
            time.sleep(.12)
        raise AssertionError(reason + ': ' + json.dumps(latest))

    def wait_next_report(before, reason):
        return wait(lambda s: s.get('test') == before.get('test')
                    and s.get('navigationId') == before.get('navigationId')
                    and s.get('readyState') == 'complete'
                    and s.get('reportSequence', 0) > before.get('reportSequence', 0), reason)

    def start_video_fixture(label, driver='tv', minimum_time=.2):
        if driver not in ('tv', 'cursor'):
            raise AssertionError('Unknown video fixture input driver')
        samples = {'label': label, 'driver': driver, 'states': [], 'result': 'PENDING',
                   'center_injection_attempts': 0, 'minimum_media_time': minimum_time,
                   'required_additional_media_progress': .35, 'decoded_frame_progress_required': True}
        result.setdefault('video_start_diagnostics', []).append(samples)
        try:
            state = open_page('/video')
            samples['process_after_video_launch'] = browser_process_observation(
                read_browser_pid, 'video_launch_complete')
            samples['states'].append({'stage': 'opened_before_keys', 'metrics': safe_media_sample(state)})
            bounds = viewport_bounds() if driver == 'cursor' else None
            key(20)
            state = wait_next_report(latest.copy(), label + ': no fresh report after D-pad Down')
            samples['states'].append({'stage': 'after_dpad_down', 'metrics': safe_media_sample(state)})
            if driver == 'cursor':
                move_to(native_target('play', bounds))
            before_center = latest.copy()
            samples['states'].append({'stage': 'before_center', 'metrics': safe_media_sample(before_center)})
            samples['center_injection_attempts'] += 1
            key(23)
            state = wait_next_report(latest.copy(), label + ': no fresh report after Center')
            samples['states'].append({'stage': 'after_center', 'metrics': safe_media_sample(state)})
            state = wait(lambda s: video_progress_matches(s, before_center, minimum_time), label)
            samples['states'].append({'stage': 'initial_playback', 'metrics': safe_media_sample(state)})
            state = wait(lambda s: video_progress_matches(s, state, minimum_time, advance=.35),
                         label + ': media time and decoded frames did not keep advancing')
            samples['states'].append({'stage': 'progress_confirmed', 'metrics': safe_media_sample(state)})
            samples['result'] = 'PASS'
            return state
        except Exception:
            samples['result'] = 'FAIL'
            samples['states'].append({'stage': 'failure', 'metrics': safe_media_sample(latest.copy())})
            raise
        finally:
            # This runs before the outer failure screenshot and any force-stop,
            # restore/relaunch or reverse removal in main's cleanup.
            samples['process_at_observation_end'] = browser_process_observation(
                read_browser_pid, 'video_observation_'
                + ('pass' if samples['result'] == 'PASS' else 'fail') + '_before_cleanup')

    def page_action_navigation_check():
        open_page('/plain')
        key(93)  # Navigate immediately; do not wait for the old page action.
        opened = open_page('/plain')
        final = wait(lambda s: s.get('navigationId') == opened['navigationId']
                     and s.get('readyState') == 'complete'
                     and s.get('reportSequence', 0) >= opened['reportSequence'] + 6,
                     'new document did not deliver six fresh reports after an old page action')
        with fixture_lock:
            observation = {'navigation_id': opened['navigationId'],
                           'first_sequence': opened['reportSequence'], 'last_sequence': final['reportSequence'],
                           'minimum_y': current_navigation_record.get('minimum_complete_y'),
                           'maximum_y': current_navigation_record.get('maximum_complete_y')}
        result['page_action_navigation_check'] = observation
        if observation['minimum_y'] < -1 or observation['maximum_y'] > 1:
            raise AssertionError('A preceding page action scrolled the new document: ' + json.dumps(observation))
        passed('page action immediately followed by navigation leaves the new document at top across six fresh reports')

    def ui():
        return read_ui_hierarchy(adb, result)

    def tap(node):
        p = list(map(int, re.findall('[0-9]+', node.get('bounds'))))
        adb('shell', 'input', 'tap', str((p[0]+p[2])//2), str((p[1]+p[3])//2))

    def wait_browser_window(timeout=12):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            windows = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
            focus = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', windows)
            if focus and 'com.lantern.tvbrowser' in focus[1] and 'MainActivity' in focus[1]:
                return
            time.sleep(.25)
        raise AssertionError('Browser MainActivity did not acquire native window focus')

    def open_tools_menu():
        # am start -W and page metrics can both finish before the native
        # window receives focus. Retry the real Menu key, never seed app prefs.
        for attempt in range(3):
            wait_browser_window()
            nodes = ui()
            if any('浏览工具' in n.get('text', '') for n in nodes):
                return nodes
            key(82)
            end = time.monotonic() + 6
            while time.monotonic() < end:
                nodes = ui()
                if any('浏览工具' in n.get('text', '') for n in nodes):
                    return nodes
                time.sleep(.25)
            if attempt < 2:
                time.sleep(.4)
        raise AssertionError('Tools menu missing or has no window focus after 3 bounded attempts')

    def choose_menu_row(scope, target_index, initial=None):
        # A selected public row and its known absolute index must both match
        # before Center. No touch fallback, positional reset, or replayed Center.
        trace = {'scope': scope, 'target_index': target_index, 'observations': []}
        result.setdefault('native_menu_navigation', []).append(trace)
        previous, stalled, previous_report = None, 0, latest.copy()
        started = time.monotonic()
        for step in range(36):
            nodes = initial if step == 0 and initial is not None else ui()
            observed = menu_observation(nodes, scope)
            state = latest.copy()
            sample = safe_scroll_sample(state)
            fresh = fresh_scroll_report(state, previous_report)
            trace['observations'].append({**observed,
                'elapsed_ms': round((time.monotonic() - started) * 1000),
                'page_sample': sample, 'fresh_page_report': fresh})
            if fresh:
                previous_report = state
            direction = menu_navigation_key(observed, scope, target_index)
            selected = observed['selected_index']
            if direction == 23:
                trace['activated_index'] = selected
                trace['activated_label'] = observed['selected_label']
                trace['activation_page_sample'] = sample
                key(23)
                trace['center_sent_once'] = True
                time.sleep(.25)
                return
            signature = (selected, tuple(observed['visible_indices']), observed['footer_focused'], direction)
            stalled = stalled + 1 if signature == previous else 0
            if stalled >= 3:
                raise AssertionError('Native menu D-pad focus stalled; no Center sent')
            previous = signature
            key(direction)
        raise AssertionError('Native menu target not reached within bounded real D-pad observations; no Center sent')

    def wait_menu(scope, allowed_previous=()):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            nodes = ui()
            observed = menu_observation(nodes, scope)
            if observed['ready']:
                return nodes
            if observed['title_scope'] not in (scope, *allowed_previous, 'none'):
                raise AssertionError('Unexpected native dialog while awaiting owned menu; no keys sent')
            time.sleep(.15)
        raise AssertionError('Expected owned native menu did not become observable')

    def menu_item(index):
        if index not in (0, 8, 11, 12, 15, 16):
            raise AssertionError('Test requested an unapproved native menu action')
        nodes = open_tools_menu()
        scope = menu_observation(nodes, 'groups')['title_scope']
        if scope == 'groups':
            choose_menu_row('groups', 4, nodes)
            nodes = wait_menu('actions', allowed_previous=('groups',))
        elif scope != 'actions':
            raise AssertionError('Expected tools groups or all-tools menu; no selection keys sent')
        choose_menu_row('actions', index, nodes)

    def navigation_mode_nodes():
        # Observe the one menu activation until the new native dialog has
        # appeared and owns ListView focus; never replay a selection key.
        started = time.monotonic()
        observations = []
        while time.monotonic() - started < 6:
            nodes = ui()
            choices = [n for n in nodes if n.get('class') == 'android.widget.CheckedTextView']
            ready = (any(n.get('text') == '网页操作模式' for n in nodes)
                     and len(choices) == 3
                     and any(n.get('class') == 'android.widget.ListView' and n.get('focused') == 'true' for n in nodes))
            observations.append({'elapsed_ms': round((time.monotonic() - started) * 1000),
                                 'title_present': any(n.get('text') == '网页操作模式' for n in nodes),
                                 'choice_count': len(choices), 'ready': ready})
            if ready:
                result.setdefault('mode_dialog_observations', []).append(observations)
                return nodes
            time.sleep(.15)
        result.setdefault('mode_dialog_observations', []).append(observations)
        raise AssertionError('Navigation mode dialog did not become visible with native ListView focus')

    def read_mode():
        menu_item(8)
        nodes = navigation_mode_nodes()
        choices = [n for n in nodes if n.get('class') == 'android.widget.CheckedTextView']
        selected = [i for i, n in enumerate(choices) if n.get('checked') == 'true']
        if len(choices) != 3 or len(selected) != 1:
            raise AssertionError('Cannot read selected navigation mode from native dialog')
        key(4); time.sleep(.2)
        return selected[0]

    def mode(index):
        # Exercise native dialogs and actual D-pad input; do not seed the mode.
        menu_item(8)
        nodes = navigation_mode_nodes()
        choose_menu_row('mode', index, nodes)
        time.sleep(.3)
        if read_mode() != index:
            raise AssertionError('Native mode selection was not saved')
        open_page(current_path); time.sleep(.4)

    def shot(name):
        b = adb('exec-out', 'screencap', '-p'); start = b.find(bytes([137,80,78,71,13,10,26,10]))
        if start < 0:
            raise RuntimeError('No PNG')
        (OUT / (args.output_prefix + name)).write_bytes(b[start:])

    def rendered_cursor():
        # Some vendor WebViews move the native cursor but never emit DOM
        # mousemove for ACTION_HOVER_MOVE. Measure the app's blue cursor dot.
        from PIL import Image, ImageChops
        # A key injection can finish before the compositor draws the cursor.
        # Wireless ADB screenshot transfer on a physical projector can exceed
        # the emulator's budget. This bounds read-only observation, not app
        # input latency; keep all cursor/scroll assertions unchanged.
        capture_budget = 5.0 if physical_device else .85
        result['cursor_capture_budget_seconds'] = capture_budget
        started = time.monotonic(); deadline = started + capture_budget
        attempts, first_png, last_png, point = 0, None, None, None
        error = 'No screenshot for native cursor check'
        while attempts < 6 and time.monotonic() < deadline:
            attempts += 1
            try:
                capture = subprocess.run(base + ['exec-out', 'screencap', '-p'], capture_output=True,
                                         timeout=max(.001, deadline - time.monotonic()))
                if capture.returncode:
                    error = 'Native cursor screenshot command failed'
                else:
                    start = capture.stdout.find(bytes([137,80,78,71,13,10,26,10]))
                    if start >= 0:
                        last_png = capture.stdout[start:]
                        if first_png is None:
                            first_png = last_png
                        with Image.open(io.BytesIO(last_png)) as picture:
                            rgb = picture.convert('RGB')
                            channels = ImageChops.difference(rgb, Image.new('RGB', rgb.size, (19,128,245))).split()
                            distance = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
                            box = distance.point(lambda v: 255 if v < 5 else 0).getbbox()
                        if box and box[2] - box[0] <= 30 and box[3] - box[1] <= 30:
                            point = {'x': (box[0] + box[2]) / 2, 'y': (box[1] + box[3]) / 2}
                            break
                        error = 'Cannot uniquely locate the rendered native cursor: ' + str(box)
                    else:
                        error = 'No PNG for native cursor check'
            except (subprocess.TimeoutExpired, OSError) as capture_error:
                error = 'Native cursor screenshot failed: ' + str(capture_error)
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(.03, remaining))
        observation = result.get('cursor_screenshot_observations', 0) + 1
        result['cursor_screenshot_observations'] = observation
        result['cursor_screenshot_retries'] = result.get('cursor_screenshot_retries', 0) + max(0, attempts - 1)
        event = {'observation': observation, 'attempts': attempts, 'found': point is not None,
                 'elapsed_ms': round((time.monotonic() - started) * 1000)}
        if point is None:
            event['error'] = error
            for label, png in [('first', first_png), ('last', last_png)]:
                if png is not None:
                    artifact = OUT / (args.output_prefix + 'cursor-observation-' + str(observation) + '-' + label + '.png')
                    try:
                        artifact.write_bytes(png)
                        event[label + '_png'] = artifact.name
                    except OSError as artifact_error:
                        event[label + '_png_error'] = str(artifact_error)
        if attempts > 1 or point is None:
            result.setdefault('cursor_screenshot_retry_events', []).append(event)
        if point is None:
            raise AssertionError(error + ' after ' + str(attempts) + ' real screenshots')
        return point

    def viewport_bounds():
        samples = []
        result.setdefault('viewport_bounds_observations', []).append(samples)
        started = time.monotonic()
        allowed_classes = {'android.widget.FrameLayout', 'android.widget.LinearLayout',
                           'android.widget.RelativeLayout', 'android.widget.TextView',
                           'android.widget.Button', 'android.widget.ListView',
                           'android.widget.CheckedTextView', 'android.widget.ScrollView',
                           'android.widget.EditText', 'android.view.View',
                           'android.view.ViewGroup', 'android.webkit.WebView',
                           'com.lantern.tvbrowser.RemoteWebView'}
        for attempt in range(1, 4):
            # Only observe the existing window. No key/tap/navigation is replayed.
            wait_browser_window(timeout=2.5)
            nodes = ui()
            alerts = sum(n.get('resource-id', '').endswith('/alertTitle') for n in nodes)
            candidates = [n for n in nodes if n.get('class', '').endswith('WebView')]
            owned = [n for n in candidates if n.get('package') == 'com.lantern.tvbrowser']
            foreign = len(candidates) - len(owned)
            classes = {}
            for node in nodes:
                name = node.get('class', '')
                safe = name if name in allowed_classes else 'OTHER'
                classes[safe] = classes.get(safe, 0) + 1
            bounds = []
            for node in owned:
                match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
                value = list(map(int, match.groups())) if match else None
                valid = (value is not None and 0 <= value[0] < value[2] <= 16384
                         and 0 <= value[1] < value[3] <= 16384)
                bounds.append(value if valid else None)
            unique_bounds = sorted({tuple(value) for value in bounds if value is not None})
            invalid_count = sum(value is None for value in bounds)
            sample = {'attempt': attempt, 'elapsed_ms': round((time.monotonic()-started)*1000),
                      'node_count': len(nodes), 'alert_count': alerts,
                      'webview_candidate_count': len(candidates),
                      'owned_webview_count': len(owned), 'foreign_webview_count': foreign,
                      'valid_owned_bounds_count': len(bounds)-invalid_count,
                      'invalid_owned_bounds_count': invalid_count,
                      'unique_owned_rectangle_count': len(unique_bounds),
                      'class_counts': classes, 'owned_webview_bounds': bounds,
                      'accepted': False}
            samples.append(sample)
            if alerts:
                raise AssertionError('Native alert present while acquiring actual WebView bounds; no input sent')
            if foreign:
                raise AssertionError('Foreign WebView present while acquiring actual viewport; no input sent')
            if invalid_count:
                raise AssertionError('Invalid owned WebView bounds; no input sent')
            if len(unique_bounds) > 1:
                raise AssertionError('Actual owned WebView rectangles differ; no input sent')
            if owned and len(unique_bounds) == 1:
                sample['accepted'] = True
                return list(unique_bounds[0])
            if time.monotonic()-started >= 2.5:
                break
            if attempt < 3:
                time.sleep(.15)
        raise AssertionError('Cannot locate one exact valid owned WebView rectangle after bounded read-only observations')

    def native_target(name, bounds):
        state = wait(lambda s: name in s.get('rects', {}), 'fixture control bounds missing: ' + name)
        rect, viewport = state['rects'][name], state['viewport']
        return {'x': bounds[0] + (rect['left'] + rect['width'] / 2) * (bounds[2] - bounds[0]) / viewport['width'],
                'y': bounds[1] + (rect['top'] + rect['height'] / 2) * (bounds[3] - bounds[1]) / viewport['height']}

    def move_to(target):
        # Android 9 input --longpress does not keep a key physically down.
        # Send bounded batches of real down/up pairs, then observe the cursor.
        for axis, negative, positive in [('x', 21, 22), ('y', 19, 20)]:
            for _ in range(40):
                point = rendered_cursor()
                delta = target[axis] - point[axis]
                if abs(delta) <= 2:
                    break
                direction = positive if delta > 0 else negative
                key(direction, min(80, max(1, round(abs(delta) / 2))))
            else:
                raise AssertionError('Pointer could not reach target: ' + str((target, point)))
        return rendered_cursor()

    def reach_edge(direction, bounds):
        axis, target = {19: ('y', bounds[1]), 20: ('y', bounds[3] - 1),
                        21: ('x', bounds[0]), 22: ('x', bounds[2] - 1)}[direction]
        observations = []
        for _ in range(40):
            key(direction)
            point = rendered_cursor(); observations.append(point)
            if abs(point[axis] - target) <= 3:
                return observations
            key(direction, min(80, max(1, round(abs(point[axis] - target) / 2))))
        raise AssertionError('Pointer did not reach actual viewport edge: ' + str(observations))

    def wait_page_scroll(before, direction, reason, exit_fullscreen=False):
        expected = page_scroll_expectation(before, direction)
        check = dict(expected, reason=reason, result='PENDING',
                     baseline=safe_scroll_sample(before), fresh_samples=[])
        result.setdefault('page_scroll_checks', []).append(check)
        started, previous_report = time.monotonic(), before
        while time.monotonic() - started < 9:
            state = latest.copy()
            fresh = fresh_scroll_report(state, previous_report)
            if fresh:
                previous_report = state
                check['fresh_samples'].append({**safe_scroll_sample(state),
                    'elapsed_ms': round((time.monotonic() - started) * 1000)})
                if (page_scroll_matches(expected, state) and not state.get('paused', True)
                        and (not exit_fullscreen or not state.get('fullscreen', True))):
                    check.update(result='PASS', after_y=state['y'])
                    return state
            time.sleep(.12)
        check.update(result='FAIL', final_sample=safe_scroll_sample(latest.copy()))
        raise AssertionError(reason + '; see safe fresh page_scroll_checks diagnostics')

    def pointer_checks():
        result['pointer_input_driver'] = 'observed batches of short key down/up pairs'
        result['held_direction_acceleration_tested'] = False
        open_page('/pointer-edges'); mode(1)
        bounds = viewport_bounds()
        adb('shell', 'input', 'tap', str((bounds[0] + bounds[2]) // 2), str((bounds[1] + bounds[3]) // 2))
        key(20); points = [rendered_cursor()]
        for _ in range(2):
            key(20); points.append(rendered_cursor())
            dx, dy = points[-1]['x'] - points[-2]['x'], points[-1]['y'] - points[-2]['y']
            if abs(dx) > 1 or not 1 <= dy <= 3:
                raise AssertionError('Short press is not a precise two-pixel step: ' + str(points))
        result['short_tap_native_cursor_positions'] = points
        passed('short cursor presses move two physical pixels without acceleration')
        edge_clicks = {}
        for name in ['edge-top', 'edge-bottom', 'edge-left', 'edge-right']:
            target = native_target(name, bounds)
            point = move_to(target)
            key(23)
            wait(lambda s: name in s.get('clicks', []), 'remote confirm missed small viewport-edge button: ' + name)
            edge_clicks[name] = {'target': target, 'cursor': point}
        result['edge_button_clicks'] = edge_clicks
        passed('remote cursor and confirm click 16 CSS pixel buttons near all four viewport edges')
        shot('android9-pointer-edge-buttons.png')

        start_video_fixture('pointer test video did not play', driver='cursor', minimum_time=.35)
        bounds = viewport_bounds()
        before = latest.get('y', 0)
        result['video_bottom_edge_positions'] = reach_edge(20, bounds)
        for _ in range(12):
            if latest.get('y', 0) > max(250, before + 150):
                break
            key(20, 16)
            time.sleep(.2)
        wait(lambda s: s.get('y', 0) > max(250, before + 150) and not s.get('paused', True),
             'observed bottom-edge pointer cannot scroll over playing video')
        passed('repeated short presses at the observed viewport edge scroll while inline video plays')
        shot('android9-pointer-video-scroll.png')
        time.sleep(.6); stopped_y = latest['y']; time.sleep(.7)
        if abs(latest['y'] - stopped_y) > 1:
            raise AssertionError('Pointer continued scrolling after the final short-press key-up')
        passed('edge scrolling stops after the final short-press key-up')
        before_page = latest.copy(); key(92)
        wait_page_scroll(before_page, -1, 'Page Up did not scroll upward')
        before_page = latest.copy(); key(93)
        wait_page_scroll(before_page, 1, 'Page Down did not scroll below video')
        passed('Page Up / Down work over a playing video')
        before_page = latest.copy(); menu_item(16)
        wait_page_scroll(before_page, -1, 'menu Page Up failed during playback')
        before_page = latest.copy(); menu_item(15)
        wait_page_scroll(before_page, 1, 'menu Page Down failed during playback')
        passed('D-pad can reach bottom-of-menu page actions while video keeps playing')

        open_page('/nested'); bounds = viewport_bounds()
        key(20); result['nested_bottom_edge_positions'] = reach_edge(20, bounds)
        for _ in range(10):
            if latest.get('panel', 0) > 200:
                break
            key(20, 16); time.sleep(.2)
        wait(lambda s: s.get('panel', 0) > 200 and s.get('y') == 0, 'inner app feed did not scroll')
        passed('observed pointer edge scrolls nested overflow feed with body locked')

    def read_android_network():
        package = adb('shell', 'dumpsys', 'package', 'com.lantern.tvbrowser').decode('utf-8', 'replace')
        uid = re.search(r'\buserId=(\d+)', package)
        if not uid:
            raise AssertionError('Cannot read browser package UID for actual VPN comparison')
        current_user = int(adb('shell', 'am', 'get-current-user').strip())
        browser_uid = current_user * 100000 + int(uid[1]) % 100000
        connectivity = adb('shell', 'dumpsys', 'connectivity').decode('utf-8', 'replace')
        return android_vpn_state(connectivity, browser_uid)

    def read_proxy_capability():
        # This screen calls WebViewFeature.isFeatureSupported(PROXY_OVERRIDE)
        # for the installed provider. A WebView version alone is not that API.
        menu_item(12)
        choices = [n for n in ui() if n.get('text') == '内核、系统与兼容性']
        if len(choices) != 1:
            raise AssertionError('Cannot find runtime WebView compatibility screen')
        tap(choices[0]); time.sleep(.25)
        text = ' '.join(n.get('text', '') for n in ui())
        feature = re.search(r'应用代理[：:]\s*(内核支持|不支持)', text)
        if not feature:
            raise AssertionError('Runtime WebView proxy capability missing from compatibility screen')
        supported = feature[1] == '内核支持'
        key(4); time.sleep(.2)
        return supported

    def proxy_network_checks():
        supported = read_proxy_capability()
        before = read_android_network()
        menu_item(11)
        nodes = ui()
        texts = [n.get('text', '') for n in native_menu_nodes(nodes)]
        if not proxy_checkbox_observation(nodes)['owned_dialog']:
            raise AssertionError('FlClash subscription and VPN panel title is missing')
        # Capture only the status text, not guidance that also mentions VPN.
        status = next((t for t in texts if t.startswith('系统网络') or t.startswith('本浏览器已连接 VPN')), '')
        after = read_android_network()
        if before != after:
            raise AssertionError('Android network changed while opening VPN panel; rerun with a stable network')
        api = int(adb('shell', 'getprop', 'ro.build.version.sdk').strip())
        if api < 23:
            expected = '请在 FlClash 核对 VPN 状态'
        elif after['browser_active_network'] is None:
            expected = '当前无网络连接'
        elif after['browser_vpn_active']:
            expected = '本浏览器已连接 VPN'
        else:
            expected = '本浏览器未连接 VPN'
        if expected not in status:
            raise AssertionError('VPN UI disagrees with Android browser-UID network: expected ' + expected + '; status=' + status.split('\n', 1)[0])
        result['android_network_state'] = after
        result['vpn_panel_status'] = status.split('\n', 1)[0]
        passed('FlClash panel VPN status matches the Android network applicable to this browser UID')
        # Expand once, then only observe until this exact native control is
        # ready. A fixed sleep and a single hierarchy are not readiness proof.
        started = time.monotonic()
        result['proxy_checkbox_expand_sent'] = False
        observations = result.setdefault('proxy_checkbox_observations', [])
        while time.monotonic() - started < 8:
            nodes = ui()
            observed = proxy_checkbox_observation(nodes)
            observations.append({**observed, 'elapsed_ms': round((time.monotonic() - started) * 1000)})
            if observed['ready']:
                break
            if (observed['owned_dialog'] and observed['expand_button_count'] == 1
                    and not result['proxy_checkbox_expand_sent']):
                expand = [n for n in native_menu_nodes(nodes) if n.get('class') == 'android.widget.Button'
                          and n.get('text') == '高级设置 · 应用代理 / 旧版配置']
                tap(expand[0])
                result['proxy_checkbox_expand_sent'] = True
            time.sleep(.15)
        else:
            raise AssertionError('Advanced application-proxy checkbox missing or ambiguous')
        checked = observed['checkbox']['checked']
        enabled = observed['checkbox']['enabled']
        if enabled != (supported or checked):
            raise AssertionError('Application-proxy checkbox does not match runtime PROXY_OVERRIDE capability (supported=' + str(supported) + ', checked=' + str(checked) + ', enabled=' + str(enabled) + ')')
        result['webview_proxy_override_supported'] = supported
        result['application_proxy_checkbox'] = {'checked': checked, 'enabled': enabled}
        passed('advanced proxy checkbox follows actual WebView capability and permits disabling an existing override')
        shot('android9-proxy-vpn-state.png'); key(4)

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            nonlocal latest
            if self.path == '/metrics':
                value = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                # Old documents can still finish an in-flight POST after the
                # same path is reopened. Accept only this exact navigation.
                with fixture_lock:
                    if (current_navigation_id is not None and value.get('navigationId') == current_navigation_id
                            and value.get('test') == current_path
                            and isinstance(value.get('reportSequence'), int)
                            and value['reportSequence'] > latest.get('reportSequence', 0)):
                        value['mediaDiagnostic'] = safe_media_diagnostic(value.get('mediaDiagnostic'))
                        latest = value
                        if value.get('readyState') == 'complete' and current_navigation_record is not None:
                            y = value.get('y', 0)
                            current_navigation_record['minimum_complete_y'] = min(y, current_navigation_record.get('minimum_complete_y', y))
                            current_navigation_record['maximum_complete_y'] = max(y, current_navigation_record.get('maximum_complete_y', y))
            self.send_response(204); self.end_headers()

        def do_GET(self):
            if self.path == '/navigation-test.mp4':
                data = media_path.read_bytes(); start, end = 0, len(data)-1
                ranges = re.fullmatch('bytes=([0-9]+)-([0-9]*)', self.headers.get('Range', ''))
                if ranges:
                    start = int(ranges[1]); end = min(end, int(ranges[2])) if ranges[2] else end
                self.send_response(206 if ranges else 200)
                self.send_header('Content-Type', 'video/mp4'); self.send_header('Accept-Ranges', 'bytes')
                if ranges:
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, len(data)))
                data = data[start:end+1]
            else:
                self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); data = HTML.encode()
            self.send_header('Content-Length', str(len(data))); self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = str(server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def open_page(path):
        nonlocal current_path, current_navigation_id, navigation_sequence, latest, current_navigation_record
        with fixture_lock:
            navigation_sequence += 1
            navigation_id = str(navigation_sequence)
            current_navigation_id = navigation_id
            current_path = path
            latest = {}
            navigation = {'path': path, 'navigation_id': navigation_id}
            current_navigation_record = navigation
        result.setdefault('fixture_navigations', []).append(navigation)
        adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity',
            '-a', 'android.intent.action.VIEW', '-d', 'http://127.0.0.1:' + port + path + '?navigation=' + navigation_id)
        wait(lambda s: s.get('test') == path and s.get('navigationId') == navigation_id
             and s.get('readyState') == 'complete',
             'fixture did not load the current navigation ' + navigation_id)
        wait_browser_window()
        state = wait_next_report(latest.copy(), 'no fresh complete report after native window focus')
        navigation['loaded_state'] = state
        navigation['initial_scroll_y'] = state.get('y')
        if abs(state.get('y', 0)) > 1:
            raise AssertionError('New navigation ' + navigation_id + ' ' + path
                                 + ' is already scrolled before input: y=' + str(state['y']))
        return state

    def passed(name):
        checks.append(name); print('PASS: ' + name, flush=True)

    reverse_added = False
    result = {'result': 'FAIL', 'serial': args.serial, 'checks': checks, 'projector_test': physical_device,
              'only_pointer': args.only_pointer, 'skipped_pointer_checks': args.skip_pointer,
              'only_video': args.only_video, 'same_process_requested': args.keep_process,
              'pid_before': None, 'pid_after': None,
              'pid_before_phase': 'not_observed', 'pid_after_phase': 'not_observed',
              'scope': 'single_video_sentinel' if args.only_video else 'navigation_regression',
              'media_fixture': {'bytes': media_path.stat().st_size,
                                'sha256': hashlib.sha256(media_path.read_bytes()).hexdigest()}}
    primary_error = None
    try:
        result['pid_before'] = read_browser_pid()
        result['pid_before_phase'] = 'before_optional_force_stop'
        if args.keep_process:
            if result['pid_before'] is None:
                raise AssertionError('--keep-process requires an already-running main browser process')
        else:
            adb('shell', 'am', 'force-stop', 'com.lantern.tvbrowser')
        crash_before = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')
        adb('reverse', 'tcp:' + port, 'tcp:' + port)
        reverse_added = True
        open_page('/cards')
        result['process_after_initial_launch'] = browser_process_observation(
            read_browser_pid, 'initial_launch_complete')
        original_mode = read_mode()
        result['original_mode'] = ['tv', 'cursor', 'scroll'][original_mode]
        if args.only_video:
            mode(1)
            start_video_fixture('single-video sentinel did not play', driver='cursor', minimum_time=.35)
            passed('single-video sentinel receives one real remote click and advances media time and decoded frames')
        if not args.only_pointer and not args.only_video:
            mode(0)
            passed('webpage tools and mode dialogs accept D-pad input with real window focus')
            key(20); wait(lambda s: s.get('focus') == 'a', 'custom card A not focused')
            key(22); wait(lambda s: s.get('focus') == 'b', 'negative tabindex menuitem B not focused')
            key(23); wait(lambda s: 'b' in s.get('clicks', []), 'confirm did not click selected card')
            passed('D-pad selects script-bound card / negative-tabindex menuitem and confirm clicks')
            shot('android9-custom-card-focus.png')
            adb('shell', 'input', 'keyevent', '--longpress', '23'); time.sleep(.25)
            # Observe this one injection until the dialog's asynchronous native
            # focus transfer completes. Never retry the key to hide a lost input.
            long_confirm_started = time.monotonic()
            long_confirm_samples = []
            long_confirm_ready = False
            while time.monotonic() - long_confirm_started < 6:
                long_confirm_nodes = ui()
                sample = {
                    'dialog_titles': [n.get('text', '') for n in long_confirm_nodes
                                      if n.get('resource-id', '').endswith('/alertTitle')],
                    'focused_classes': [n.get('class', '') for n in long_confirm_nodes if n.get('focused') == 'true'],
                    'elapsed_ms': round((time.monotonic() - long_confirm_started) * 1000),
                    'fixture_clicks': latest.get('clicks', [])}
                long_confirm_samples.append(sample)
                if ('浏览工具' in sample['dialog_titles']
                        and 'android.widget.ListView' in sample['focused_classes']):
                    long_confirm_ready = True
                    break
                time.sleep(.15)
            focus_lines = adb('shell', 'dumpsys', 'window', 'windows').decode('utf-8', 'replace')
            focus_match = re.search(r'(?m)^\s*mCurrentFocus=(.*)$', focus_lines)
            result['long_confirm_observation'] = {'injections': 1, 'samples': long_confirm_samples,
                                                   'window_focus': focus_match[1] if focus_match else None}
            if not long_confirm_ready:
                shot('long-confirm-failure.png')
                raise AssertionError('Long confirm did not open a focused tools dialog')
            if latest.get('clicks') != ['b']:
                raise AssertionError('Long confirm accidentally clicked the webpage')
            shot('android9-webpage-tools-menu.png'); key(4); time.sleep(.25)
            passed('long confirm opens usable tools menu without clicking the webpage')
            menu_item(0)
            if not any(n.get('class') == 'android.widget.EditText' and '/cards' in n.get('text', '') for n in ui()):
                raise AssertionError('Address editor did not receive a usable dialog window')
            key(4); time.sleep(.25)
            passed('address editor opens over a webpage and Back returns without navigation')

        if not args.skip_pointer and not args.only_video:
            pointer_checks()

        if not args.only_pointer and not args.only_video:
            mode(2); open_page('/plain'); key(20, 4)
            wait(lambda s: s.get('y', 0) >= 250, 'scroll mode short taps do not scroll')
            passed('scroll mode responds to short directional taps')
            passed('TV / cursor / scroll modes switched through native remote dialogs')
            adb('shell', 'am', 'force-stop', 'com.lantern.tvbrowser')
            open_page('/plain'); key(20)
            wait(lambda s: 50 <= s.get('y', 0) <= 150, 'scroll mode did not persist across app restart')
            passed('saved navigation mode survives a real process restart')

            mode(0); open_page('/plain'); key(20, 2)
            wait(lambda s: s.get('y', 0) > 350, 'TV mode stuck without focusable elements')
            passed('TV mode scrolls text-only page with no selectable controls')
            page_action_navigation_check()

            start_video_fixture('video replay failed')
            key(22); wait(lambda s: s.get('focus') == 'full', 'fullscreen control not selected')
            before_page = latest.copy()
            key(23); wait(lambda s: s.get('fullscreen'), 'video fullscreen did not open')
            key(93); wait_page_scroll(before_page, 1, 'fullscreen Page Down failed', exit_fullscreen=True)
            passed('Page Down exits actual video fullscreen and scrolls the underlying page')

            start_video_fixture('video restart failed')
            key(22); wait(lambda s: s.get('focus') == 'full', 'fullscreen focus failed')
            before_page = latest.copy()
            key(23); wait(lambda s: s.get('fullscreen'), 'second fullscreen did not open')
            adb('shell', 'input', 'keyevent', '--longpress', '20')
            wait_page_scroll(before_page, 1, 'long Down did not leave fullscreen and scroll', exit_fullscreen=True)
            passed('long Down exits actual video fullscreen and scrolls without a menu button')

            start_video_fixture('menu fullscreen video restart failed')
            key(22); wait(lambda s: s.get('focus') == 'full', 'menu fullscreen focus failed')
            before_page = latest.copy()
            key(23); wait(lambda s: s.get('fullscreen'), 'menu fullscreen did not open')
            menu_item(15)
            wait_page_scroll(before_page, 1, 'fullscreen menu page action failed', exit_fullscreen=True)
            passed('native tools menu can exit actual video fullscreen and scroll the page')

            proxy_network_checks()
        crash_after = adb('shell', 'dumpsys', 'dropbox', '--print', 'data_app_crash').count(b'Package: com.lantern.tvbrowser')
        result['browser_crash_records_before'] = crash_before
        result['browser_crash_records_after'] = crash_after
        if crash_after > crash_before:
            raise AssertionError('New browser crash during navigation checks')
        result['pid_after'] = read_browser_pid()
        result['pid_after_phase'] = 'test_body_complete_before_cleanup'
        if args.keep_process and result['pid_after'] != result['pid_before']:
            raise AssertionError('Main browser PID changed during the requested same-process sentinel')
        passed('no additional browser crash record during navigation checks')
        result['result'] = 'PASS'
    except Exception as error:
        primary_error = error
        result['error'] = str(error)
        result['error_type'] = type(error).__name__
        if isinstance(error, AdbActionError):
            result['adb_failure'] = error.details
        try:
            shot('android9-navigation-failure.png')
        except Exception as screenshot_error:
            result['screenshot_error'] = str(screenshot_error)
        raise
    finally:
        result['process_before_cleanup'] = browser_process_observation(
            read_browser_pid, 'test_body_end_before_cleanup')
        result['last_fixture_state'] = latest.copy()
        cleanup_errors = []
        try:
            if original_mode is not None:
                # Each bounded retry resets any stale native dialog/focus,
                # then reads back the original mode through the same real UI.
                restore_errors = []
                for attempt in range(3):
                    result['mode_restore_attempts'] = attempt + 1
                    try:
                        if not args.keep_process:
                            adb('shell', 'am', 'force-stop', 'com.lantern.tvbrowser')
                        open_page('/cards'); mode(original_mode)
                        result['original_mode_restored'] = True
                        break
                    except Exception as error:
                        restore_errors.append(str(error))
                        result['mode_restore_retry_errors'] = restore_errors.copy()
                        if attempt == 2:
                            raise
                        time.sleep(.5)
                if not args.keep_process:
                    adb('shell', 'am', 'force-stop', 'com.lantern.tvbrowser')
                adb('shell', 'am', 'start', '-W', '-n', 'com.lantern.tvbrowser/.MainActivity')
                wait_browser_window()
        except Exception as error:
            cleanup_errors.append('restore original settings: ' + str(error))
        for label, action in [
            ('remove adb reverse', lambda: adb('reverse', '--remove', 'tcp:' + port) if reverse_added else None),
            ('remove UI dump', lambda: adb('shell', 'rm', '-f', '/sdcard/lantern-runtime.xml') if reverse_added else None),
            ('stop fixture server', server.shutdown),
            ('close fixture server', server.server_close),
        ]:
            try:
                action()
            except Exception as error:
                cleanup_errors.append(label + ': ' + str(error))
        try:
            result['pid_after'] = read_browser_pid()
            result['pid_after_phase'] = 'cleanup_final'
            if args.keep_process:
                result['same_process_verified'] = (result['pid_before'] is not None
                                                    and result['pid_before'] == result['pid_after'])
                if not result['same_process_verified']:
                    cleanup_errors.append('main browser PID changed or disappeared during same-process sentinel cleanup')
        except Exception as error:
            cleanup_errors.append('read final browser PID: ' + str(error))
        if cleanup_errors:
            result['cleanup_errors'] = cleanup_errors
            result['result'] = 'FAIL'
        try:
            (OUT / (args.output_prefix + 'remote-navigation-result.json')).write_text(json.dumps(result, indent=2), encoding='utf-8')
        except Exception as error:
            cleanup_errors.append('write result report: ' + str(error))
        if cleanup_errors and primary_error is None:
            raise RuntimeError('; '.join(cleanup_errors))


if __name__ == '__main__':
    main()
