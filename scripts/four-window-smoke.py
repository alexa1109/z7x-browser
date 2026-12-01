#!/usr/bin/env python3
"""Exercise four live TV panes over adb reverse without external websites.

Requires an already installed browser with system networking selected. Uses
only native UI, remote key events and a page reporting its own state to HTTP.
The optional --sequential-video mode pauses each of the first three videos
before leaving its pane. A pass in that mode does not prove simultaneous
four-video playback; the default mode retains that separate assertion.
--entry-video starts from a playing MainActivity video page, checks retirement
of that document, and verifies restored page state and fresh frame progress
after normal four-window exit, even if a four-video assertion failed.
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
import secrets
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
MAX_ENTRY_DOCUMENTS = 64
MAX_ENTRY_REPORT_HISTORY = 16
FOUR_WINDOW_ACTIONS = ('进入当前窗口', '网址 / 搜索', '选择其他窗口', '后退', '前进', '重新加载',
                       'TV 焦点（兼容）', '光标模式', '翻页模式', '向下翻页（退出视频全屏）',
                       '向上翻页', '关闭当前窗口', '返回单窗口浏览器')


def entry_fixture_html(token):
    """Change only the optional owned launch fixture; default HTML stays byte-identical."""
    if not isinstance(token, str) or not re.fullmatch(r'[0-9a-f]{12}', token):
        raise ValueError('Invalid owned entry marker')
    page = HTML.replace(b'if(/^\\/[0-3]$/.test(location.pathname)){',
                        b"if(/^\\/[0-3]$/.test(location.pathname)||location.pathname==='/launch'){")
    page = page.replace(b'metricsFailures=0;', b"metricsFailures=0,entryMarker='',entryStorage=false;")
    page = page.replace(b'<video id=movie controls', b'<button id=entrymark>Mark entry state</button><video id=movie controls')
    page = page.replace(b'preload=auto', b'preload=none')
    state = ("media.style.position='sticky';media.style.top='0';"
             "try{entryMarker=localStorage.getItem('fourpane-entry-marker')||'';entryStorage=true;}catch(e){}"
             "document.getElementById('entrymark').onclick=function(){try{localStorage.setItem('fourpane-entry-marker','"
             + token + "');entryMarker=localStorage.getItem('fourpane-entry-marker')||'';entryStorage=true;}"
             "catch(e){entryStorage=false;}window.scrollTo(0,180);};").encode('ascii')
    page = page.replace(b"movie=document.getElementById('movie');movie.muted=true;",
                        b"movie=document.getElementById('movie');movie.muted=true;" + state)
    page = page.replace(b"childMessage:document.documentElement.dataset.fromChild||'',",
                        b"childMessage:document.documentElement.dataset.fromChild||'',entryMarker:entryMarker,entryStorage:entryStorage,")
    # Quality totalVideoFrames is not a decoded-frame counter. Keep its source
    # and use non-dropped frame progress for this optional strict sentinel.
    page = page.replace(b'decodedFrames:movie?finiteNumber(quality?quality.totalVideoFrames:movie.webkitDecodedFrameCount):null,',
                        b"counterSource:quality?'quality':(movie&&typeof movie.webkitDecodedFrameCount==='number'?'webkit':'none'),totalFrames:quality?finiteNumber(quality.totalVideoFrames):null,decodedFrames:movie&&!quality?finiteNumber(movie.webkitDecodedFrameCount):null,")
    return page


def entry_progress(before, after):
    """Media time and explicit counter progress are both required, never mere presence."""
    a, b = before.get('mediaDiagnostic', {}), after.get('mediaDiagnostic', {})
    source = b.get('counterSource', 'none')
    def delta(key):
        first, last = a.get(key), b.get(key)
        return last - first if safe_number(first) and safe_number(last) else None
    decoded, total, dropped = (delta(key) for key in ('decodedFrames', 'totalFrames', 'droppedFrames'))
    frames = (total - dropped if source == 'quality' and total is not None and dropped is not None
              else decoded if source == 'webkit' else None)
    advance = after.get('mediaAdvance', 0) - before.get('mediaAdvance', 0)
    reasons = []
    if before.get('instance') != after.get('instance'): reasons.append('entry_document_changed_during_play')
    if before.get('path') != '/launch' or after.get('path') != '/launch': reasons.append('entry_path_changed')
    if after.get('ticks', 0) <= before.get('ticks', 0): reasons.append('entry_metrics_not_fresh')
    if b.get('errorCode') or after.get('playError'): reasons.append('entry_media_error')
    if after.get('paused') or not after.get('muted') or after.get('readyState', 0) < 2: reasons.append('entry_media_not_playing')
    if b.get('playPromiseState') not in ('fulfilled', 'unavailable'): reasons.append('entry_play_promise_unsettled')
    if b.get('visibilityState') != 'visible': reasons.append('entry_document_hidden')
    if not b.get('sourceIsFixture'): reasons.append('entry_source_not_fixture')
    if advance <= .5: reasons.append('entry_media_time_not_advancing')
    if a.get('counterSource') != source: reasons.append('entry_counter_source_changed')
    if frames is None or frames <= 0: reasons.append('entry_frame_counter_not_advancing')
    if source == 'quality' and (total is None or dropped is None or total < 0 or dropped < 0): reasons.append('entry_quality_counter_reset')
    return {'passed': not reasons, 'reasons': reasons, 'counter_source': source,
            'advance_delta': advance, 'decoded_delta': decoded, 'total_delta': total,
            'dropped_delta': dropped, 'non_dropped_delta': total - dropped if total is not None and dropped is not None else None,
            'before': deepcopy(before), 'after': deepcopy(after)}


def entry_restoration(before, after, token):
    reasons = []
    if after.get('path') != '/launch': reasons.append('restored_entry_path_differs')
    if not after.get('instance') or after.get('instance') == before.get('instance'): reasons.append('old_entry_document_not_retired')
    if not after.get('entryStorage') or after.get('entryMarker') != token: reasons.append('entry_persistent_marker_not_restored')
    before_y = max(before.get('y', 0), before.get('rootY', 0))
    after_y = max(after.get('y', 0), after.get('rootY', 0))
    if before_y < 100 or abs(after_y - before_y) > 12: reasons.append('entry_scroll_state_not_restored')
    if after.get('mediaDiagnostic', {}).get('visibilityState') != 'visible': reasons.append('restored_entry_document_hidden')
    return {'passed': not reasons, 'reasons': reasons, 'scroll_before': before_y, 'scroll_after': after_y,
            'document_recreated': before.get('instance') != after.get('instance'), 'after': deepcopy(after)}


class EntryDocumentReports:
    """Bounded optional evidence, independent of the legacy latest-by-path map.

    A reordered or duplicate sequence cannot roll back the accepted state or
    make a reporting document look quiet: every arrival updates last_received.
    Callers use the fixture lock for both writes and snapshots.
    """
    def __init__(self, limit=MAX_ENTRY_DOCUMENTS):
        self.limit = limit
        self.records = {}
        self.evicted = 0

    def record(self, value):
        key = (value['path'], value['instance'])
        record = self.records.get(key)
        if record is None:
            if len(self.records) >= self.limit:
                self.records.pop(next(iter(self.records)))
                self.evicted += 1
            record = {'path': key[0], 'instance': key[1], 'first_received': value['received'],
                      'last_received': value['received'], 'reports': 0,
                      'sequence_rejections': 0, 'recent_reports': [], 'state': {}}
            self.records[key] = record
        record['last_received'] = value['received']
        record['reports'] += 1
        accepted = not record['state'] or value['ticks'] > record['state']['ticks']
        record['recent_reports'].append({'ticks': value['ticks'], 'received': value['received'], 'accepted': accepted})
        del record['recent_reports'][:-MAX_ENTRY_REPORT_HISTORY]
        if accepted:
            record['state'] = deepcopy(value)
        else:
            record['sequence_rejections'] += 1
        return accepted

    def document(self, instance, path='/launch'):
        record = deepcopy(self.records.get((path, instance), {}))
        if record:
            record['history_complete'] = self.evicted == 0
        return record

    def instances(self, path='/launch'):
        return {instance for record_path, instance in self.records if record_path == path}

    def snapshot(self):
        return {'evicted_documents': self.evicted,
                'documents': [self.document(instance, path) for path, instance in self.records]}


def entry_document_quiet(before, after, instance, now):
    """Only the original Main document's own evidence can prove its silence."""
    reasons = []
    if not before or not after:
        reasons.append('old_entry_document_evidence_missing')
    if any(record.get('history_complete') is not True for record in (before, after)):
        reasons.append('old_entry_document_history_incomplete')
    if any(record.get('path') != '/launch' or record.get('instance') != instance for record in (before, after)):
        reasons.append('old_entry_document_identity_differs')
    if any(record.get('sequence_rejections', 0) for record in (before, after)):
        reasons.append('old_entry_document_sequence_rejected')
    if (before.get('reports') != after.get('reports')
            or before.get('last_received') != after.get('last_received')
            or before.get('state', {}).get('ticks') != after.get('state', {}).get('ticks')):
        reasons.append('old_entry_document_still_reporting')
    if now - after.get('last_received', now) < 1:
        reasons.append('old_entry_document_quiet_window_not_reached')
    return {'passed': not reasons, 'reasons': reasons, 'before': deepcopy(before), 'after': deepcopy(after)}


def entry_restored_document(before, documents, known_instances, since, now, token):
    """Select one new document created during normal exit; known pane0 is ineligible."""
    candidates = [record for record in documents
                  if record.get('path') == '/launch' and record.get('instance') not in known_instances
                  and record.get('first_received', 0) >= since
                  and now - record.get('state', {}).get('received', 0) < 2]
    result = {'passed': False, 'candidate_instances': [record['instance'] for record in candidates], 'reasons': []}
    if len(candidates) != 1:
        result['reasons'].append('restored_entry_document_not_unique_and_fresh')
        return result
    record = candidates[0]
    result.update(entry_restoration(before, record['state'], token))
    if record.get('history_complete') is not True:
        result['reasons'].append('restored_entry_document_history_incomplete')
    if record.get('sequence_rejections', 0):
        result['reasons'].append('restored_entry_document_sequence_rejected')
    result['passed'] = not result['reasons']
    result['state'] = deepcopy(record['state'])
    return result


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
    marker = value.get('entryMarker')
    if isinstance(marker, str) and (not marker or re.fullmatch(r'[0-9a-f]{12}', marker)):
        result['entryMarker'] = marker
    if type(value.get('entryStorage')) is bool:
        result['entryStorage'] = value['entryStorage']
    child = value.get('childMessage', '')
    result['childMessage'] = child if isinstance(child, str) and (not child or PAGE_PATH.fullmatch(child)) else ''
    error = value.get('playError', '')
    result['playError'] = error if isinstance(error, str) and error in PLAY_ERRORS else 'OtherError'
    raw = value.get('mediaDiagnostic', {})
    diagnostic = {}
    if isinstance(raw, dict):
        for key in ('networkState', 'errorCode', 'duration', 'videoWidth', 'videoHeight', 'playAttempts',
                    'playElapsedMs', 'decodedFrames', 'totalFrames', 'droppedFrames', 'metricsFailures'):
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
        source = raw.get('counterSource')
        if isinstance(source, str) and source in ('quality', 'webkit', 'none'):
            diagnostic['counterSource'] = source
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


def fixture_response(method, target, headers, video_data, entry_token=None):
    """Return a bounded single-range response; HEAD always ignores Range."""
    try:
        path = urllib.parse.urlsplit(target).path
    except ValueError:
        path = ''
    route = 'video' if path == '/navigation-test.mp4' else 'page' if PAGE_PATH.fullmatch(path) else 'unknown'
    body = video_data if route == 'video' else HTML if route == 'page' else b''
    if route == 'page' and path == '/launch' and entry_token is not None:
        body = entry_fixture_html(entry_token)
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


def make_fixture_handler(video_data, seen, diagnostics, lock, entry_token=None, entry_documents=None):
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
            self._respond(fixture_response('GET', self.path, self.headers, video_data, entry_token))

        def do_HEAD(self):
            self._respond(fixture_response('HEAD', self.path, self.headers, video_data, entry_token))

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
                            if entry_documents is None or entry_documents.record(value):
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


def browser_pid(output):
    pids = []
    for line in output.decode('utf-8', 'replace').splitlines():
        columns = line.split()
        if (len(columns) >= 3 and columns[-1] == 'com.lantern.tvbrowser'
                and re.fullmatch(r'[0-9]{1,10}', columns[1]) and 0 < int(columns[1]) < 2 ** 31):
            pids.append(int(columns[1]))
    if len(pids) > 1:
        raise AssertionError('Ambiguous main-browser PID')
    return pids[0] if pids else None


def activity_observation(output):
    """Keep owned activity booleans only; ignore historical last-paused records."""
    lines = output.decode('utf-8', 'replace').splitlines()
    records = [line for line in lines if re.match(r'^\s*(?:\*\s*)?(?:Hist|Run) #\d+:', line)]
    resumed = [line for line in lines if re.match(
        r'^\s*(?:mResumedActivity|ResumedActivity|topResumedActivity|mFocusedActivity)\s*[:=]', line)]
    def owned(line, activity):
        return bool(re.search(r'\bcom\.lantern\.tvbrowser/(?:\.|com\.lantern\.tvbrowser\.)'
                              + activity + r'(?=[\s}])', line))
    return {'active_records_readable': bool(records),
            'multiwindow_active': any(owned(line, 'MultiWindowActivity') for line in records + resumed),
            'multiwindow_resumed': any(owned(line, 'MultiWindowActivity') for line in resumed),
            'main_resumed': any(owned(line, 'MainActivity') for line in resumed)}


def exit_ui_observation(root):
    """Only native owned dialog labels can authorize the normal exit click."""
    parents = {id(child): parent for parent in root.iter() for child in parent}
    nodes = []
    for node in root.iter('node'):
        ancestor, web = node, False
        while ancestor is not None:
            if ancestor.get('class', '').endswith('WebView'):
                web = True; break
            ancestor = parents.get(id(ancestor))
        if not web:
            nodes.append(node)
    titles = [node.get('text', '') for node in nodes
              if node.get('resource-id', '').endswith('/alertTitle')]
    tools = len(titles) == 1 and bool(re.fullmatch(r'窗口 [1-4] · 四窗口工具', titles[0]))
    address = len(titles) == 1 and bool(re.fullmatch(r'窗口 [1-4] · 网址 / 搜索', titles[0]))
    result = {'dialog': 'tools' if tools else 'address' if address else 'other' if titles else 'none',
              'multiwindow_hint': any(node.get('text', '').startswith('选窗：')
                                      or re.fullmatch(r'窗口 [1-4] 操作中 · 返回键选窗 · 菜单 / 长按确认：工具',
                                                      node.get('text', '')) for node in nodes),
              'list_focused': False, 'footer_focused': False, 'exit_bounds': None,
              'cancel_bounds': None, 'visible_indices': []}
    def bounds(node):
        match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
        values = list(map(int, match.groups())) if match else []
        return values if (len(values) == 4 and 0 <= values[0] < values[2] <= 16384
                          and 0 <= values[1] < values[3] <= 16384) else None
    if address:
        cancel = [node for node in nodes if node.get('class') == 'android.widget.Button'
                  and node.get('text') == '取消']
        result['cancel_bounds'] = bounds(cancel[0]) if len(cancel) == 1 else None
    if tools:
        listings = [node for node in nodes if node.get('class') == 'android.widget.ListView'
                    and node.get('resource-id', '').endswith('/select_dialog_listview')]
        result['footer_focused'] = any(node.get('class') == 'android.widget.Button'
                                       and node.get('focused') == 'true' for node in nodes)
        if len(listings) == 1:
            listing = listings[0]
            result['list_focused'] = any(node.get('focused') == 'true' for node in listing.iter('node'))
            rows = list(listing.iter('node'))
            result['visible_indices'] = sorted({FOUR_WINDOW_ACTIONS.index(node.get('text')) for node in rows
                                                 if node.get('text') in FOUR_WINDOW_ACTIONS})
            exits = [node for node in rows if node.get('text') == FOUR_WINDOW_ACTIONS[-1]]
            result['exit_bounds'] = bounds(exits[0]) if len(exits) == 1 else None
    return result


class ReleaseFailure(RuntimeError):
    pass


def release_four_window(adb, key, ui, read_states, keep_process=False, expected_pid=None,
                        sleep=time.sleep, clock=time.monotonic):
    """Exit through owned UI, observe retirement, then apply explicit stop policy."""
    report = {'normal_exit_verified': False, 'keep_process_requested': keep_process,
              'fallback_force_stop_used': False, 'default_final_force_stop_used': False,
              'same_process_preserved': False, 'pid_before': None, 'pid_after': None,
              'activity_observations': [], 'ui_observations': [],
              'codec_release_verified': False}
    def activity():
        observation = activity_observation(adb('shell', 'dumpsys', 'activity', 'activities'))
        report['activity_observations'].append(observation)
        report['activity_observations'] = report['activity_observations'][-24:]
        return observation
    def observe_ui():
        observation = exit_ui_observation(ui())
        report['ui_observations'].append(observation)
        report['ui_observations'] = report['ui_observations'][-24:]
        return observation
    def pid():
        return browser_pid(adb('shell', 'ps', '-A'))
    def tap(bounds):
        if bounds is None:
            raise ReleaseFailure('owned_native_control_bounds_unavailable')
        adb('shell', 'input', 'tap', str((bounds[0] + bounds[2]) // 2), str((bounds[1] + bounds[3]) // 2))
        sleep(.2)
    def pane_snapshot():
        return {path: {field: value.get(field) for field in ('instance', 'ticks', 'received')}
                for path, value in read_states().items()
                if re.fullmatch(r'/(?:[0-3]|popup[0-9]{1,5})', path)}
    try:
        report['pid_before'] = pid()
        before = activity()
        if not before['active_records_readable']:
            raise ReleaseFailure('activity_task_records_unreadable')
        if before['multiwindow_active']:
            if not before['multiwindow_resumed']:
                raise ReleaseFailure('four_window_is_not_foreground')
            observed = observe_ui()
            if observed['dialog'] == 'address':
                tap(observed['cancel_bounds'])
                observed = observe_ui()
            if observed['dialog'] == 'none':
                key(82)
                deadline = clock() + 6
                while clock() < deadline:
                    observed = observe_ui()
                    if observed['dialog'] == 'tools':
                        break
                    sleep(.2)
            for _ in range(18):
                if observed['dialog'] != 'tools':
                    raise ReleaseFailure('owned_four_window_tools_unavailable')
                if observed['exit_bounds'] is not None:
                    tap(observed['exit_bounds'])
                    report['normal_exit_action'] = 'owned_tools_return_to_single_window'
                    break
                if observed['footer_focused']:
                    key(19)
                elif observed['list_focused'] and observed['visible_indices']:
                    key(20)
                else:
                    raise ReleaseFailure('owned_tools_list_focus_unavailable')
                observed = observe_ui()
            else:
                raise ReleaseFailure('owned_native_exit_item_unavailable')
        else:
            report['normal_exit_action'] = 'four_window_already_absent'
        deadline = clock() + 10
        while clock() < deadline:
            after = activity()
            if after['active_records_readable'] and not after['multiwindow_active'] and after['main_resumed']:
                break
            sleep(.25)
        else:
            raise ReleaseFailure('four_window_did_not_retire_to_main')
        observed = observe_ui()
        if observed['multiwindow_hint'] or observed['dialog'] in ('tools', 'address'):
            raise ReleaseFailure('four_window_native_ui_still_present')
        snapshot, quiet_since = pane_snapshot(), clock()
        deadline = clock() + 5
        report['pane_records_observed'] = len(snapshot)
        while clock() < deadline:
            sleep(.25)
            current = pane_snapshot()
            if current != snapshot:
                snapshot, quiet_since = current, clock()
            if clock() - quiet_since >= 1:
                break
        else:
            raise ReleaseFailure('pane_metrics_continue_after_activity_exit')
        report['pane_reports_quiet'] = True
        report['pane_quiet_window_seconds'] = 1
        report['pane_final_samples'] = snapshot
        report['pid_after_normal_exit'] = pid()
        if report['pid_after_normal_exit'] is None:
            raise ReleaseFailure('main_browser_process_missing_after_normal_exit')
        report['normal_exit_verified'] = True
        report['retirement_evidence'] = 'no_active_four_window_record_main_resumed_native_ui_absent_pane_reports_quiet'
        if keep_process:
            report['pid_after'] = report['pid_after_normal_exit']
            report['same_process_preserved'] = (report['pid_before'] == report['pid_after']
                                                 and expected_pid == report['pid_after'])
            if not report['same_process_preserved']:
                raise ReleaseFailure('main_browser_pid_changed_before_or_during_normal_exit')
        else:
            report['default_final_force_stop_used'] = True
            adb('shell', 'am', 'force-stop', 'com.lantern.tvbrowser')
            report['pid_after'] = pid()
            stopped = activity()
            report['default_final_force_stop_verified'] = (report['pid_after'] is None
                                                           and stopped['active_records_readable']
                                                           and not stopped['multiwindow_active'])
            if not report['default_final_force_stop_verified']:
                raise ReleaseFailure('default_final_force_stop_not_verified')
    except Exception as error:
        report['normal_exit_error'] = str(error) if isinstance(error, ReleaseFailure) else 'device_or_native_ui_operation_failed'
        report['normal_exit_error_type'] = type(error).__name__
        report['same_process_preserved'] = False
        report['fallback_force_stop_used'] = True
        try:
            adb('shell', 'am', 'force-stop', 'com.lantern.tvbrowser')
            report['pid_after'] = pid()
            stopped = activity()
            report['fallback_force_stop_verified'] = (report['pid_after'] is None
                                                       and stopped['active_records_readable']
                                                       and not stopped['multiwindow_active'])
        except Exception as fallback_error:
            report['fallback_force_stop_verified'] = False
            report['fallback_error_type'] = type(fallback_error).__name__
    report['passed'] = (report['normal_exit_verified'] and not report['fallback_force_stop_used']
                         and (report['same_process_preserved'] if keep_process
                              else report.get('default_final_force_stop_verified', False)))
    return report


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

        class NativeReleaseFixture:
            def __init__(self, address=False, exit_works=True, continued_metrics=False, changed_pid=False):
                self.running = True; self.multi = True; self.dialog = 'address' if address else 'none'
                self.exit_works = exit_works; self.continued_metrics = continued_metrics
                self.changed_pid = changed_pid; self.elapsed = 0.; self.downs = 0; self.samples = 0
                self.commands = []; self.keys = []

            def sleep(self, seconds):
                self.elapsed += seconds

            def clock(self):
                return self.elapsed

            def adb(self, *parts):
                self.commands.append(parts)
                if parts == ('shell', 'ps', '-A'):
                    number = 124 if self.changed_pid and not self.multi else 123
                    return ('USER PID PPID NAME\n' +
                            ('u0_a1 ' + str(number) + ' 1 com.lantern.tvbrowser\n' if self.running else '')).encode()
                if parts == ('shell', 'dumpsys', 'activity', 'activities'):
                    name = 'MultiWindowActivity' if self.multi else 'MainActivity' if self.running else 'Launcher'
                    package = 'com.lantern.tvbrowser' if self.running else 'com.android.launcher'
                    lines = ['* Hist #0: ActivityRecord{123 u0 ' + package + '/.' + name + ' t1}',
                             'mResumedActivity: ActivityRecord{123 u0 ' + package + '/.' + name + ' t1}']
                    return ('\n'.join(lines)).encode()
                if parts[:3] == ('shell', 'input', 'tap'):
                    if self.dialog == 'address':
                        self.dialog = 'none'
                    elif self.dialog == 'tools' and self.downs >= 2 and self.exit_works:
                        self.multi = False; self.dialog = 'none'
                    return b''
                if parts == ('shell', 'am', 'force-stop', 'com.lantern.tvbrowser'):
                    self.running = False; self.multi = False; self.dialog = 'none'; return b''
                raise AssertionError('Unexpected mock device action')

            def key(self, code):
                self.keys.append(code)
                if code == 82:
                    self.dialog = 'tools'
                elif code == 20 and self.dialog == 'tools':
                    self.downs += 1
                else:
                    raise AssertionError('Unobserved mock navigation action')

            def ui(self):
                root = ET.Element('hierarchy')
                if self.multi:
                    ET.SubElement(root, 'node', {'text': '选窗：方向键切换 · 确认进入 / 新建 · 菜单键操作 · 返回单窗口'})
                if self.dialog in ('tools', 'address'):
                    title = '窗口 1 · 四窗口工具' if self.dialog == 'tools' else '窗口 1 · 网址 / 搜索'
                    ET.SubElement(root, 'node', {'text': title, 'resource-id': 'android:id/alertTitle'})
                if self.dialog == 'tools':
                    listing = ET.SubElement(root, 'node', {'class': 'android.widget.ListView',
                        'resource-id': 'android:id/select_dialog_listview', 'focused': 'true'})
                    label = FOUR_WINDOW_ACTIONS[-1] if self.downs >= 2 else FOUR_WINDOW_ACTIONS[self.downs]
                    ET.SubElement(listing, 'node', {'text': label, 'bounds': '[10,20][210,80]'})
                elif self.dialog == 'address':
                    ET.SubElement(root, 'node', {'class': 'android.widget.Button', 'text': '取消',
                                               'bounds': '[30,40][230,100]'})
                return root

            def states(self):
                self.samples += 1
                count = self.samples if self.continued_metrics else 1
                return {'/0': {'instance': '1000-0.5', 'ticks': count, 'received': count},
                        '/launch': {'instance': '1001-0.5', 'ticks': self.samples, 'received': self.samples}}

            def release(self, keep=True):
                return release_four_window(self.adb, self.key, self.ui, self.states, keep_process=keep,
                                           expected_pid=123, sleep=self.sleep, clock=self.clock)

        native = NativeReleaseFixture(address=True)
        released = native.release()
        ok('normal_native_exit_cancels_owned_address_and_preserves_same_process', released['passed']
           and released['normal_exit_verified'] and released['same_process_preserved']
           and released['pid_before'] == released['pid_after'] == 123
           and not released['fallback_force_stop_used'] and not released['default_final_force_stop_used'])
        ok('normal_exit_uses_observed_owned_menu_and_never_blind_back', native.keys == [82, 20, 20]
           and 4 not in native.keys and released['normal_exit_action'] == 'owned_tools_return_to_single_window'
           and released['pane_reports_quiet'] and released['pane_records_observed'] == 1
           and not released['codec_release_verified'])
        native = NativeReleaseFixture(); released = native.release(keep=False)
        ok('default_stop_is_separate_from_exception_fallback_and_follows_normal_exit', released['passed']
           and released['normal_exit_verified'] and released['default_final_force_stop_used']
           and released['default_final_force_stop_verified'] and not released['fallback_force_stop_used']
           and released['pid_after'] is None)
        for name, options, reason in [('exit_not_retired', {'exit_works': False}, 'four_window_did_not_retire_to_main'),
                                      ('live_pane_after_exit', {'continued_metrics': True}, 'pane_metrics_continue_after_activity_exit'),
                                      ('pid_changed', {'changed_pid': True}, 'main_browser_pid_changed_before_or_during_normal_exit')]:
            native = NativeReleaseFixture(**options); released = native.release()
            ok('fallback_cannot_claim_same_process_or_pass_' + name, not released['passed']
               and not released['same_process_preserved'] and released['fallback_force_stop_used']
               and released['fallback_force_stop_verified'] and released['normal_exit_error'] == reason)
        native = NativeReleaseFixture(); native.dialog = 'tools'; native.downs = 2
        root = ET.Element('hierarchy'); web = ET.SubElement(root, 'node', {'class': 'android.webkit.WebView'})
        for node in list(native.ui()):
            web.append(node)
        spoofed = exit_ui_observation(root)
        ok('dom_labels_cannot_authorize_native_exit_or_hide_active_panes', spoofed['dialog'] == 'none'
           and spoofed['exit_bounds'] is None and not spoofed['multiwindow_hint'])
        historical = (b'* Hist #0: ActivityRecord{123 u0 com.lantern.tvbrowser/.MainActivity t1}\n'
                      b'mResumedActivity: ActivityRecord{123 u0 com.lantern.tvbrowser/.MainActivity t1}\n'
                      b'mLastPausedActivity: ActivityRecord{124 u0 com.lantern.tvbrowser/.MultiWindowActivity t1}')
        observed = activity_observation(historical)
        ok('activity_retirement_ignores_historical_last_paused_record', observed['active_records_readable']
           and observed['main_resumed'] and not observed['multiwindow_active'])
        ok('unrecognized_activity_dump_cannot_prove_retirement', not activity_observation(b'PRIVATE_DUMP')['active_records_readable'])
        ok('all_real_io_guards_remain_unused', not any(forbidden_calls.values()))
    print(json.dumps({'result': 'PASS', 'checks': len(checks), 'network_requests': forbidden_calls['network'],
                      'device_or_subprocess_commands': forbidden_calls['subprocess'],
                      'files_read_or_written': forbidden_calls['file_io'], 'checks_passed': checks}))


def entry_video_self_test():
    """Additional pure host tests; default self_test() and its 60 checks stay intact."""
    import socket
    from unittest.mock import patch
    checks = []
    forbidden = {'network': 0, 'subprocess': 0, 'files': 0}
    def blocked(kind):
        def fail(*_args, **_kwargs):
            forbidden[kind] += 1
            raise AssertionError('entry_self_test_attempted_real_' + kind)
        return fail
    def ok(name, value):
        if not value:
            raise AssertionError(name)
        checks.append(name)
    with patch('socket.socket', blocked('network')), \
            patch.object(http.server, 'ThreadingHTTPServer', blocked('network')), \
            patch.object(subprocess, 'run', blocked('subprocess')), \
            patch.object(subprocess, 'check_output', blocked('subprocess')), \
            patch.object(Path, 'open', blocked('files')), \
            patch.object(Path, 'read_bytes', blocked('files')), \
            patch.object(Path, 'read_text', blocked('files')), \
            patch.object(Path, 'write_bytes', blocked('files')), \
            patch.object(Path, 'write_text', blocked('files')):
        token, video = '0123456789ab', b'local-synthetic-fixture'
        launch = fixture_response('GET', '/launch', {}, video)
        entry = fixture_response('GET', '/launch', {}, video, token)
        ok('default_launch_remains_original_video_free_html', launch['body'] == HTML
           and b"location.pathname==='/launch'" not in launch['body'])
        ok('entry_flag_adds_launch_video_and_real_state_control', entry['body'] != HTML
           and b"location.pathname==='/launch'" in entry['body'] and b'Mark entry state' in entry['body']
           and b'preload=none' in entry['body'] and token.encode() in entry['body'])
        ok('entry_flag_does_not_change_four_pane_or_popup_fixtures',
           all(fixture_response('GET', path, {}, video, token)['body'] == HTML for path in ('/0', '/1', '/2', '/3', '/popup1')))
        head = fixture_response('HEAD', '/launch', {}, video, token)
        ok('entry_head_uses_correct_length_without_body', not head['body']
           and head['headers']['Content-Length'] == str(len(entry['body'])))
        ok('entry_keeps_quality_total_distinct_from_decoded', b'totalFrames:quality?' in entry['body']
           and b'decodedFrames:movie&&!quality?' in entry['body']
           and b'decodedFrames:movie?finiteNumber(quality?quality.totalVideoFrames' not in entry['body'])
        before = {'path': '/launch', 'instance': '1000-0.5', 'ticks': 3, 'y': 180, 'rootY': 180, 'viewport': 303,
                  'openerReady': False, 'childMessage': '', 'mediaTime': 1., 'mediaAdvance': 1.,
                  'paused': False, 'muted': True, 'readyState': 4, 'playError': '',
                  'entryMarker': token, 'entryStorage': True,
                  'mediaDiagnostic': {'errorCode': 0, 'sourceIsFixture': True, 'playPromiseState': 'fulfilled',
                                      'visibilityState': 'visible', 'counterSource': 'webkit', 'decodedFrames': 12,
                                      'totalFrames': None, 'droppedFrames': 0}}
        after = deepcopy(before); after.update(ticks=8, mediaAdvance=2., mediaTime=2.)
        after['mediaDiagnostic']['decodedFrames'] = 24
        ok('entry_webkit_requires_real_time_and_decoded_progress', entry_progress(before, after)['passed'])
        for name, update in (('paused', {'paused': True}), ('time_stalled', {'mediaAdvance': 1.}),
                             ('document_changed', {'instance': '1001-0.5'}), ('not_fresh', {'ticks': 3}),
                             ('wrong_page', {'path': '/0'})):
            changed = deepcopy(after); changed.update(update)
            ok('entry_progress_rejects_' + name, not entry_progress(before, changed)['passed'])
        changed = deepcopy(after); changed['mediaDiagnostic']['decodedFrames'] = 12
        ok('entry_element_presence_and_time_alone_do_not_prove_frames', not entry_progress(before, changed)['passed'])
        changed = deepcopy(after); changed['mediaDiagnostic']['errorCode'] = 3
        ok('entry_media_error_cannot_pass_even_with_progress', not entry_progress(before, changed)['passed'])
        quality_before, quality_after = deepcopy(before), deepcopy(after)
        quality_before['mediaDiagnostic'].update(counterSource='quality', decodedFrames=None, totalFrames=12, droppedFrames=0)
        quality_after['mediaDiagnostic'].update(counterSource='quality', decodedFrames=None, totalFrames=24, droppedFrames=12)
        ok('entry_quality_all_dropped_does_not_pass', not entry_progress(quality_before, quality_after)['passed'])
        quality_after['mediaDiagnostic']['droppedFrames'] = 11
        ok('entry_quality_requires_positive_non_dropped_progress', entry_progress(quality_before, quality_after)['passed'])
        restored = deepcopy(before); restored['instance'] = '2000-0.5'
        ok('restored_path_marker_scroll_and_fresh_document_are_required', entry_restoration(before, restored, token)['passed'])
        for name, update in (('old_document', {'instance': before['instance']}), ('wrong_path', {'path': '/0'}),
                             ('marker_lost', {'entryMarker': ''}), ('scroll_lost', {'y': 0, 'rootY': 0}),
                             ('storage_unavailable', {'entryStorage': False})):
            changed = deepcopy(restored); changed.update(update)
            ok('entry_restore_rejects_' + name, not entry_restoration(before, changed, token)['passed'])
        clean = sanitize_metrics(before)
        ok('sanitizer_keeps_only_bounded_entry_marker_and_explicit_frame_source', clean['entryMarker'] == token
           and clean['entryStorage'] and clean['mediaDiagnostic']['counterSource'] == 'webkit')
        changed = deepcopy(before); changed['entryMarker'] = 'private-token-value'
        ok('sanitizer_drops_arbitrary_entry_marker', 'entryMarker' not in sanitize_metrics(changed))
        documents, seen, diagnostics = EntryDocumentReports(), {}, {}
        handler = make_fixture_handler(video, seen, diagnostics, threading.Lock(), token, documents)
        class Request(handler):
            def __init__(self, value):
                body = json.dumps(value).encode()
                self.command = 'POST'; self.path = '/metrics'
                self.headers = {'Content-Length': str(len(body))}
                self.rfile = io.BytesIO(body); self.wfile = io.BytesIO()
                self.connection = type('Connection', (), {'settimeout': lambda *_: None})()
                self.close_connection = False; self.status = None
            def send_response(self, status): self.status = status
            def send_header(self, *_): pass
            def end_headers(self): pass
        def post(value, received):
            request = Request(value)
            with patch.object(time, 'monotonic', return_value=received):
                request.do_POST()
            if request.status != 204:
                raise AssertionError('entry_host_fixture_rejected_controlled_metrics')
        post(before, 10)
        quiet_before = documents.document(before['instance'])
        pane0 = deepcopy(before); pane0.update(instance='1500-0.5', ticks=1, y=0, rootY=0)
        post(pane0, 11)
        ok('same_launch_path_keeps_distinct_main_and_pane0_documents', len(documents.records) == 2
           and seen['/launch']['instance'] == pane0['instance']
           and documents.document(before['instance'])['state']['instance'] == before['instance'])
        quiet_after = documents.document(before['instance'])
        ok('new_pane0_reports_do_not_invalidate_retired_main_silence',
           entry_document_quiet(quiet_before, quiet_after, before['instance'], 12.2)['passed'])
        post(after, 11.5); pane0['ticks'] += 1; post(pane0, 12)
        ok('continuing_main_ticks_fail_even_when_latest_path_is_pane0',
           seen['/launch']['instance'] == pane0['instance']
           and not entry_document_quiet(quiet_before, documents.document(before['instance']), before['instance'], 13.2)['passed'])
        ok('missing_original_main_evidence_fails_closed',
           not entry_document_quiet({}, {}, before['instance'], 20)['passed'])
        ok('wrong_instance_cannot_substitute_for_original_main',
           not entry_document_quiet(documents.document(pane0['instance']), documents.document(pane0['instance']), before['instance'], 20)['passed'])
        regressed = deepcopy(before); regressed['ticks'] = 2
        post(regressed, 13)
        original = documents.document(before['instance'])
        ok('regressed_sequence_does_not_roll_back_accepted_main_state', original['state']['ticks'] == after['ticks']
           and original['state']['received'] == 11.5 and original['last_received'] == 13
           and original['sequence_rejections'] == 1)
        ok('sequence_regression_cannot_manufacture_old_main_quietness',
           not entry_document_quiet(original, original, before['instance'], 20)['passed'])
        post(after, 14)
        ok('duplicate_sequence_is_retained_as_rejected_arrival',
           documents.document(before['instance'])['sequence_rejections'] == 2
           and documents.document(before['instance'])['last_received'] == 14)
        for index in range(MAX_ENTRY_REPORT_HISTORY + 5):
            pane0['ticks'] += 1; post(pane0, 15 + index)
        ok('per_document_sequence_history_is_bounded',
           len(documents.document(pane0['instance'])['recent_reports']) == MAX_ENTRY_REPORT_HISTORY)
        bounded = EntryDocumentReports(limit=2)
        for index in range(3):
            value = deepcopy(before); value.update(instance=str(3000 + index), received=index)
            bounded.record(value)
        ok('document_history_eviction_is_bounded_and_recorded', len(bounded.records) == 2
           and bounded.evicted == 1 and not bounded.document('3000'))
        remaining = bounded.document('3001')
        ok('evicted_history_cannot_pass_retirement_even_after_document_reappears',
           not entry_document_quiet(remaining, remaining, '3001', 20)['passed'])
        known = documents.instances()
        ok('known_pane0_cannot_be_mistaken_for_restored_main',
           not entry_restored_document(before, documents.snapshot()['documents'], known, 20, 21, token)['passed'])
        post(restored, 20.5)
        selected = entry_restored_document(before, documents.snapshot()['documents'], known, 20, 21, token)
        ok('one_fresh_unknown_document_with_original_state_is_selected', selected['passed']
           and selected['state']['instance'] == restored['instance']
           and selected['candidate_instances'] == [restored['instance']])
        ok('new_document_created_during_native_exit_is_eligible', selected['state']['received'] < 21)
        ok('stale_restored_document_cannot_pass',
           not entry_restored_document(before, documents.snapshot()['documents'], known, 20, 23, token)['passed'])
        ok('document_known_before_exit_is_ineligible_even_with_restored_state',
           not entry_restored_document(before, documents.snapshot()['documents'], known | {restored['instance']}, 20, 21, token)['passed'])
        ok('document_created_before_exit_boundary_is_ineligible',
           not entry_restored_document(before, documents.snapshot()['documents'], known, 20.6, 21, token)['passed'])
        second = deepcopy(restored); second['instance'] = '2001-0.5'; post(second, 20.6)
        ok('two_fresh_launch_documents_fail_uniqueness',
           not entry_restored_document(before, documents.snapshot()['documents'], known, 20, 21, token)['passed'])
        rejected = EntryDocumentReports()
        value = deepcopy(restored); value.update(received=20.5); rejected.record(value)
        value.update(ticks=1, received=20.6); rejected.record(value)
        ok('restored_main_sequence_regression_cannot_pass',
           not entry_restored_document(before, rejected.snapshot()['documents'], set(), 20, 21, token)['passed'])
        ok('instance_evidence_serializes_without_tuple_keys_or_private_text',
           'private-token-value' not in json.dumps(documents.snapshot())
           and len(json.loads(json.dumps(documents.snapshot()))['documents']) == len(documents.records))
        ok('all_real_entry_self_test_io_guards_unused', not any(forbidden.values()))
    print(json.dumps({'result': 'PASS', 'checks': len(checks), 'network_requests': forbidden['network'],
                      'device_or_subprocess_commands': forbidden['subprocess'], 'files_read_or_written': forbidden['files'],
                      'checks_passed': checks}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--serial', default='emulator-5584')
    p.add_argument('--physical-device', action='store_true', help='Explicitly allow native UI testing on a physical device')
    p.add_argument('--sequential-video', action='store_true',
                   help='Test videos one at a time with four live JS panes; does not test simultaneous four-video playback')
    p.add_argument('--entry-video', action='store_true',
                   help='Enter four-window mode from a playing Main video; verify old document retirement and restored page state plus strict single-video progress after native exit, including after four-video FAIL')
    p.add_argument('--keep-process', action='store_true',
                   help='After verified native four-window exit, preserve the same browser process for a separate single-video sentinel; abnormal cleanup may use a reported force-stop fallback')
    p.add_argument('--output-prefix', default='', help='Safe filename prefix for the result artifact')
    p.add_argument('--self-test', action='store_true', help='Run synthetic, in-memory fixture tests without ADB, files or networking')
    p.add_argument('--self-test-entry-video', action='store_true', help='Run additional in-memory entry-video tests; default --self-test retains its original 60 checks')
    args = p.parse_args()
    if args.self_test:
        self_test()
        return
    if args.self_test_entry_video:
        entry_video_self_test()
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
    entry_token = secrets.token_hex(6) if args.entry_video else None
    entry_documents = EntryDocumentReports() if args.entry_video else None
    Handler = make_fixture_handler(video_data, seen, http_diagnostics, fixture_lock, entry_token, entry_documents)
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
              'functional_checks_passed': False, 'keep_process_requested': args.keep_process,
              'pid_before': None, 'pid_after': None,
              'fixture_media': {'bytes': len(video_data), 'sha256': hashlib.sha256(video_data).hexdigest()},
              'video_mode': 'sequential' if args.sequential_video else 'simultaneous',
              'simultaneous_video_tested': False,
              'sequential_video_samples': {},
              'scope': ('Four live JS panes with sequential, one-at-a-time local 320x180 synthetic H.264 playback; '
                        'does not establish simultaneous four-video playback, high-bitrate, DRM, or performance on other devices'
                        if args.sequential_video else
                        'Local 320x180 synthetic H.264 fixture with simultaneous four-video playback; '
                        'does not establish high-bitrate, DRM, or performance on other devices')}
    result['entry_video'] = {'requested': args.entry_video, 'handoff_started': False, 'passed': False,
                             'restoration_attempted': False, 'temporary_keep_process': args.entry_video,
                             'codec_release_proven_by_this_check': False}
    entry_before_handoff = None
    def entry_state(instance=None):
        with fixture_lock:
            if instance is not None:
                return entry_documents.document(instance).get('state', {})
            return deepcopy(seen.get('/launch', {}))
    def entry_wait(predicate, message, timeout=15, instance=None):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            state = entry_state(instance)
            if state and predicate(state):
                checks.append(message)
                return state
            time.sleep(.2)
        raise AssertionError(message)
    def entry_play(stage, instance):
        before = entry_state(instance)
        click('Play pane /launch')
        deadline = time.monotonic() + 15
        sample = None
        while time.monotonic() < deadline:
            after = entry_state(instance)
            sample = entry_progress(before, after)
            if sample['passed'] and time.monotonic() - after.get('received', 0) < 2:
                result['entry_video'][stage] = sample
                checks.append(stage + ' entry video advances media time and explicit frame counter after real click')
                return after
            time.sleep(.2)
        result['entry_video'][stage] = sample
        raise AssertionError(stage + '_entry_video_time_and_frame_progress_failed')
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
        result['pid_before'] = browser_pid(adb('shell', 'ps', '-A'))
        parent_instance = seen['/launch']['instance']
        click('Open child pane')
        wait(lambda: seen.get('/popup1',{}).get('openerReady') and seen.get('/launch',{}).get('childMessage') == '/popup1', 'main popup retains live window.opener')
        if seen['/launch']['instance'] != parent_instance: raise AssertionError('main popup reloaded its opener')
        key(82); click('关闭全部弹窗')
        wait(lambda: '网页弹窗 ·' not in ''.join(n.get('text','') for n in ui().iter('node')), 'main popup closes back to parent')
        seen.pop('/popup1', None)
        if args.entry_video:
            entry_play('before_handoff', parent_instance)
            click('Mark entry state')
            entry_before_handoff = entry_wait(
                lambda state: state.get('entryMarker') == entry_token and state.get('entryStorage')
                    and max(state.get('y', 0), state.get('rootY', 0)) >= 100 and not state.get('paused', True),
                'entry page stores controlled marker and nonzero scroll while video is playing', instance=parent_instance)
            result['entry_video']['saved_state'] = entry_before_handoff
        key(82); click('全部工具'); click('四窗口浏览')
        wait(lambda: '选窗：' in ''.join(n.get('text','') for n in ui().iter('node')), 'four-window activity opened')
        if args.entry_video:
            result['entry_video']['handoff_started'] = True
            time.sleep(.5)
            with fixture_lock:
                quiet = entry_documents.document(entry_before_handoff['instance'])
            time.sleep(1.2)
            with fixture_lock:
                after = entry_documents.document(entry_before_handoff['instance'])
            quiet_result = entry_document_quiet(quiet, after, entry_before_handoff['instance'], time.monotonic())
            result['entry_video']['old_document_quiet'] = quiet_result
            if not quiet_result['passed']:
                raise AssertionError('old_entry_document_reports_after_four_window_handoff')
            checks.append('old entry video document stops JS reports after four-window handoff')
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
        result['functional_checks_passed'] = True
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
        def read_cleanup_states():
            with fixture_lock:
                return deepcopy(seen)
        with fixture_lock:
            entry_known_before_exit = entry_documents.instances() if entry_documents is not None else set()
            entry_exit_started = time.monotonic()
        release = release_four_window(adb, key, ui, read_cleanup_states,
                                      keep_process=args.keep_process or args.entry_video, expected_pid=result['pid_before'])
        result['four_window_release'] = release
        result['pid_after'] = release['pid_after']
        result['same_process_preserved'] = release['same_process_preserved']
        if release['passed']:
            checks.append('normal native exit retires four-window activity and stops owned pane JS reports')
        else:
            cleanup_errors.append('four-window normal release failed: '
                                  + release.get('normal_exit_error', 'unverified_cleanup'))
        entry_error = None
        if args.entry_video:
            entry = result['entry_video']
            if entry['handoff_started'] and entry_before_handoff is not None and release['passed']:
                entry['restoration_attempted'] = True
                entry['known_launch_instances_before_exit'] = sorted(entry_known_before_exit)
                entry['exit_started'] = entry_exit_started
                try:
                    deadline = time.monotonic() + 20
                    while time.monotonic() < deadline:
                        with fixture_lock:
                            documents = entry_documents.snapshot()['documents']
                        selection = entry_restored_document(entry_before_handoff, documents, entry_known_before_exit,
                                                            entry_exit_started, time.monotonic(), entry_token)
                        entry['restored_state'] = selection
                        if selection['passed']:
                            break
                        time.sleep(.2)
                    else:
                        raise AssertionError('restored_entry_document_not_unique_with_original_state')
                    restored_instance = selection['state']['instance']
                    checks.append('Main restores original entry path persistent marker and nonzero scroll in one new document')
                    entry_play('after_return_to_main', restored_instance)
                    with fixture_lock:
                        documents = entry_documents.snapshot()['documents']
                    final_selection = entry_restored_document(entry_before_handoff, documents, entry_known_before_exit,
                                                              entry_exit_started, time.monotonic(), entry_token)
                    entry['restored_state_after_replay'] = final_selection
                    if not final_selection['passed'] or final_selection['state']['instance'] != restored_instance:
                        raise AssertionError('restored_entry_document_changed_or_became_ambiguous_during_replay')
                    entry['passed'] = bool(entry.get('before_handoff', {}).get('passed')
                                           and entry.get('old_document_quiet', {}).get('passed')
                                           and entry['restored_state']['passed']
                                           and entry['after_return_to_main']['passed'])
                except Exception as error:
                    entry['passed'] = False
                    entry_error = 'entry_video_restoration_or_replay_failed'
                    entry['error'] = entry_error
                    entry['error_type'] = type(error).__name__
                    entry['last_state'] = entry.get('restored_state', {}).get('state', {})
            else:
                entry_error = 'entry_video_handoff_or_normal_exit_not_verified'
                entry['error'] = entry_error
            # Keep Main alive for restoration verification, then honor the
            # original final process policy. Never restart to fake recovery.
            if not args.keep_process and release['normal_exit_verified']:
                try:
                    adb('shell', 'am', 'force-stop', 'com.lantern.tvbrowser')
                    final_pid = browser_pid(adb('shell', 'ps', '-A'))
                    final_activity = activity_observation(adb('shell', 'dumpsys', 'activity', 'activities'))
                    stopped = (final_pid is None and final_activity['active_records_readable']
                               and not final_activity['multiwindow_active'])
                    entry['default_final_force_stop_verified'] = stopped
                    result['pid_after'] = final_pid
                    result['same_process_preserved'] = False
                    if not stopped:
                        cleanup_errors.append('entry video final process stop not verified')
                except Exception:
                    entry['default_final_force_stop_verified'] = False
                    cleanup_errors.append('entry video final process stop failed')
            if not entry['passed']:
                result['passed'] = False
                result['functional_checks_passed'] = False
            with fixture_lock:
                entry['document_reports'] = entry_documents.snapshot()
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
        if entry_error and primary_error is None:
            raise AssertionError(entry_error)
        if primary_error is None:
            print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__': main()
