#!/usr/bin/env python3
"""Owned framework-WebView fixture and real-UI lifecycle ladder.

The driver never installs an APK, never injects JavaScript, and never operates on
the production application. Physical targets require explicit --allow-physical.
--self-test performs in-memory tests without adb, sockets, or filesystem writes.
"""
from __future__ import annotations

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
PACKAGE = "com.lantern.codecprobe"
COMPONENT = PACKAGE + "/.ProbeActivity"
MAX_POST = 49152
EVENTS = frozenset(("loadstart", "durationchange", "loadedmetadata", "loadeddata", "canplay", "canplaythrough",
                    "play", "playing", "pause", "waiting", "stalled", "suspend", "progress", "emptied", "abort",
                    "error", "seeking", "seeked", "ended"))
ERRORS = frozenset(("", "AbortError", "NotAllowedError", "NotSupportedError", "InvalidStateError", "SecurityError",
                    "NetworkError", "TypeError", "OtherError"))
PROMISES = frozenset(("not_requested", "pending", "fulfilled", "rejected", "unavailable", "threw"))
COUNTERS = frozenset(("quality", "webkit", "none"))
NATIVE_EVENTS = frozenset(("create", "resume", "pause", "window_focus", "sample", "destroy_views", "rebuild_single",
                           "renderer_gone", "destroy"))

HTML = r'''<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Owned codec lifecycle fixture</title><style>
html,body{margin:0;background:#10202b;color:white;font:12px sans-serif}main{display:grid;grid-template-columns:repeat(__COLS__,1fr);gap:3px;padding:3px}
section{min-width:0}nav{display:grid;grid-template-columns:1fr 1fr;gap:2px}button{font:12px sans-serif;padding:5px 2px;min-height:26px}video{display:block;width:100%;height:84px;background:#000}
</style><main id=main></main><script>
(function(){'use strict';var IDS=__IDS__,VIEW=__VIEW__,PANE=__PANE__,BASE=__BASE__,LOOP=__LOOP__,streams=[],seq=0,failures=0;
var docId='';for(var z=0;z<4;z++)docId+=('0000'+Math.floor(Math.random()*65536).toString(16)).slice(-4);
var evs=['loadstart','durationchange','loadedmetadata','loadeddata','canplay','canplaythrough','play','playing','pause','waiting','stalled','suspend','progress','emptied','abort','error','seeking','seeked','ended'];
function number(v){return typeof v==='number'&&isFinite(v)&&Math.abs(v)<=1e12?v:null;}
function error(e){var n=e&&e.name;return ['AbortError','NotAllowedError','NotSupportedError','InvalidStateError','SecurityError','NetworkError','TypeError'].indexOf(n)>=0?n:'OtherError';}
function ranges(r){var a=[];try{for(var k=0;k<Math.min(r.length,8);k++)a.push([number(r.start(k)),number(r.end(k))]);}catch(e){}return a;}
function update(m){var v=m.video;if(!v)return;var t=v.currentTime,d=t-m.lastTime;if(d>0)m.advance+=d;else if(d < -1){if(LOOP&&isFinite(v.duration)){m.advance+=Math.max(0,v.duration+d);m.loopWraps++;}else m.timeResets++;}m.lastTime=t;
var q=null;try{if(v.getVideoPlaybackQuality)q=v.getVideoPlaybackQuality();}catch(e){}m.counterSource=q?'quality':(typeof v.webkitDecodedFrameCount==='number'?'webkit':'none');m.total=q?number(q.totalVideoFrames):null;m.decoded=m.counterSource==='webkit'?number(v.webkitDecodedFrameCount):null;m.dropped=q?number(q.droppedVideoFrames):(m.counterSource==='webkit'?number(v.webkitDroppedFrameCount):null);}
function snapshot(m){update(m);var v=m.video;return {id:m.id,generation:m.generation,attached:!!(v&&v.parentNode),sourceSet:!!(v&&v.hasAttribute('src')),currentTime:number(m.lastTime),advance:number(m.advance),counterSource:m.counterSource,totalFrames:m.total,decodedFrames:m.decoded,droppedFrames:m.dropped,seekingCount:m.seekingCount,loopWraps:m.loopWraps,timeResets:m.timeResets,
readyState:v?v.readyState:0,networkState:v?v.networkState:0,errorCode:v&&v.error?v.error.code:0,videoWidth:v?v.videoWidth:0,videoHeight:v?v.videoHeight:0,duration:v?number(v.duration):null,buffered:v?ranges(v.buffered):[],
paused:v?v.paused:true,muted:v?v.muted:true,ended:v?v.ended:false,seeking:v?v.seeking:false,promise:m.promise,playError:m.playError,actions:m.actions,events:m.events.slice()};}
function make(m){m.generation++;m.advance=0;m.lastTime=0;m.counterSource='none';m.total=null;m.decoded=null;m.dropped=null;m.seekingCount=0;m.loopWraps=0;m.timeResets=0;m.promise='not_requested';m.playError='';m.events=[];
var v=document.createElement('video'),g=m.generation;m.video=v;v.preload='none';v.muted=true;v.loop=LOOP;v.setAttribute('playsinline','');v.setAttribute('webkit-playsinline','');m.section.appendChild(v);
evs.forEach(function(n){v.addEventListener(n,function(){if(m.video!==v||m.generation!==g)return;if(n==='seeking')m.seekingCount++;update(m);m.events.push({event:n,atMs:number(performance.now()),mediaTime:number(v.currentTime),readyState:v.readyState,networkState:v.networkState,errorCode:v.error?v.error.code:0});if(m.events.length>24)m.events.shift();});});}
function play(m){var v=m.video;if(!v)return;update(m);var g=m.generation,attempt=++m.actions.play;m.promise='pending';m.playError='';
if(!v.hasAttribute('src'))v.src=BASE+'media.mp4?stream='+m.id+'&view='+VIEW+'&generation='+g;
try{var p=v.play();if(p&&p.then)p.then(function(){if(m.video===v&&m.generation===g&&attempt===m.actions.play)m.promise='fulfilled';},function(e){if(m.video===v&&m.generation===g&&attempt===m.actions.play){m.promise='rejected';m.playError=error(e);}});else m.promise='unavailable';}catch(e){m.promise='threw';m.playError=error(e);}}
function release(m){var v=m.video;if(!v)return;update(m);m.actions.release++;m.video=null;v.pause();v.removeAttribute('src');v.load();if(v.parentNode)v.parentNode.removeChild(v);}
IDS.forEach(function(id){var s=document.createElement('section'),nav=document.createElement('nav');s.appendChild(nav);document.getElementById('main').appendChild(s);
var m={id:id,generation:0,video:null,section:s,actions:{play:0,pause:0,release:0,fresh:0}};streams.push(m);make(m);
[['play',function(){play(m);}],['pause',function(){if(m.video){m.actions.pause++;m.video.pause();}}],['release',function(){release(m);}],['fresh',function(){if(!m.video){m.actions.fresh++;make(m);play(m);}}]].forEach(function(pair){var b=document.createElement('button');b.textContent='QA '+pair[0]+' '+(id+1);b.onclick=pair[1];nav.appendChild(b);});});
function emit(){var ready=['loading','interactive','complete'].indexOf(document.readyState)>=0?document.readyState:'other';var vis=['visible','hidden','prerender'].indexOf(document.visibilityState)>=0?document.visibilityState:'other';
var p={docId:docId,sequence:++seq,viewGeneration:VIEW,pane:PANE,atMs:number(performance.now()),ready:ready,visibility:vis,focused:document.hasFocus(),loopEnabled:LOOP,metricsFailures:failures,streams:streams.map(snapshot)};
fetch(BASE+'metrics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p),cache:'no-store'}).then(function(r){if(r.status!==204)failures++;},function(){failures++;});}
setInterval(emit,250);emit();})();</script>'''


class DriverError(Exception):
    """Only static reason enums may leave the driver."""


def numeric(value, low=0, high=1e12):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def integer(value, low=0, high=1_000_000_000):
    return type(value) is int and low <= value <= high


def enum(value, choices):
    return isinstance(value, str) and value in choices


def valid_serial(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value) is not None


def valid_prefix(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value) is not None


def ui_label_identity(label):
    native = {"QA sample": "native_sample", "QA destroy views": "native_destroy_views",
              "QA rebuild single": "native_rebuild_single"}
    if label in native:
        return {"target": native[label]}
    match = re.fullmatch(r"QA (play|pause|release|fresh) ([1-4])", label)
    if not match:
        raise DriverError("unknown_ui_action")
    return {"target": "media_" + match[1], "stream": int(match[2]) - 1}


def ui_target_matches(tree, label):
    identity = ui_label_identity(label)
    nodes = [node for node in tree.iter("node") if node.get("enabled") == "true" and node.get("package") == PACKAGE]
    matches = [node for node in nodes if node.get("text") == label]
    diagnostic = dict(identity, exact_matches=min(len(matches), 1000),
                      uppercase_matches=min(sum(node.get("text") == label.upper() for node in nodes), 1000))
    return matches, diagnostic


def adb_operation(args):
    """Static operation labels only: never return command arguments or output."""
    if args == ("get-state",): return "device_state"
    if args[:3] == ("shell", "getprop", "ro.kernel.qemu"): return "qemu_property"
    if args[:3] == ("shell", "dumpsys", "package"): return "qa_package_metadata"
    if args[:4] == ("shell", "dumpsys", "activity", "activities"): return "foreground_check"
    if args[:3] == ("shell", "uiautomator", "dump"): return "ui_dump"
    if args[:2] == ("shell", "cat"): return "ui_dump_read"
    if args[:3] == ("shell", "input", "tap"): return "ui_tap"
    if args[:3] == ("shell", "am", "force-stop"): return "qa_force_stop"
    if args[:3] == ("shell", "am", "start"): return "qa_launch"
    if args[:2] == ("shell", "pidof"): return "qa_pid_check"
    if args[:3] == ("shell", "rm", "-f"): return "owned_dump_remove"
    if args[:4] == ("shell", "test", "!", "-e"): return "owned_dump_absence_check"
    if args[:3] == ("shell", "pm", "path"): return "qa_package_path"
    if args[:1] == ("uninstall",): return "qa_uninstall"
    if args[:2] == ("reverse", "--no-rebind"): return "owned_reverse_create"
    if args[:2] == ("reverse", "--remove"): return "owned_reverse_remove"
    if args[:2] == ("reverse", "--list"): return "owned_reverse_list"
    return "unknown_operation"


def adb_failure_kind(output):
    value = output.lower() if isinstance(output, str) else ""
    if "could not get idle state" in value: return "uiautomator_not_idle"
    if "null root node" in value or "root window is null" in value: return "uiautomator_root_unavailable"
    if "device offline" in value: return "device_offline"
    if "unauthorized" in value: return "device_unauthorized"
    if "no devices/emulators found" in value or ("device" in value and "not found" in value): return "device_not_found"
    if "protocol fault" in value: return "transport_protocol_fault"
    if "error: closed" in value: return "transport_closed"
    return "command_failed_other"


def media_summary(phases, complete):
    failures = [{"phase": phase["name"], "streams": [check["stream"] for check in phase.get("checks", [])
                                                    if check["result"] == "FAIL"]}
                for phase in phases if phase["result"] == "FAIL"]
    return {"media_result": "FAIL" if failures else "PASS" if complete else "INCOMPLETE", "media_failures": failures}


def sanitize_metrics(raw):
    if not isinstance(raw, dict) or not isinstance(raw.get("docId"), str) or not re.fullmatch(r"[0-9a-f]{16}", raw["docId"]):
        return None
    if (not integer(raw.get("sequence"), 1) or not integer(raw.get("viewGeneration"), 1, 100)
            or not integer(raw.get("pane"), -1, 3) or not numeric(raw.get("atMs"))
            or not integer(raw.get("metricsFailures")) or type(raw.get("focused")) is not bool
            or type(raw.get("loopEnabled")) is not bool
            or raw.get("ready") not in ("loading", "interactive", "complete", "other")
            or raw.get("visibility") not in ("visible", "hidden", "prerender", "other")):
        return None
    streams = raw.get("streams")
    expected = [0, 1, 2, 3] if raw["pane"] == -1 else [raw["pane"]]
    if not isinstance(streams, list) or len(streams) != len(expected):
        return None
    result = {key: raw[key] for key in ("docId", "sequence", "viewGeneration", "pane", "atMs", "ready",
                                        "visibility", "focused", "loopEnabled", "metricsFailures")}
    result["streams"] = []
    for index, item in enumerate(streams):
        if not isinstance(item, dict) or item.get("id") != expected[index] or type(item.get("id")) is not int:
            return None
        if not integer(item.get("generation"), 1, 100):
            return None
        for key in ("attached", "sourceSet", "paused", "muted", "ended", "seeking"):
            if type(item.get(key)) is not bool:
                return None
        for key in ("currentTime", "advance"):
            if not numeric(item.get(key)):
                return None
        if any(not integer(item.get(key)) for key in ("seekingCount", "loopWraps", "timeResets")):
            return None
        for key, maximum in (("readyState", 4), ("networkState", 3), ("errorCode", 4),
                              ("videoWidth", 16384), ("videoHeight", 16384)):
            if not integer(item.get(key), 0, maximum):
                return None
        for key in ("totalFrames", "decodedFrames", "droppedFrames", "duration"):
            if item.get(key) is not None and not numeric(item.get(key)):
                return None
        if not enum(item.get("counterSource"), COUNTERS):
            return None
        if item["counterSource"] == "quality" and (item.get("decodedFrames") is not None
                or item.get("totalFrames") is None or item.get("droppedFrames") is None):
            return None
        if item["counterSource"] == "webkit" and (item.get("totalFrames") is not None or item.get("decodedFrames") is None):
            return None
        if item["counterSource"] == "none" and any(item.get(key) is not None for key in ("totalFrames", "decodedFrames", "droppedFrames")):
            return None
        if not enum(item.get("promise"), PROMISES) or not enum(item.get("playError"), ERRORS):
            return None
        actions = item.get("actions")
        if not isinstance(actions, dict) or any(not integer(actions.get(key)) for key in ("play", "pause", "release", "fresh")):
            return None
        clean = {key: item[key] for key in ("id", "generation", "attached", "sourceSet", "paused", "muted",
                   "ended", "seeking", "currentTime", "advance", "readyState", "networkState", "errorCode",
                   "videoWidth", "videoHeight", "counterSource", "totalFrames", "decodedFrames", "droppedFrames", "duration", "promise", "playError",
                   "seekingCount", "loopWraps", "timeResets")}
        clean["actions"] = {key: actions[key] for key in ("play", "pause", "release", "fresh")}
        clean["buffered"] = []
        ranges = item.get("buffered")
        if isinstance(ranges, list):
            clean["buffered"] = [list(pair) for pair in ranges[:8] if isinstance(pair, list) and len(pair) == 2
                                 and all(numeric(v) for v in pair) and pair[0] <= pair[1]]
        clean["events"] = []
        events = item.get("events")
        if isinstance(events, list):
            for event in events[-24:]:
                if not isinstance(event, dict) or not enum(event.get("event"), EVENTS):
                    continue
                if all(numeric(event.get(k)) for k in ("atMs", "mediaTime", "readyState", "networkState", "errorCode")):
                    clean["events"].append({key: event[key] for key in ("event", "atMs", "mediaTime", "readyState", "networkState", "errorCode")})
        result["streams"].append(clean)
    return result


def sanitize_native(raw):
    if not isinstance(raw, dict) or not enum(raw.get("event"), NATIVE_EVENTS) or raw.get("mode") not in ("multi", "single"):
        return None
    if any(not integer(raw.get(key), 0, 1_000_000_000_000) for key in ("sequence", "elapsedMs", "pid", "generation", "webViewCount", "postFailures")):
        return None
    if raw["webViewCount"] > 4 or raw["generation"] > 100:
        return None
    if any(type(raw.get(key)) is not bool for key in ("resumed", "focused", "destroyed", "rendererGone")):
        return None
    vis, attached = raw.get("visibility"), raw.get("attached")
    if (not isinstance(vis, list) or not isinstance(attached, list) or len(vis) != raw["webViewCount"]
            or len(attached) != raw["webViewCount"] or any(type(v) is not int or v not in (0, 4, 8) for v in vis)
            or any(type(v) is not bool for v in attached)):
        return None
    return {key: deepcopy(raw[key]) for key in ("event", "mode", "sequence", "elapsedMs", "pid", "generation",
             "webViewCount", "postFailures", "resumed", "focused", "destroyed", "rendererGone", "visibility", "attached")}


def media_response(method, range_header, if_range, data):
    """Single byte range; invalid/multiple ranges receive 416; HEAD ignores Range."""
    size = len(data)
    status, first, last, kind = 200, None, None, "absent"
    body = data
    headers = {"Content-Type": "video/mp4", "Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    if range_header is not None:
        if method == "HEAD":
            kind = "ignored_head"
        elif if_range:
            kind = "ignored_if_range"
        elif not isinstance(range_header, str) or len(range_header) > 128:
            status, body, kind = 416, b"", "invalid"
        else:
            match = re.fullmatch(r"bytes=([0-9]{0,16})-([0-9]{0,16})", range_header.strip())
            if not match or not (match[1] or match[2]):
                status, body, kind = 416, b"", "invalid"
            else:
                if match[1]:
                    first = int(match[1]); last = int(match[2]) if match[2] else size - 1
                    valid = first <= last and first < size
                    kind = "closed" if match[2] else "open"
                else:
                    suffix = int(match[2]); first = max(0, size - suffix); last = size - 1
                    valid = suffix > 0 and size > 0
                    kind = "suffix"
                if not valid:
                    status, body, first, last, kind = 416, b"", None, None, "unsatisfiable"
                else:
                    last = min(last, size - 1); status = 206; body = data[first:last + 1]
                    headers["Content-Range"] = "bytes %d-%d/%d" % (first, last, size)
    if status == 416:
        headers["Content-Range"] = "bytes */" + str(size)
    headers["Content-Length"] = str(len(body))
    return {"status": status, "headers": headers, "body": b"" if method == "HEAD" else body,
            "range_kind": kind, "range_start": first, "range_end": last}


def write_counted(writer, body, record):
    """Count only successful write returns; never equate planned length to delivery."""
    record["bytes_written"] = 0
    record["completed"] = False
    record["disconnected"] = False
    try:
        view = memoryview(body)
        while record["bytes_written"] < len(view):
            start = record["bytes_written"]
            chunk = view[start:start + 16384]
            # A socket's send() reports the accepted byte count. SocketWriter.write()
            # uses sendall(), whose partial delivery cannot be counted on an error.
            count = writer.send(chunk) if hasattr(writer, "send") else writer.write(chunk)
            if type(count) is not int or count <= 0 or count > len(chunk):
                raise OSError("write")
            record["bytes_written"] += count
        if hasattr(writer, "flush"):
            writer.flush()
        record["completed"] = True
    except (OSError, ValueError):
        record["disconnected"] = True


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.start = time.monotonic()
        self.metrics, self.native, self.http = [], [], []
        self.latest = {}
        self.counts = {"metrics_accepted": 0, "metrics_rejected": 0, "native_accepted": 0,
                       "native_rejected": 0, "history_dropped": 0, "http_records_dropped": 0}

    def stamp(self):
        return round(time.monotonic() - self.start, 4)

    def post(self, kind, raw):
        clean = sanitize_metrics(raw) if kind == "metrics" else sanitize_native(raw)
        with self.lock:
            if clean is None:
                self.counts[kind + "_rejected"] += 1
                return False
            clean["received_s"] = self.stamp()
            if kind == "metrics":
                key = (clean["viewGeneration"], clean["pane"], clean["docId"])
                previous = self.latest.get(key)
                if previous and clean["sequence"] <= previous["sequence"]:
                    self.counts["metrics_rejected"] += 1
                    return False
                self.latest[key] = clean
                self.metrics.append(clean)
                if len(self.latest) > 12:
                    oldest = min(self.latest, key=lambda item: self.latest[item]["received_s"])
                    self.latest.pop(oldest)
                if len(self.metrics) > 6000:
                    self.metrics.pop(0); self.counts["history_dropped"] += 1
            else:
                self.native.append(clean)
                if len(self.native) > 256:
                    self.native.pop(0); self.counts["history_dropped"] += 1
            self.counts[kind + "_accepted"] += 1
        return True

    def add_http(self, value):
        with self.lock:
            if len(self.http) < 256:
                self.http.append(value)
            else:
                self.counts["http_records_dropped"] += 1

    def documents(self, generation, panes):
        with self.lock:
            now = self.stamp()
            result = {}
            for pane in panes:
                values = [v for v in self.latest.values() if v["viewGeneration"] == generation and v["pane"] == pane]
                if not values:
                    raise DriverError("metrics_not_ready")
                value = max(values, key=lambda item: item["received_s"])
                if now - value["received_s"] > 2.5:
                    raise DriverError("metrics_stale")
                result[pane] = deepcopy(value)
            return result

    def export(self):
        with self.lock:
            return deepcopy({"metrics": self.metrics, "native": self.native, "http": self.http, "counts": self.counts})


def make_handler(base, video, store, loop_enabled=True):
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def route(self):
            if len(self.path) > 256:
                return None
            try:
                value = urllib.parse.urlsplit(self.path)
                if value.scheme or value.netloc or value.fragment or not value.path.startswith(base):
                    return None
                query = urllib.parse.parse_qs(value.query, strict_parsing=True, max_num_fields=4)
                return value.path[len(base):], query
            except ValueError:
                return None

        def send(self, status, body=b"", headers=None):
            try:
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
            except (OSError, ValueError):
                pass

        def do_POST(self):
            route = self.route()
            length = self.headers.get("Content-Length", "")
            if (not route or route[0] not in ("metrics", "native") or route[1] or not length.isdigit()
                    or not 1 <= int(length) <= MAX_POST or self.headers.get("Transfer-Encoding")):
                self.close_connection = True; self.send(400); return
            self.connection.settimeout(3)
            try:
                body = self.rfile.read(int(length))
                raw = json.loads(body.decode("utf-8")) if len(body) == int(length) else None
            except (OSError, ValueError, UnicodeError):
                raw = None
            self.send(204 if store.post(route[0], raw) else 400)

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            route = self.route()
            if not route:
                self.send(404); return
            path, query = route
            if path == "media.mp4":
                if set(query) != {"stream", "view", "generation"} or any(len(v) != 1 for v in query.values()):
                    self.send(404); return
                if (not re.fullmatch(r"[0-3]", query["stream"][0])
                        or any(not re.fullmatch(r"[1-9][0-9]?", query[k][0]) for k in ("view", "generation"))):
                    self.send(404); return
                response = media_response(self.command, self.headers.get("Range"), self.headers.get("If-Range") is not None, video)
                record = {"at_s": store.stamp(), "stream": int(query["stream"][0]), "viewGeneration": int(query["view"][0]),
                          "mediaGeneration": int(query["generation"][0]), "method": self.command,
                          "status": response["status"], "range_kind": response["range_kind"],
                          "range_start": response["range_start"], "range_end": response["range_end"],
                          "planned_bytes": len(response["body"]), "bytes_written": 0, "completed": False, "disconnected": False}
                self.connection.settimeout(5)
                try:
                    self.send_response(response["status"])
                    for key, value in response["headers"].items():
                        self.send_header(key, value)
                    self.end_headers()
                    self.wfile.flush()
                    write_counted(self.connection, response["body"], record)
                except (OSError, ValueError):
                    record["disconnected"] = True
                finally:
                    record["end_s"] = store.stamp(); store.add_http(record)
                return
            if (path != "single" and not re.fullmatch(r"pane/[0-3]", path)) or set(query) != {"view"}:
                self.send(404); return
            values = query["view"]
            if len(values) != 1 or not re.fullmatch(r"[1-9][0-9]?", values[0]):
                self.send(404); return
            pane = -1 if path == "single" else int(path[-1])
            ids = [0, 1, 2, 3] if pane == -1 else [pane]
            body = (HTML.replace("__IDS__", json.dumps(ids)).replace("__VIEW__", values[0]).replace("__PANE__", str(pane))
                    .replace("__BASE__", json.dumps(base)).replace("__COLS__", "2" if pane == -1 else "1")
                    .replace("__LOOP__", "true" if loop_enabled else "false")).encode("utf-8")
            self.send(200, body, {"Content-Type": "text/html; charset=utf-8", "Content-Security-Policy":
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; media-src 'self'"})
    return Handler


class OwnedServer(http.server.ThreadingHTTPServer):
    daemon_threads = False
    block_on_close = True
    allow_reuse_address = False

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address

    def handle_error(self, *_):
        pass  # Never emit request targets, addresses, or arbitrary exceptions.


def progress_assertion(start, end, ids, minimum=1.2):
    checks = []
    for stream in ids:
        a, b = start[stream], end[stream]
        same = a["docId"] == b["docId"] and a["generation"] == b["generation"]
        advance = round(b["advance"] - a["advance"], 4)
        def delta(key):
            return b[key] - a[key] if numeric(a[key]) and numeric(b[key]) else None
        decoded, total, dropped = (delta(key) for key in ("decodedFrames", "totalFrames", "droppedFrames"))
        non_dropped = total - dropped if total is not None and dropped is not None else None
        source = b["counterSource"]
        reasons = []
        if not same: reasons.append("stream_identity_changed")
        if b["errorCode"] or b["playError"]: reasons.append("media_error")
        if not b["attached"] or not b["sourceSet"]: reasons.append("media_absent")
        if b["paused"]: reasons.append("media_paused")
        if b["readyState"] < 2: reasons.append("media_not_ready")
        if advance < minimum: reasons.append("insufficient_media_advance")
        if a["counterSource"] != source: reasons.append("frame_counter_source_changed")
        if source == "quality":
            if non_dropped is None: reasons.append("quality_counter_unavailable")
            elif total < 0 or dropped < 0 or non_dropped <= 0: reasons.append("no_non_dropped_frame_progress")
        elif source == "webkit":
            if decoded is None: reasons.append("webkit_decoded_counter_unavailable")
            elif decoded < 1: reasons.append("no_webkit_decoded_frame_progress")
        else:
            reasons.append("frame_counter_unavailable")
        if b["promise"] not in ("fulfilled", "unavailable"): reasons.append("play_promise_unsettled")
        if b["visibility"] != "visible": reasons.append("document_hidden")
        if not b.get("loopEnabled", True) and (b["seekingCount"] or b["loopWraps"] or b["timeResets"]):
            reasons.append("no_loop_first_seek_boundary_exceeded")
        checks.append({"stream": stream, "result": "FAIL" if reasons else "PASS", "reasons": reasons,
                       "advance_delta": advance, "counter_source": source, "decoded_delta": decoded,
                       "total_delta": total, "dropped_delta": dropped, "non_dropped_delta": non_dropped,
                       "start": a, "end": b})
    return checks


class Device:
    def __init__(self, args):
        self.args = args
        self.adb = ROOT / ".toolchain" / "sdk" / "platform-tools" / "adb.exe"
        self.dump = "/sdcard/codecqa-" + secrets.token_hex(6) + ".xml"
        self.dump_owned = False
        self.ui_failures = []
        self.command_failures = []
        self.active_ui_target = None

    def command_failure(self, args, kind, return_code=None):
        if len(self.command_failures) < 16:
            item = {"operation": adb_operation(args), "kind": kind,
                    "return_code": return_code if integer(return_code, -2147483648, 2147483647) else None}
            if self.active_ui_target:
                item.update(self.active_ui_target)
            self.command_failures.append(item)

    def command(self, *args, timeout=25, allow_failure=False):
        try:
            result = subprocess.run([str(self.adb), "-s", self.args.serial, *args], cwd=ROOT, timeout=timeout,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            self.command_failure(args, "timeout")
            raise DriverError("adb_timeout") from None
        except OSError:
            self.command_failure(args, "unavailable")
            raise DriverError("adb_unavailable") from None
        if result.returncode and not allow_failure:
            self.command_failure(args, adb_failure_kind(result.stdout), result.returncode)
            raise DriverError("adb_command_failed")
        return result.returncode, result.stdout

    def preflight(self):
        if self.command("get-state")[1].strip() != "device":
            raise DriverError("device_not_ready")
        qemu = self.command("shell", "getprop", "ro.kernel.qemu")[1].strip()
        emulator = re.fullmatch(r"emulator-[0-9]{2,5}", self.args.serial) is not None and qemu == "1"
        if not emulator and not self.args.allow_physical:
            raise DriverError("physical_target_not_authorized")
        text = self.command("shell", "dumpsys", "package", PACKAGE)[1]
        if not re.search(r"\bversionName=1\.1-qa(?:\s|$)", text) or not re.search(r"\bversionCode=2(?:\s|$)", text):
            raise DriverError("installed_probe_version_mismatch")
        return "emulator" if emulator else "physical"

    def foreground(self):
        value = self.command("shell", "dumpsys", "activity", "activities")[1]
        lines = [line for line in value.splitlines() if "mResumedActivity" in line or "topResumedActivity" in line]
        if not lines or not any(re.search(r"\bcom\.lantern\.codecprobe/(?:\.ProbeActivity|com\.lantern\.codecprobe\.ProbeActivity)\b", line) for line in lines):
            raise DriverError("qa_not_foreground")

    def tap(self, label):
        self.active_ui_target = ui_label_identity(label)
        try:
            self._tap_label(label)
        finally:
            self.active_ui_target = None

    def _tap_label(self, label):
        self.foreground()
        self.dump_owned = True
        self.command("shell", "uiautomator", "dump", "--compressed", self.dump)
        value = self.command("shell", "cat", self.dump)[1]
        if len(value) > 1_000_000:
            raise DriverError("ui_dump_too_large")
        try:
            tree = ET.fromstring(value[value.index("<?xml"):])
        except (ValueError, ET.ParseError):
            raise DriverError("ui_dump_invalid") from None
        matches, diagnostic = ui_target_matches(tree, label)
        if len(matches) != 1:
            if len(self.ui_failures) < 8:
                self.ui_failures.append(diagnostic)
            raise DriverError("ui_target_not_unique")
        match = re.fullmatch(r"\[([0-9]{1,5}),([0-9]{1,5})\]\[([0-9]{1,5}),([0-9]{1,5})\]", matches[0].get("bounds", ""))
        if not match:
            raise DriverError("ui_bounds_invalid")
        left, top, right, bottom = map(int, match.groups())
        if not (0 <= left < right <= 16384 and 0 <= top < bottom <= 16384):
            raise DriverError("ui_bounds_invalid")
        self.foreground()
        self.command("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))


class Ladder:
    def __init__(self, args, device, store):
        self.args, self.device, self.store = args, device, store
        self.generation = 1
        self.panes = [-1] if args.mode == "single" else [0, 1, 2, 3]
        self.phases = []
        self.pid = None

    def streams(self):
        docs = self.store.documents(self.generation, self.panes)
        result = {}
        for doc in docs.values():
            for item in doc["streams"]:
                result[item["id"]] = dict(item, docId=doc["docId"], sequence=doc["sequence"], visibility=doc["visibility"],
                                          focused=doc["focused"], loopEnabled=doc["loopEnabled"], received_s=doc["received_s"])
                if doc["loopEnabled"] != (not self.args.no_loop):
                    raise DriverError("fixture_loop_mode_mismatch")
        return result

    def wait(self, predicate, timeout=15):
        deadline = time.monotonic() + timeout
        last = "observation_timeout"
        while time.monotonic() < deadline:
            try:
                result = predicate()
                if result:
                    return result
            except DriverError as exc:
                if str(exc) not in ("metrics_not_ready", "metrics_stale"):
                    raise
                last = str(exc)
            time.sleep(.15)
        raise DriverError(last)

    def sample_native(self, count):
        with self.store.lock:
            before = max((n["sequence"] for n in self.store.native), default=0)
        self.device.tap("QA sample")
        def get():
            with self.store.lock:
                values = [deepcopy(n) for n in self.store.native if n["event"] == "sample" and n["sequence"] > before
                          and n["generation"] == self.generation and n["webViewCount"] == count]
            return values[-1] if values else None
        value = self.wait(get)
        if self.pid is None:
            self.pid = value["pid"]
        elif value["pid"] != self.pid:
            raise DriverError("qa_process_identity_changed")
        if value["rendererGone"] or value["destroyed"] or not value["resumed"] or not value["focused"]:
            raise DriverError("native_lifecycle_inactive")
        if any(v != 0 for v in value["visibility"]) or not all(value["attached"]):
            raise DriverError("native_view_not_visible")
        return value

    def action(self, action, stream):
        old = self.streams()[stream]
        count = old["actions"][action]
        self.device.tap("QA " + action + " " + str(stream + 1))
        self.wait(lambda: self.streams()[stream]["actions"][action] > count)

    def observe(self, name, ids):
        time.sleep(.75)
        self.device.foreground()
        start_s, start = self.store.stamp(), self.streams()
        seen_errors = set()
        deadline = time.monotonic() + self.args.observe_seconds
        while time.monotonic() < deadline:
            current = self.streams()
            for stream in ids:
                if current[stream]["errorCode"] or current[stream]["playError"]:
                    seen_errors.add(stream)
            time.sleep(.25)
        end = self.streams()
        checks = progress_assertion(start, end, ids)
        for check in checks:
            if check["stream"] in seen_errors and "media_error" not in check["reasons"]:
                check["reasons"].append("media_error_during_phase"); check["result"] = "FAIL"
        native = self.sample_native(1 if self.panes in ([-1], [0]) else 4)
        self.phases.append({"name": name, "start_s": start_s, "end_s": self.store.stamp(),
                            "result": "PASS" if all(c["result"] == "PASS" for c in checks) else "FAIL",
                            "checks": checks, "native": native})

    def paused(self, name, ids):
        time.sleep(.7)
        start_s, start = self.store.stamp(), self.streams()
        time.sleep(1.2)
        end = self.streams(); checks = []
        for stream in ids:
            a, b = start[stream], end[stream]
            passed = (a["docId"] == b["docId"] and a["generation"] == b["generation"] and b["paused"]
                      and b["attached"] and 0 <= b["advance"] - a["advance"] <= .15)
            checks.append({"stream": stream, "result": "PASS" if passed else "FAIL", "start": a, "end": b})
        self.phases.append({"name": name, "start_s": start_s, "end_s": self.store.stamp(),
                            "result": "PASS" if all(c["result"] == "PASS" for c in checks) else "FAIL", "checks": checks,
                            "native": self.sample_native(1 if self.panes == [-1] else 4)})

    def run(self):
        self.wait(lambda: len(self.streams()) == 4, timeout=25)
        self.sample_native(1 if self.panes == [-1] else 4)
        for stream, name in ((0, "one_stream"), (1, "two_streams"), (2, "three_streams"), (3, "four_concurrent_streams")):
            self.action("play", stream)
            self.observe(name, list(range(stream + 1)))
        for stream in range(4): self.action("pause", stream)
        self.paused("pause_all", list(range(4)))
        self.action("play", 0); self.observe("single_after_pause", [0]); self.action("pause", 0)
        for stream in range(4): self.action("release", stream)
        released = self.wait(lambda: self.streams() if all(not v["attached"] and not v["sourceSet"]
                               and v["actions"]["release"] >= 1 for v in self.streams().values()) else None)
        self.phases.append({"name": "all_elements_released", "start_s": self.store.stamp(), "end_s": self.store.stamp(),
                            "result": "PASS", "streams": list(released.values()),
                            "native": self.sample_native(1 if self.panes == [-1] else 4)})
        self.action("fresh", 0); self.observe("fresh_element_same_webview", [0])
        if any(self.streams()[stream]["attached"] for stream in (1, 2, 3)):
            raise DriverError("released_stream_reappeared")
        self.device.tap("QA destroy views")
        self.wait(lambda: self.native_event("destroy_views", 0))
        self.phases.append({"name": "all_webviews_destroyed", "start_s": self.store.stamp(), "end_s": self.store.stamp(),
                            "result": "PASS", "native": self.sample_native(0)})
        self.device.tap("QA rebuild single")
        self.generation += 1; self.panes = [0]
        self.wait(lambda: self.native_event("rebuild_single", 1))
        self.wait(lambda: self.streams().get(0), timeout=25)
        self.sample_native(1)
        self.action("play", 0); self.observe("fresh_single_webview", [0])
        return "PASS" if all(p["result"] == "PASS" for p in self.phases) else "FAIL"

    def native_event(self, event, count):
        with self.store.lock:
            return any(n["event"] == event and n["generation"] == self.generation and n["webViewCount"] == count
                       for n in self.store.native)


def self_test():
    checks = 0
    def check(value):
        nonlocal checks
        if not value: raise AssertionError("host_self_test_failed")
        checks += 1
    for good in ("emulator-5584", "192.168.1.5:5555", "ABC123"):
        check(valid_serial(good))
    for bad in ("", "-s", "127.0.0.1;echo", "a b", "x\n", "$(echo)"):
        check(not valid_serial(bad))
    check(valid_prefix("physical-r1-")); check(not valid_prefix("../escape"))
    data = b"0123456789"
    for value, status, body in ((None, 200, data), ("bytes=0-3", 206, b"0123"), ("bytes=6-", 206, b"6789"),
                                 ("bytes=-3", 206, b"789"), ("bytes=2-99", 206, b"23456789"),
                                 ("bytes=10-", 416, b""), ("bytes=3-2", 416, b""), ("bytes=-0", 416, b""),
                                 ("bytes=0-1,3-4", 416, b""), ("bad", 416, b"")):
        response = media_response("GET", value, False, data)
        check(response["status"] == status and response["body"] == body)
        check(int(response["headers"]["Content-Length"]) == len(body))
    check(media_response("HEAD", "bytes=0-1", False, data)["body"] == b"")
    check(media_response("HEAD", "bytes=0-1", False, data)["headers"]["Content-Length"] == "10")
    check(media_response("GET", "bytes=0-1", True, data)["status"] == 200)
    record = {}; target = io.BytesIO(); write_counted(target, data, record)
    check(record == {"bytes_written": 10, "completed": True, "disconnected": False} and target.getvalue() == data)
    class Partial:
        def __init__(self): self.calls = 0
        def write(self, value):
            self.calls += 1
            if self.calls == 1: return 3
            raise BrokenPipeError()
        def flush(self): pass
    record = {}; write_counted(Partial(), data, record)
    check(record == {"bytes_written": 3, "completed": False, "disconnected": True})
    raw_stream = {"id": 0, "generation": 1, "attached": True, "sourceSet": True, "paused": False, "muted": True,
                  "ended": False, "seeking": False, "currentTime": 1., "advance": 1., "readyState": 4, "networkState": 1,
                  "errorCode": 0, "videoWidth": 320, "videoHeight": 180, "counterSource": "webkit", "totalFrames": None, "decodedFrames": 30, "droppedFrames": 0,
                  "seekingCount": 0, "loopWraps": 0, "timeResets": 0,
                  "duration": 8., "promise": "fulfilled", "playError": "", "actions": {"play": 1, "pause": 0, "release": 0, "fresh": 0},
                  "buffered": [[0, 8]], "events": [], "secret": "must_not_survive"}
    raw = {"docId": "a" * 16, "sequence": 1, "viewGeneration": 1, "pane": 0, "atMs": 500,
           "ready": "complete", "visibility": "visible", "focused": True, "loopEnabled": True, "metricsFailures": 0,
           "streams": [raw_stream], "secret": "must_not_survive"}
    clean = sanitize_metrics(raw); check(clean is not None and "must_not_survive" not in json.dumps(clean))
    for key, value in (("docId", "secret-url"), ("sequence", True), ("pane", 4), ("visibility", "private")):
        changed = deepcopy(raw); changed[key] = value; check(sanitize_metrics(changed) is None)
    changed = deepcopy(raw); changed["streams"][0]["advance"] = float("nan"); check(sanitize_metrics(changed) is None)
    changed = deepcopy(raw); changed["streams"][0]["promise"] = "arbitrary"; check(sanitize_metrics(changed) is None)
    changed = deepcopy(raw); changed["streams"][0]["promise"] = []; check(sanitize_metrics(changed) is None)
    changed = deepcopy(raw); changed["streams"][0]["playError"] = {}; check(sanitize_metrics(changed) is None)
    native = {"event": "sample", "mode": "multi", "sequence": 1, "elapsedMs": 1000, "pid": 123,
              "generation": 1, "webViewCount": 1, "postFailures": 0, "resumed": True, "focused": True,
              "destroyed": False, "rendererGone": False, "visibility": [0], "attached": [True], "secret": "must_not_survive"}
    check("secret" not in sanitize_native(native))
    native["webViewCount"] = 4; check(sanitize_native(native) is None)
    native["event"] = []; check(sanitize_native(native) is None)
    store = Store(); check(store.post("metrics", raw)); check(not store.post("metrics", raw))
    check(store.documents(1, [0])[0]["sequence"] == 1)
    first = dict(clean["streams"][0], docId="a" * 16, visibility="visible")
    last = dict(first, advance=3., decodedFrames=90)
    check(progress_assertion({0: first}, {0: last}, [0])[0]["result"] == "PASS")
    check(progress_assertion({0: first}, {0: dict(last, errorCode=3)}, [0])[0]["result"] == "FAIL")
    check(progress_assertion({0: first}, {0: dict(last, advance=1.)}, [0])[0]["result"] == "FAIL")
    check(progress_assertion({0: first}, {0: dict(last, decodedFrames=None)}, [0])[0]["result"] == "FAIL")
    quality_a = dict(first, counterSource="quality", totalFrames=30, decodedFrames=None, droppedFrames=0)
    quality_b = dict(last, counterSource="quality", totalFrames=90, decodedFrames=None, droppedFrames=60)
    check(progress_assertion({0: quality_a}, {0: quality_b}, [0])[0]["result"] == "FAIL")
    check(progress_assertion({0: quality_a}, {0: dict(quality_b, droppedFrames=59)}, [0])[0]["result"] == "PASS")
    check(sanitize_metrics(dict(raw, streams=[dict(raw_stream, counterSource="quality", totalFrames=30)])) is None)
    check(progress_assertion({0: first}, {0: dict(last, loopEnabled=False, seekingCount=1)}, [0])[0]["result"] == "FAIL")
    tree = ET.fromstring('<hierarchy><node text="QA SAMPLE" enabled="true" package="com.lantern.codecprobe"/><node text="sensitive private text" enabled="true" package="another.app"/></hierarchy>')
    matches, diagnostic = ui_target_matches(tree, "QA sample")
    check(not matches and diagnostic == {"target": "native_sample", "exact_matches": 0, "uppercase_matches": 1})
    check("sensitive" not in json.dumps(diagnostic) and "QA SAMPLE" not in json.dumps(diagnostic))
    tree = ET.fromstring('<hierarchy><node text="QA sample" enabled="true" package="com.lantern.codecprobe"/></hierarchy>')
    matches, diagnostic = ui_target_matches(tree, "QA sample")
    check(len(matches) == 1 and diagnostic["exact_matches"] == 1 and diagnostic["uppercase_matches"] == 0)
    check(ui_label_identity("QA play 4") == {"target": "media_play", "stream": 3})
    check(adb_operation(("shell", "uiautomator", "dump", "--compressed", "/sdcard/private.xml")) == "ui_dump")
    check(adb_operation(("shell", "cat", "/sdcard/private.xml")) == "ui_dump_read")
    check(adb_failure_kind("ERROR: could not get idle state. private-output") == "uiautomator_not_idle")
    check(adb_failure_kind("error: device offline private-output") == "device_offline")
    check(adb_failure_kind("private arbitrary exception") == "command_failed_other")
    device = Device(argparse.Namespace(serial="emulator-5584"))
    device.active_ui_target = ui_label_identity("QA fresh 1")
    device.command_failure(("shell", "uiautomator", "dump", "private-path"), "uiautomator_not_idle", 1)
    check(device.command_failures == [{"operation": "ui_dump", "kind": "uiautomator_not_idle", "return_code": 1,
                                       "target": "media_fresh", "stream": 0}])
    check("private" not in json.dumps(device.command_failures))
    failed_phases = [{"name": "four_concurrent_streams", "result": "FAIL", "checks": [{"stream": 2, "result": "FAIL"}]}]
    check(media_summary(failed_phases, False)["media_result"] == "FAIL")
    check(media_summary([], False)["media_result"] == "INCOMPLETE")
    check(media_summary([], True)["media_result"] == "PASS")
    check("evaluateJavascript" not in HTML and "addJavascriptInterface" not in HTML)
    print(json.dumps({"result": "PASS", "self_test_checks": checks, "adb_executed": False, "sockets_opened": False,
                      "filesystem_writes": False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--serial")
    parser.add_argument("--allow-physical", action="store_true")
    parser.add_argument("--media", type=Path)
    parser.add_argument("--mode", choices=("multi", "single"), default="multi")
    parser.add_argument("--no-loop", action="store_true", help="Disable looping for long-fixture first-seek comparisons")
    parser.add_argument("--output-prefix", default="codec-lifecycle-")
    parser.add_argument("--observe-seconds", type=float, default=6.)
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test(); return 0
    if not valid_serial(args.serial):
        parser.error("An explicit safe --serial is required")
    if not re.fullmatch(r"emulator-[0-9]{2,5}", args.serial) and not args.allow_physical:
        parser.error("Physical serials require --allow-physical")
    if args.media is None or not args.media.is_file() or not 1024 <= args.media.stat().st_size <= 64 * 1024 * 1024:
        parser.error("--media must be a local MP4 fixture between 1 KiB and 64 MiB")
    if not valid_prefix(args.output_prefix) or not math.isfinite(args.observe_seconds) or not 4 <= args.observe_seconds <= 30:
        parser.error("Invalid output prefix or observation duration (4..30 seconds)")
    directory = ROOT / "build" / "private" / "codec-probe"
    directory.mkdir(parents=True, exist_ok=True)
    report = directory / (args.output_prefix + "report.json")
    if report.exists():
        parser.error("Report already exists; choose a new --output-prefix")
    video = args.media.read_bytes()
    store, device = Store(), Device(args)
    base = "/codecqa-" + secrets.token_hex(6) + "/"
    ladder = Ladder(args, device, store)
    server = thread = None
    reverse_owned, started, preflight_complete, ladder_complete = False, False, False, False
    outcome = {"result": "ERROR", "reason": "not_started", "mode": args.mode, "driver_version": 1,
               "fixture_sha256": hashlib.sha256(HTML.encode()).hexdigest(), "media_sha256": hashlib.sha256(video).hexdigest(),
               "media_bytes": len(video), "loop_enabled": not args.no_loop,
               "physical_explicitly_allowed": args.allow_physical, "cleanup": []}
    try:
        outcome["target_kind"] = device.preflight(); preflight_complete = True
        server = OwnedServer(("127.0.0.1", 0), make_handler(base, video, store, loop_enabled=not args.no_loop))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        device.command("reverse", "--no-rebind", "tcp:" + str(port), "tcp:" + str(port)); reverse_owned = True
        device.command("shell", "am", "force-stop", PACKAGE)
        started = True
        device.command("shell", "am", "start", "-W", "-n", COMPONENT, "-a", "android.intent.action.VIEW",
                       "-d", "http://127.0.0.1:" + str(port) + base, "--es", "mode", args.mode)
        ladder.wait(lambda: device.foreground() is None, timeout=15)
        outcome["result"] = ladder.run()
        ladder_complete = True
        outcome["reason"] = "all_required_phases_passed" if outcome["result"] == "PASS" else "required_media_phase_failed"
    except DriverError as exc:
        outcome["result"], outcome["reason"] = "ERROR", str(exc)
    except Exception:
        outcome["result"], outcome["reason"] = "ERROR", "unexpected_driver_error"
    finally:
        actions = []
        if started:
            def stop_package():
                device.command("shell", "am", "force-stop", PACKAGE)
                _, value = device.command("shell", "pidof", PACKAGE, allow_failure=True)
                if re.search(r"\b[0-9]+\b", value):
                    raise DriverError("qa_force_stop_not_verified")
            actions.append(("qa_force_stop_verified", stop_package))
        if device.dump_owned:
            def remove_dump():
                device.command("shell", "rm", "-f", device.dump)
                code, _ = device.command("shell", "test", "!", "-e", device.dump, allow_failure=True)
                if code:
                    raise DriverError("owned_ui_dump_not_removed")
            actions.append(("owned_ui_dump_removed_verified", remove_dump))
        if reverse_owned:
            def remove_reverse():
                device.command("reverse", "--remove", "tcp:" + str(port))
                lines = device.command("reverse", "--list")[1].splitlines()
                if any("tcp:" + str(port) in line.split() for line in lines):
                    raise DriverError("owned_reverse_not_removed")
            actions.append(("owned_reverse_removed_verified", remove_reverse))
        if args.uninstall and preflight_complete:
            def remove_package():
                code, result = device.command("uninstall", PACKAGE)
                if "Success" not in result:
                    raise DriverError("qa_uninstall_failed")
                result = device.command("shell", "pm", "path", PACKAGE, allow_failure=True)[1]
                if "package:" in result:
                    raise DriverError("qa_uninstall_not_verified")
            actions.append(("qa_uninstall_verified", remove_package))
        for name, action in actions:
            try:
                action(); outcome["cleanup"].append({"action": name, "result": "PASS"})
            except Exception:
                outcome["cleanup"].append({"action": name, "result": "ERROR"})
                outcome["result"] = "ERROR"; outcome["reason"] = "cleanup_failed"
        if server:
            server.shutdown(); server.server_close()
            if thread: thread.join(timeout=3)
            outcome["cleanup"].append({"action": "owned_server_closed", "result": "PASS"})
        outcome["phases"] = ladder.phases
        outcome["ui_failures"] = deepcopy(device.ui_failures)
        outcome["command_failures"] = deepcopy(device.command_failures)
        outcome.update(media_summary(ladder.phases, ladder_complete))
        outcome["driver_result"] = "ERROR" if outcome["result"] == "ERROR" else "PASS"
        outcome["observations"] = store.export()
        outcome["elapsed_s"] = store.stamp()
        # Refuse overwrite even if another process created the report during the run.
        try:
            with report.open("x", encoding="utf-8") as target:
                json.dump(outcome, target, indent=2, ensure_ascii=True, allow_nan=False); target.write("\n")
        except Exception:
            print(json.dumps({"result": "ERROR", "reason": "report_write_failed", "retained_result": outcome["result"]}))
            return 2
    print(json.dumps({"result": outcome["result"], "reason": outcome["reason"],
                      "media_result": outcome["media_result"], "driver_result": outcome["driver_result"],
                      "report": report.relative_to(ROOT).as_posix(), "phases_completed": len(ladder.phases),
                      "cleanup_errors": sum(item["result"] != "PASS" for item in outcome["cleanup"])}))
    return 0 if outcome["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
