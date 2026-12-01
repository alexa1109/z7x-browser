#!/usr/bin/env python3
"""Exercise four live TV panes over adb reverse without external websites.

Requires an already installed browser with system networking selected. Uses
only native UI, remote key events and a page reporting its own state to HTTP.
The optional --sequential-video mode pauses each of the first three videos
before leaving its pane. A pass in that mode does not prove simultaneous
four-video playback; the default mode retains that separate assertion.
"""
import argparse
from copy import deepcopy
import hashlib
import http.server
import io
import json
import math
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / 'build/qa/navigation-test.mp4'
HTML = rb'''<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Four pane fixture</title><style>body{background:#132333;color:white;font:20px sans-serif}button{font:inherit;padding:12px}video{display:block;width:100%;height:100px}section{height:2000px}</style>
<button id=popup>Open child pane</button><div id=media></div><section>Independent live page</section>
<script>var instance=String(Date.now())+'-'+Math.random(),ticks=0,openerReady=false,movie=null,mediaAdvance=0,lastTime=0,playError='',playPromiseState='not_requested',playAttempts=0,playStarted=0,playSettled=0,mediaEvents=[],mediaEventCounts={},metricsFailures=0;
function finiteNumber(value){return typeof value==='number'&&isFinite(value)?value:null;}
function safeErrorName(error){var name=error&&error.name;return ['AbortError','NotAllowedError','NotSupportedError','InvalidStateError','SecurityError','NetworkError','TypeError'].indexOf(name)>=0?name:'OtherError';}
function ranges(value){var result=[];try{for(var i=0;i<Math.min(value.length,8);i++)result.push([finiteNumber(value.start(i)),finiteNumber(value.end(i))]);}catch(e){}return result;}
function mediaDiagnostic(){
var quality=null;try{if(movie&&movie.getVideoPlaybackQuality)quality=movie.getVideoPlaybackQuality();}catch(e){}
return {networkState:movie?movie.networkState:0,errorCode:movie&&movie.error?movie.error.code:0,duration:movie?finiteNumber(movie.duration):null,buffered:movie?ranges(movie.buffered):[],seekable:movie?ranges(movie.seekable):[],videoWidth:movie?movie.videoWidth:0,videoHeight:movie?movie.videoHeight:0,ended:movie?movie.ended:false,seeking:movie?movie.seeking:false,sourceIsFixture:!!(movie&&movie.currentSrc===location.protocol+'//'+location.host+'/navigation-test.mp4'),playPromiseState:playPromiseState,playAttempts:playAttempts,playElapsedMs:playStarted?finiteNumber((playSettled||performance.now())-playStarted):0,decodedFrames:movie?finiteNumber(quality?quality.totalVideoFrames:movie.webkitDecodedFrameCount):null,droppedFrames:movie?finiteNumber(quality?quality.droppedVideoFrames:movie.webkitDroppedFrameCount):null,visibilityState:['visible','hidden','prerender'].indexOf(document.visibilityState)>=0?document.visibilityState:'other',documentFocused:document.hasFocus(),events:mediaEvents.slice(),eventCounts:mediaEventCounts,metricsFailures:metricsFailures};}
if(/^\/[0-3]$/.test(location.pathname)){
media.innerHTML='<button id=play>Play pane '+location.pathname+'</button><button id=pause>Pause pane '+location.pathname+'</button><video id=movie controls muted loop playsinline webkit-playsinline preload=auto src=/navigation-test.mp4></video>';
movie=document.getElementById('movie');movie.muted=true;
['loadstart','durationchange','loadedmetadata','loadeddata','canplay','canplaythrough','play','playing','pause','waiting','stalled','suspend','progress','emptied','abort','error','seeking','seeked','ended'].forEach(function(name){movie.addEventListener(name,function(){mediaEventCounts[name]=(mediaEventCounts[name]||0)+1;mediaEvents.push({event:name,atMs:finiteNumber(performance.now()),mediaTime:finiteNumber(movie.currentTime),readyState:movie.readyState,networkState:movie.networkState,errorCode:movie.error?movie.error.code:0});if(mediaEvents.length>32)mediaEvents.shift();});});
document.getElementById('play').onclick=function(){var attempt=++playAttempts;playPromiseState='pending';playStarted=performance.now();playSettled=0;playError='';try{var promise=movie.play();if(promise&&typeof promise.then==='function')promise.then(function(){if(attempt===playAttempts){playPromiseState='fulfilled';playSettled=performance.now();}},function(error){if(attempt===playAttempts){playPromiseState='rejected';playSettled=performance.now();playError=safeErrorName(error);}});else{playPromiseState='unavailable';playSettled=performance.now();}}catch(error){playPromiseState='threw';playSettled=performance.now();playError=safeErrorName(error);}};
document.getElementById('pause').onclick=function(){movie.pause();};
}
popup.onclick=function(){var depth=Number(location.pathname.replace('/popup',''))||0;window.open('/popup'+(depth+1),'_blank');};
try{if(window.opener){window.opener.document.documentElement.dataset.fromChild=location.pathname;openerReady=true;}}catch(e){}
setInterval(function(){if(movie){var delta=movie.currentTime-lastTime;if(delta>0)mediaAdvance+=delta;else if(delta < -1 && isFinite(movie.duration))mediaAdvance+=movie.duration+delta;lastTime=movie.currentTime;}
fetch('/metrics',{method:'POST',body:JSON.stringify({path:location.pathname,instance:instance,ticks:++ticks,y:scrollY,rootY:(document.scrollingElement||document.documentElement).scrollTop,viewport:innerHeight,openerReady:openerReady,childMessage:document.documentElement.dataset.fromChild||'',mediaTime:movie?movie.currentTime:0,mediaAdvance:mediaAdvance,paused:movie?movie.paused:true,muted:movie?movie.muted:false,readyState:movie?movie.readyState:0,playError:playError,mediaDiagnostic:mediaDiagnostic()})}).catch(function(){metricsFailures++;});},200);</script>'''

PAGE_PATH = re.compile(r'/(?:launch|[0-3]|popup[0-9]{1,5})\Z')
MEDIA_EVENTS = frozenset(('loadstart', 'durationchange', 'loadedmetadata', 'loadeddata', 'canplay',
                          'canplaythrough', 'play', 'playing', 'pause', 'waiting', 'stalled', 'suspend',
                          'progress', 'emptied', 'abort', 'error', 'seeking', 'seeked', 'ended'))
PLAY_ERRORS = frozenset(('', 'AbortError', 'NotAllowedError', 'NotSupportedError', 'InvalidStateError',
                         'SecurityError', 'NetworkError', 'TypeError', 'OtherError'))
PLAY_STATES = frozenset(('not_requested', 'pending', 'fulfilled', 'rejected', 'unavailable', 'threw'))
MAX_METRICS_BYTES = 32768
MAX_MEDIA_REQUESTS = 64


def safe_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and abs(value) <= 1_000_000_000 and math.isfinite(value))


def sanitize_metrics(value):
    """Keep fixture numbers/enums only, never URLs, arbitrary errors or headers."""
    if not isinstance(value, dict) or not isinstance(value.get('path'), str) or not PAGE_PATH.fullmatch(value['path']):
        return None
    if not isinstance(value.get('instance'), str) or not re.fullmatch(r'[0-9.eE-]{1,96}', value['instance']):
        return None
    numbers = ('ticks', 'y', 'rootY', 'viewport', 'mediaTime', 'mediaAdvance', 'readyState')
    booleans = ('openerReady', 'paused', 'muted')
    if any(not safe_number(value.get(key)) for key in numbers) or any(type(value.get(key)) is not bool for key in booleans):
        return None
    result = {key: value[key] for key in ('path', 'instance') + numbers + booleans}
    child = value.get('childMessage', '')
    result['childMessage'] = child if isinstance(child, str) and (not child or PAGE_PATH.fullmatch(child)) else ''
    error = value.get('playError', '')
    result['playError'] = error if isinstance(error, str) and error in PLAY_ERRORS else 'OtherError'
    raw = value.get('mediaDiagnostic', {})
    diagnostic = {}
    if isinstance(raw, dict):
        for key in ('networkState', 'errorCode', 'duration', 'videoWidth', 'videoHeight', 'playAttempts',
                    'playElapsedMs', 'decodedFrames', 'droppedFrames', 'metricsFailures'):
            item = raw.get(key)
            if item is None or safe_number(item):
                diagnostic[key] = item
        for key in ('ended', 'seeking', 'sourceIsFixture', 'documentFocused'):
            if type(raw.get(key)) is bool:
                diagnostic[key] = raw[key]
        state = raw.get('playPromiseState')
        if isinstance(state, str) and state in PLAY_STATES:
            diagnostic['playPromiseState'] = state
        visibility = raw.get('visibilityState')
        if isinstance(visibility, str) and visibility in ('visible', 'hidden', 'prerender', 'other'):
            diagnostic['visibilityState'] = visibility
        for key in ('buffered', 'seekable'):
            ranges = raw.get(key, [])
            diagnostic[key] = [list(pair) for pair in ranges[:8]
                               if isinstance(pair, list) and len(pair) == 2
                               and all(safe_number(n) for n in pair) and 0 <= pair[0] <= pair[1]] if isinstance(ranges, list) else []
        events = raw.get('events', [])
        diagnostic['events'] = []
        if isinstance(events, list):
            for event in events[-32:]:
                if not isinstance(event, dict) or not isinstance(event.get('event'), str) or event['event'] not in MEDIA_EVENTS:
                    continue
                item = {'event': event['event']}
                item.update({key: event[key] for key in ('atMs', 'mediaTime', 'readyState', 'networkState', 'errorCode')
                             if safe_number(event.get(key))})
                diagnostic['events'].append(item)
        counts = raw.get('eventCounts', {})
        diagnostic['eventCounts'] = {key: item for key, item in counts.items()
                                     if key in MEDIA_EVENTS and type(item) is int and 0 <= item <= 1_000_000_000} if isinstance(counts, dict) else {}
    result['mediaDiagnostic'] = diagnostic
    return result


def fixture_response(method, target, headers, video_data):
    """Return a bounded single-range response; HEAD always ignores Range."""
    try:
        path = urllib.parse.urlsplit(target).path
    except ValueError:
        path = ''
    route = 'video' if path == '/navigation-test.mp4' else 'page' if PAGE_PATH.fullmatch(path) else 'unknown'
    body = video_data if route == 'video' else HTML if route == 'page' else b''
    status, first, last, range_kind = (200 if route != 'unknown' else 404), None, None, 'absent'
    response_headers = {'Cache-Control': 'no-store', 'Content-Type': 'video/mp4' if route == 'video' else 'text/html; charset=utf-8'}
    if route == 'video':
        response_headers['Accept-Ranges'] = 'bytes'
        value = headers.get('Range')
        if value is not None:
            if method != 'GET':
                range_kind = 'ignored_head'
            elif headers.get('If-Range') is not None:
                range_kind = 'ignored_if_range'  # No entity/date validator is issued by this fixture.
            elif not video_data:
                range_kind = 'ignored_empty'
            elif not isinstance(value, str) or len(value) > 256:
                status, body, range_kind = 416, b'', 'invalid'
            else:
                unit, separator, spec = value.strip().partition('=')
                match = re.fullmatch(r'([0-9]*)-([0-9]*)', spec.strip()) if separator else None
                if separator and unit.strip().lower() != 'bytes':
                    range_kind = 'ignored_unit'
                elif ',' in spec:
                    range_kind = 'ignored_multiple'  # Deliberately ignore unsupported multipart requests.
                elif match is None or not (match[1] or match[2]):
                    status, body, range_kind = 416, b'', 'invalid'
                else:
                    size = len(video_data)
                    if match[1]:
                        first = int(match[1]); last = int(match[2]) if match[2] else size - 1
                        invalid = last < first
                    else:
                        suffix = int(match[2]); first = max(0, size - suffix); last = size - 1
                        invalid = suffix == 0
                    if invalid or first >= size:
                        status, body, range_kind = 416, b'', 'unsatisfiable'
                        first = last = None
                    else:
                        last = min(last, size - 1); status = 206
                        range_kind = 'single' if match[1] else 'suffix'
                        response_headers['Content-Range'] = 'bytes %d-%d/%d' % (first, last, size)
                        body = video_data[first:last + 1]
        if status == 416:
            response_headers['Content-Range'] = 'bytes */' + str(len(video_data))
    response_headers['Content-Length'] = str(len(body))
    return {'status': status, 'headers': response_headers, 'body': b'' if method == 'HEAD' else body,
            'route': route, 'range_kind': range_kind, 'range_start': first, 'range_end': last}


def make_fixture_handler(video_data, seen, diagnostics, lock):
    diagnostics.update({'requests': 0, 'metrics_accepted': 0, 'metrics_rejected': 0,
                        'disconnects': 0, 'media_requests': [], 'media_records_dropped': 0})

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Never log raw targets, headers, client addresses or request bodies.

        def _respond(self, response):
            sent, completed, disconnected = 0, False, False
            try:
                self.send_response(response['status'])
                for key, value in response['headers'].items():
                    self.send_header(key, value)
                self.end_headers()
                body = response['body']
                for offset in range(0, len(body), 65536):
                    chunk = body[offset:offset + 65536]
                    written = self.wfile.write(chunk)
                    if written is None:
                        written = len(chunk)
                    sent += written
                    if written != len(chunk):
                        raise BrokenPipeError('short fixture write')
                self.wfile.flush()
                completed = True
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
                disconnected = True
                self.close_connection = True
            finally:
                with lock:
                    diagnostics['requests'] += 1
                    diagnostics['disconnects'] += int(disconnected)
                    if response['route'] == 'video':
                        records = diagnostics['media_requests']
                        if len(records) == MAX_MEDIA_REQUESTS:
                            records.pop(0); diagnostics['media_records_dropped'] += 1
                        records.append({'method': self.command, 'status': response['status'],
                                        'range_kind': response['range_kind'], 'range_start': response['range_start'],
                                        'range_end': response['range_end'],
                                        'response_bytes': int(response['headers']['Content-Length']),
                                        'body_bytes_sent': sent, 'completed': completed, 'disconnected': disconnected})

        def do_GET(self):
            self._respond(fixture_response('GET', self.path, self.headers, video_data))

        def do_HEAD(self):
            self._respond(fixture_response('HEAD', self.path, self.headers, video_data))

        def do_POST(self):
            status, value = 400, None
            try:
                path = urllib.parse.urlsplit(self.path).path
                length = self.headers.get('Content-Length', '')
                if path != '/metrics':
                    status = 404
                elif not re.fullmatch(r'[0-9]{1,8}', length):
                    status = 400
                elif not 0 < int(length) <= MAX_METRICS_BYTES:
                    status = 413
                else:
                    self.connection.settimeout(5)
                    data = self.rfile.read(int(length))
                    value = sanitize_metrics(json.loads(data)) if len(data) == int(length) else None
                    if value is not None:
                        value['received'] = time.monotonic()
                        with lock:
                            seen[value['path']] = value
                        status = 204
            except (ValueError, UnicodeError, TypeError, RecursionError):
                pass
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
                with lock:
                    diagnostics['disconnects'] += 1
                self.close_connection = True
                return
            with lock:
                diagnostics['metrics_accepted' if status == 204 else 'metrics_rejected'] += 1
            if status != 204:
                self.close_connection = True
            self._respond({'status': status, 'headers': {'Content-Length': '0', 'Cache-Control': 'no-store'},
                           'body': b'', 'route': 'metrics', 'range_kind': 'absent', 'range_start': None, 'range_end': None})

    return Handler


def self_test():
    """Exercise synthetic bytes and in-memory handlers; forbid all real I/O."""
    import socket
    from unittest.mock import patch
    checks = []
    forbidden_calls = {'network': 0, 'subprocess': 0, 'file_io': 0}

    def blocked(kind):
        def fail(*_args, **_kwargs):
            forbidden_calls[kind] += 1
            raise AssertionError('self_test_attempted_real_' + kind)
        return fail

    def ok(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def metrics():
        return {'path': '/0', 'instance': '1000-0.5', 'ticks': 5, 'y': 0, 'rootY': 0, 'viewport': 303,
                'openerReady': False, 'childMessage': '', 'mediaTime': 0, 'mediaAdvance': 0,
                'paused': False, 'muted': True, 'readyState': 1, 'playError': '',
                'mediaDiagnostic': {'networkState': 1, 'errorCode': 0, 'duration': 8,
                                    'buffered': [[0, 8]], 'seekable': [[0, 8]], 'videoWidth': 320,
                                    'videoHeight': 180, 'ended': False, 'seeking': False,
                                    'sourceIsFixture': True, 'playPromiseState': 'pending', 'playAttempts': 1,
                                    'playElapsedMs': 10000, 'decodedFrames': 0, 'droppedFrames': 0,
                                    'visibilityState': 'visible', 'documentFocused': True, 'metricsFailures': 0,
                                    'events': [{'event': 'waiting', 'atMs': 10, 'mediaTime': 0,
                                                'readyState': 1, 'networkState': 1, 'errorCode': 0}],
                                    'eventCounts': {'waiting': 1}}}

    with patch('socket.socket', blocked('network')), \
            patch.object(http.server, 'ThreadingHTTPServer', blocked('network')), \
            patch.object(subprocess, 'run', blocked('subprocess')), \
            patch.object(subprocess, 'check_output', blocked('subprocess')), \
            patch.object(Path, 'read_bytes', blocked('file_io')), \
            patch.object(Path, 'read_text', blocked('file_io')), \
            patch.object(Path, 'write_bytes', blocked('file_io')), \
            patch.object(Path, 'write_text', blocked('file_io')), \
            patch.object(Path, 'open', blocked('file_io')):
        video = bytes(range(256)) * 300
        size = len(video)
        full = fixture_response('GET', '/navigation-test.mp4', {}, video)
        ok('full_get_returns_exact_bytes_and_length', full['status'] == 200 and full['body'] == video
           and full['headers']['Content-Length'] == str(size) and full['headers']['Accept-Ranges'] == 'bytes')
        for name, header, first, last in [('first_byte', 'bytes=0-0', 0, 0),
                                          ('middle', 'bytes=100-199', 100, 199),
                                          ('open_ended', 'bytes=100-', 100, size - 1),
                                          ('clamped_end', 'bytes=100-' + str(size + 100), 100, size - 1),
                                          ('suffix', 'bytes=-10', size - 10, size - 1),
                                          ('oversize_suffix', 'bytes=-' + str(size + 1), 0, size - 1)]:
            item = fixture_response('GET', '/navigation-test.mp4', {'Range': header}, video)
            ok('range_' + name, item['status'] == 206 and item['body'] == video[first:last + 1]
               and item['headers']['Content-Range'] == 'bytes %d-%d/%d' % (first, last, size)
               and item['headers']['Content-Length'] == str(last - first + 1))
        for name, header in [('past_end', 'bytes=' + str(size) + '-'), ('reverse', 'bytes=9-1'),
                             ('zero_suffix', 'bytes=-0'), ('empty', 'bytes=-'), ('malformed', 'bytes=not-a-range'),
                             ('oversized', 'bytes=' + '1' * 300 + '-')]:
            item = fixture_response('GET', '/navigation-test.mp4', {'Range': header}, video)
            ok('range_rejected_' + name, item['status'] == 416 and item['body'] == b''
               and item['headers']['Content-Length'] == '0' and item['headers']['Content-Range'] == 'bytes */' + str(size))
        for name, headers in [('multiple_ignored', {'Range': 'bytes=0-1,3-4'}),
                              ('unknown_unit_ignored', {'Range': 'items=0-1'}),
                              ('unverifiable_if_range_ignored', {'Range': 'bytes=0-1', 'If-Range': 'synthetic'})]:
            item = fixture_response('GET', '/navigation-test.mp4', headers, video)
            ok(name, item['status'] == 200 and item['body'] == video and 'Content-Range' not in item['headers'])
        item = fixture_response('HEAD', '/navigation-test.mp4', {'Range': 'bytes=0-1'}, video)
        ok('head_ignores_range_keeps_full_length_without_body', item['status'] == 200 and item['body'] == b''
           and item['headers']['Content-Length'] == str(size) and 'Content-Range' not in item['headers'])
        item = fixture_response('GET', '/navigation-test.mp4', {'Range': 'bytes=0-'}, b'')
        ok('empty_representation_never_emits_invalid_206', item['status'] == 200 and item['body'] == b''
           and 'Content-Range' not in item['headers'])
        ok('query_does_not_change_video_route', fixture_response('GET', '/navigation-test.mp4?v=1', {}, video)['body'] == video)
        ok('unknown_route_is_404_not_html_disguised_as_video', fixture_response('GET', '/missing.mp4', {}, video)['status'] == 404)
        ok('page_head_omits_html_body', fixture_response('HEAD', '/0', {}, video)['body'] == b''
           and fixture_response('HEAD', '/0', {}, video)['headers']['Content-Length'] == str(len(HTML)))
        clean = sanitize_metrics(metrics())
        ok('fully_buffered_pending_play_is_preserved_for_diagnosis', clean['readyState'] == 1
           and clean['mediaTime'] == 0 and clean['mediaDiagnostic']['buffered'] == [[0, 8]]
           and clean['mediaDiagnostic']['playPromiseState'] == 'pending' and clean['mediaDiagnostic']['errorCode'] == 0)
        for name, state in [('fulfilled', 'fulfilled'), ('rejected', 'rejected'), ('legacy', 'unavailable'), ('threw', 'threw')]:
            value = metrics(); value['mediaDiagnostic']['playPromiseState'] = state
            ok('promise_state_' + name, sanitize_metrics(value)['mediaDiagnostic']['playPromiseState'] == state)
        marker = 'synthetic-private-value'
        value = metrics(); value.update({'currentSrc': marker, 'private': marker, 'playError': marker})
        value['mediaDiagnostic'].update({'currentSrc': marker, 'message': marker, 'error': marker,
                                         'playPromiseState': marker, 'eventCounts': {marker: 1},
                                         'events': [{'event': marker, 'message': marker}]})
        clean = sanitize_metrics(value)
        ok('arbitrary_urls_error_text_and_private_fields_are_dropped', marker not in json.dumps(clean)
           and clean['playError'] == 'OtherError')
        for name, field, bad in [('boolean_number', 'ticks', True), ('nan', 'mediaTime', float('nan')),
                                 ('infinity', 'mediaAdvance', float('inf')), ('huge_integer', 'ticks', 10 ** 400),
                                 ('private_path', 'path', '/private?token=' + marker), ('wrong_type', 'paused', 'false')]:
            value = metrics(); value[field] = bad
            ok('unsafe_metrics_rejected_' + name, sanitize_metrics(value) is None)
        value = metrics(); value['mediaDiagnostic']['events'] *= 50
        value['mediaDiagnostic']['buffered'] *= 20
        clean = sanitize_metrics(value)
        ok('diagnostic_event_and_range_lengths_are_bounded', len(clean['mediaDiagnostic']['events']) == 32
           and len(clean['mediaDiagnostic']['buffered']) == 8)
        seen, diagnostics = {}, {}
        handler = make_fixture_handler(video, seen, diagnostics, threading.Lock())

        class Connection:
            def settimeout(self, _value):
                pass

        class Request(handler):
            def __init__(self, method='GET', path='/navigation-test.mp4', headers=None, body=b'', writer=None):
                self.command = method; self.path = path; self.headers = headers or {}
                self.rfile = io.BytesIO(body); self.wfile = writer if writer is not None else io.BytesIO()
                self.connection = Connection(); self.status = None; self.response_headers = {}; self.close_connection = False

            def send_response(self, status):
                self.status = status

            def send_header(self, key, value):
                self.response_headers[key] = value

            def end_headers(self):
                pass

        request = Request(headers={'Range': 'bytes=100-199', 'Authorization': marker},
                          path='/navigation-test.mp4?token=' + marker)
        request.do_GET()
        ok('real_handler_range_writes_only_requested_bytes', request.status == 206
           and request.wfile.getvalue() == video[100:200] and diagnostics['media_requests'][-1]['body_bytes_sent'] == 100)
        ok('http_diagnostics_never_store_target_query_or_headers', marker not in json.dumps(diagnostics))
        request = Request(method='HEAD', headers={'Range': 'bytes=100-199'}); request.do_HEAD()
        ok('real_handler_head_writes_no_body', request.status == 200 and not request.wfile.getvalue()
           and diagnostics['media_requests'][-1]['body_bytes_sent'] == 0)

        class BrokenWriter(io.BytesIO):
            def __init__(self, error):
                super().__init__(); self.error = error

            def write(self, _body):
                raise self.error('synthetic_disconnect')

        for error in (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            request = Request(writer=BrokenWriter(error)); request.do_GET()
            record = diagnostics['media_requests'][-1]
            ok('disconnect_handled_' + error.__name__, request.close_connection and record['disconnected']
               and not record['completed'] and record['body_bytes_sent'] == 0)

        class HeaderDisconnect(Request):
            def end_headers(self):
                raise ConnectionResetError('synthetic_headers_disconnect')

        request = HeaderDisconnect(); request.do_GET()
        ok('header_disconnect_is_captured_without_traceback', request.close_connection
           and diagnostics['media_requests'][-1]['disconnected'])

        class ShortWriter(io.BytesIO):
            def write(self, body):
                return super().write(body[:-1])

        request = Request(writer=ShortWriter()); request.do_GET()
        ok('short_write_cannot_claim_completed_transfer', not diagnostics['media_requests'][-1]['completed']
           and diagnostics['media_requests'][-1]['disconnected'])
        body = json.dumps(metrics()).encode()
        request = Request('POST', '/metrics', {'Content-Length': str(len(body))}, body)
        request.do_POST()
        ok('valid_metrics_post_is_accepted_with_diagnostic', request.status == 204
           and seen['/0']['mediaDiagnostic']['playPromiseState'] == 'pending')
        accepted = diagnostics['metrics_accepted']
        for name, path, headers, body in [('missing_length', '/metrics', {}, b''),
                                          ('oversized', '/metrics', {'Content-Length': str(MAX_METRICS_BYTES + 1)}, b''),
                                          ('invalid_json', '/metrics', {'Content-Length': '1'}, b'{'),
                                          ('truncated', '/metrics', {'Content-Length': '100'}, b'{}'),
                                          ('unknown_path', '/private', {'Content-Length': '2'}, b'{}')]:
            request = Request('POST', path, headers, body); request.do_POST()
            ok('invalid_metrics_post_rejected_' + name, request.status in (400, 404, 413)
               and request.close_connection and diagnostics['metrics_accepted'] == accepted)
        for _ in range(MAX_MEDIA_REQUESTS + 1):
            Request(method='HEAD').do_HEAD()
        ok('http_media_history_is_bounded', len(diagnostics['media_requests']) == MAX_MEDIA_REQUESTS
           and diagnostics['media_records_dropped'] > 0)
        ok('all_real_io_guards_remain_unused', not any(forbidden_calls.values()))
    print(json.dumps({'result': 'PASS', 'checks': len(checks), 'network_requests': forbidden_calls['network'],
                      'device_or_subprocess_commands': forbidden_calls['subprocess'],
                      'files_read_or_written': forbidden_calls['file_io'], 'checks_passed': checks}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--serial', default='emulator-5584')
    p.add_argument('--physical-device', action='store_true', help='Explicitly allow native UI testing on a physical device')
    p.add_argument('--sequential-video', action='store_true',
                   help='Test videos one at a time with four live JS panes; does not test simultaneous four-video playback')
    p.add_argument('--output-prefix', default='', help='Safe filename prefix for the result artifact')
    p.add_argument('--self-test', action='store_true', help='Run synthetic, in-memory fixture tests without ADB, files or networking')
    args = p.parse_args()
    if args.self_test:
        self_test()
        return
    physical_device = not args.serial.startswith('emulator-')
    if physical_device and not args.physical_device:
        raise RuntimeError('Physical-device UI testing requires --physical-device')
    if not re.fullmatch(r'[A-Za-z0-9_.-]*', args.output_prefix):
        raise ValueError('Output prefix must be a filename prefix')
    if not VIDEO.is_file():
        raise RuntimeError('Missing local synthetic video: run scripts/remote-navigation-smoke.py once to generate build/qa/navigation-test.mp4')
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial]
    seen, checks = {}, []
    video_data = VIDEO.read_bytes()
    fixture_lock = threading.Lock()
    http_diagnostics = {}
    Handler = make_fixture_handler(video_data, seen, http_diagnostics, fixture_lock)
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
              'fixture_media': {'bytes': len(video_data), 'sha256': hashlib.sha256(video_data).hexdigest()},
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
        with fixture_lock:
            result['last_fixture_states'] = deepcopy(seen)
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
        with fixture_lock:
            result['http_diagnostics'] = deepcopy(http_diagnostics)
        try:
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        except Exception as error:
            cleanup_errors.append('write result report: ' + str(error))
        if cleanup_errors and primary_error is None:
            raise RuntimeError('; '.join(cleanup_errors))
        if primary_error is None:
            print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__': main()
