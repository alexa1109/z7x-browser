#!/usr/bin/env python3
"""Owned native MediaCodec ladder driver. Never installs or touches production.

The QA package must already be installed. Only this disposable package, one
owned reverse mapping and one owned UI dump are operated on during device runs.
--self-test performs no ADB, networking or filesystem reads/writes.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import http.server
import json
import math
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = 'com.lantern.nativecodecprobe'
COMPONENT = PACKAGE + '/.NativeProbeActivity'
CODECS = {'vendor': 'OMX.MS.AVC.Decoder', 'google': 'OMX.google.h264.decoder'}
MAX_POST = 65536
MAX_MEDIA_BYTES = 32 * 1024 * 1024
START_LABEL = 'QA Start native ladder'
ERROR_TYPES = frozenset(('none', 'codec_exception', 'io', 'illegal_state', 'illegal_argument', 'interrupted', 'other'))
ERROR_STAGES = frozenset(('none', 'extractor', 'gl_init', 'create', 'configure', 'start', 'dequeue_input',
                           'dequeue_output', 'render', 'stop', 'release', 'extractor_release', 'gl_consume', 'gl_release'))
DIAGNOSTICS = frozenset(('none', 'android_codec_error_negative', 'android_codec_error_positive', 'other'))
COUNTERS = ('inputFrames', 'outputFrames', 'consumedFrames', 'inputPtsUs', 'outputPtsUs', 'consumedPtsNs')
EXTRA_COUNTERS = ('durationUs', 'seekCount', 'glTicks', 'glCallbacks', 'glPolls')
EXTRA_BOOLS = ('inputEos', 'outputEos', 'loopEnabled', 'glThreadAlive', 'glInitialized', 'glClosed')


class DriverError(Exception):
    """Only fixed diagnostic reason enums leave this driver."""


def integer(value, low=0, high=10**15):
    return type(value) is int and low <= value <= high


def enum(value, allowed):
    return isinstance(value, str) and value in allowed


def start_button_observation(root):
    """Known QA-label counts and numeric bounds only; never raw UI text."""
    buttons = [node for node in root.iter('node') if node.get('package') == PACKAGE
               and node.get('class') == 'android.widget.Button']
    exact = [node for node in buttons if node.get('text') == START_LABEL]
    enabled = [node for node in exact if node.get('enabled') == 'true']
    result = {'owned_button_count': len(buttons), 'exact_label_count': len(exact),
              'casefold_label_count': sum(node.get('text', '').casefold() == START_LABEL.casefold() for node in buttons),
              'enabled_exact_label_count': len(enabled), 'bounds': None}
    if len(exact) == len(enabled) == 1:
        match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', enabled[0].get('bounds', ''))
        values = list(map(int, match.groups())) if match else []
        if (len(values) == 4 and 0 <= values[0] < values[2] <= 16384
                and 0 <= values[1] < values[3] <= 16384):
            result['bounds'] = values
    return result


def sanitize_snapshot(raw):
    if not isinstance(raw, dict) or not integer(raw.get('id'), 0, 4):
        return None
    if any(not integer(raw.get(key), -1 if key.endswith(('Us', 'Ns')) else 0) for key in COUNTERS):
        return None
    if any(type(raw.get(key)) is not bool for key in ('started', 'threadAlive', 'released', 'stopFailed', 'recoverable', 'transient')):
        return None
    if (not enum(raw.get('errorType'), ERROR_TYPES) or not enum(raw.get('errorStage'), ERROR_STAGES)
            or not enum(raw.get('diagnostic'), DIAGNOSTICS) or not integer(raw.get('errorCode'), -2**31, 2**31-1)):
        return None
    if (any(not integer(raw.get(key)) for key in EXTRA_COUNTERS)
            or any(type(raw.get(key)) is not bool for key in EXTRA_BOOLS)
            or not integer(raw.get('glLastTickAgeMs'), -1, 10**9)
            or not enum(raw.get('glErrorType'), ERROR_TYPES)
            or not enum(raw.get('codecStage'), ERROR_STAGES)
            or not enum(raw.get('glErrorStage'), ('none', 'gl_init', 'gl_consume', 'gl_release'))
            or any(not integer(raw.get(key), 0, 2**31-1) for key in ('eglError', 'glesError'))):
        return None
    keys = ('id',) + COUNTERS + ('started', 'threadAlive', 'released', 'stopFailed', 'recoverable', 'transient',
                                 'errorType', 'errorStage', 'diagnostic', 'errorCode')
    keys += EXTRA_COUNTERS + EXTRA_BOOLS + ('glLastTickAgeMs', 'glErrorType', 'glErrorStage', 'eglError', 'glesError', 'codecStage')
    return {key: raw[key] for key in keys}


def sanitize_inventory(raw, selected):
    if (not isinstance(raw, dict) or any(type(raw.get(key)) is not bool
            for key in ('vendorAvailable', 'googleAvailable', 'selectedAvailable'))
            or not integer(raw.get('avcDecoderCount'), 0, 128)
            or not isinstance(raw.get('avcDecoders'), list)
            or len(raw['avcDecoders']) != raw['avcDecoderCount']):
        return None
    decoders = []
    for item in raw['avcDecoders']:
        if not isinstance(item, dict) or not enum(item.get('kind'), ('vendor', 'google', 'other')):
            return None
        clean = {'kind': item['kind']}
        if item['kind'] == 'other':
            if not isinstance(item.get('nameSha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', item['nameSha256']):
                return None
            clean['nameSha256'] = item['nameSha256']
        decoders.append(clean)
    if (raw['vendorAvailable'] != any(item['kind'] == 'vendor' for item in decoders)
            or raw['googleAvailable'] != any(item['kind'] == 'google' for item in decoders)
            or raw['selectedAvailable'] != raw[selected + 'Available']):
        return None
    return {**{key: raw[key] for key in ('vendorAvailable', 'googleAvailable', 'selectedAvailable', 'avcDecoderCount')},
            'avcDecoders': decoders}


def stage_passed(stage):
    if not isinstance(stage, dict):
        return False
    before, after = stage.get('before'), stage.get('after')
    count = stage.get('count')
    expected = [4] if stage.get('label') == 'fresh' else list(range(count)) if type(count) is int and count in (1, 3, 4) else []
    if (not isinstance(before, list) or not isinstance(after, list) or len(before) != len(expected)
            or len(after) != len(expected) or not expected):
        return False
    for index, (a, b) in enumerate(zip(before, after)):
        if (a.get('id') != expected[index] or b.get('id') != expected[index]
                or not b.get('started') or not b.get('threadAlive') or b.get('errorType') != 'none'
                or a.get('loopEnabled') != b.get('loopEnabled')
                or not b.get('glThreadAlive') or not b.get('glInitialized') or b.get('glClosed')
                or b.get('glErrorType') != 'none' or b.get('glTicks', 0) <= a.get('glTicks', 0)
                or not integer(b.get('glLastTickAgeMs'), 0, 1000)
                or (not b.get('loopEnabled') and (a.get('inputEos') or b.get('inputEos')
                    or a.get('outputEos') or b.get('outputEos') or a.get('seekCount') != 0 or b.get('seekCount') != 0))
                or b.get('inputFrames', 0) <= a.get('inputFrames', 0)
                or b.get('outputFrames', 0) < a.get('outputFrames', 0) + 5
                or b.get('outputPtsUs', 0) < a.get('outputPtsUs', 0) + 500000
                or b.get('consumedFrames', 0) < a.get('consumedFrames', 0) + 3
                or b.get('consumedPtsNs', 0) < a.get('consumedPtsNs', 0) + 500000000):
            return False
    return True


def sanitize_stage(raw):
    if (not isinstance(raw, dict) or not enum(raw.get('label'), ('one', 'three', 'four', 'fresh'))
            or type(raw.get('count')) is not int
            or raw.get('count') != {'one': 1, 'three': 3, 'four': 4, 'fresh': 1}[raw['label']]
            or type(raw.get('passed')) is not bool):
        return None
    clean = {key: raw[key] for key in ('label', 'count', 'passed')}
    for key in ('before', 'after'):
        items = raw.get(key)
        if not isinstance(items, list) or len(items) != raw['count']:
            return None
        clean[key] = [sanitize_snapshot(value) for value in items]
        if any(value is None for value in clean[key]):
            return None
    clean['host_verified_passed'] = stage_passed(clean)
    return clean


def sanitize_report(raw):
    if (not isinstance(raw, dict) or not enum(raw.get('codec'), CODECS)
            or raw.get('codecName') != CODECS[raw['codec']]
            or not integer(raw.get('sequence'), 1, 100) or not integer(raw.get('pid'), 1, 2**31-1)
            or not enum(raw.get('kind'), ('progress', 'final'))):
        return None
    clean = {key: raw[key] for key in ('codec', 'codecName', 'sequence', 'pid', 'kind')}
    if raw['kind'] == 'progress':
        if not enum(raw.get('label'), ('one', 'three', 'four', 'fresh')):
            return None
        clean['label'] = raw['label']; return clean
    if (not isinstance(raw.get('mediaSha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', raw['mediaSha256'])
            or not integer(raw.get('mediaBytes'), 1, MAX_MEDIA_BYTES)
            or not enum(raw.get('runError'), ('none', 'cancelled', 'orchestration_failed', 'unsupported'))
            or any(type(raw.get(key)) is not bool for key in ('startedByButton', 'cancelled', 'cacheDeleted', 'passed', 'loopEnabled'))):
        return None
    for key in ('mediaSha256', 'mediaBytes', 'runError', 'startedByButton', 'cancelled', 'cacheDeleted', 'passed', 'loopEnabled'):
        clean[key] = raw[key]
    clean['codecInventory'] = sanitize_inventory(raw.get('codecInventory'), raw['codec'])
    if not enum(raw.get('codecInventoryStatus'), ('observed', 'failed')):
        return None
    clean['codecInventoryStatus'] = raw['codecInventoryStatus']
    if clean['codecInventoryStatus'] == 'observed' and clean['codecInventory'] is None:
        return None
    if clean['codecInventoryStatus'] == 'failed' and (clean['codecInventory'] is not None or clean['runError'] != 'orchestration_failed'):
        return None
    stages = raw.get('stages')
    if not isinstance(stages, list) or len(stages) > 3:
        return None
    clean['stages'] = [sanitize_stage(stage) for stage in stages]
    if any(value is None for value in clean['stages']):
        return None
    released = raw.get('released', [])
    if not isinstance(released, list) or len(released) > 4:
        return None
    clean['released'] = [sanitize_snapshot(value) for value in released]
    if any(value is None for value in clean['released']):
        return None
    clean['releaseAllPassed'] = raw.get('releaseAllPassed') is True
    clean['fresh'] = sanitize_stage(raw['fresh']) if isinstance(raw.get('fresh'), dict) else None
    clean['freshReleased'] = sanitize_snapshot(raw['freshReleased']) if isinstance(raw.get('freshReleased'), dict) else None
    if raw.get('freshSkipped') == 'release_failed':
        clean['freshSkipped'] = 'release_failed'
    snapshots = [value for stage in clean['stages'] for key in ('before', 'after') for value in stage[key]]
    snapshots += clean['released']
    if clean['fresh'] is not None:
        snapshots += clean['fresh']['before'] + clean['fresh']['after']
    if clean['freshReleased'] is not None:
        snapshots.append(clean['freshReleased'])
    if any(value['loopEnabled'] != clean['loopEnabled'] for value in snapshots):
        return None
    clean['host_verified_unsupported'] = (clean['runError'] == 'unsupported' and not clean['passed']
        and clean['startedByButton'] and not clean['cancelled'] and clean['cacheDeleted']
        and clean['codecInventory'] is not None and not clean['codecInventory']['selectedAvailable']
        and not clean['stages'] and not clean['released']
        and clean['releaseAllPassed'] and clean['fresh'] is None and clean['freshReleased'] is None)
    clean['host_verified_passed'] = (clean['passed'] and clean['runError'] == 'none'
        and clean['codecInventory'] is not None and clean['codecInventory']['selectedAvailable']
        and clean['startedByButton'] and not clean['cancelled'] and clean['cacheDeleted']
        and [stage['label'] for stage in clean['stages']] == ['one', 'three', 'four']
        and all(stage['passed'] and stage['host_verified_passed'] for stage in clean['stages'])
        and [value['id'] for value in clean['released']] == [0, 1, 2, 3]
        and clean['releaseAllPassed'] and all(value['released'] and not value['threadAlive']
            and not value['stopFailed'] and value['errorType'] == 'none' and not value['glThreadAlive']
            and value['glErrorType'] == 'none' for value in clean['released'])
        and clean['fresh'] is not None and clean['fresh']['label'] == 'fresh' and clean['fresh']['count'] == 1
        and [value['id'] for value in clean['fresh']['before']] == [4]
        and [value['id'] for value in clean['fresh']['after']] == [4]
        and clean['fresh']['passed'] and clean['fresh']['host_verified_passed']
        and clean['freshReleased'] is not None and clean['freshReleased']['id'] == 4
        and clean['freshReleased']['released'] and not clean['freshReleased']['threadAlive']
        and not clean['freshReleased']['stopFailed'] and clean['freshReleased']['errorType'] == 'none'
        and not clean['freshReleased']['glThreadAlive'] and clean['freshReleased']['glErrorType'] == 'none')
    return clean


def self_test():
    from unittest.mock import patch
    import socket
    checks = []
    def ok(name, value):
        if not value: raise AssertionError(name)
        checks.append(name)
    def forbidden(*args, **kwargs): raise AssertionError('real_io_forbidden')
    def snapshot(index, after=False, released=False):
        return dict(id=index, inputFrames=60 if after else 10, outputFrames=50 if after else 5,
            consumedFrames=45 if after else 4, inputPtsUs=5000000 if after else 500000,
            outputPtsUs=4000000 if after else 300000, consumedPtsNs=4000000000 if after else 300000000,
            started=True, threadAlive=not released, released=released, stopFailed=False, recoverable=False,
            transient=False, errorType='none', errorStage='none', diagnostic='none', errorCode=0,
            durationUs=120000000, seekCount=0, inputEos=False, outputEos=False, loopEnabled=True,
            glTicks=200 if after else 10, glCallbacks=45 if after else 4, glPolls=150 if after else 5,
            glLastTickAgeMs=3, glThreadAlive=not released, glInitialized=True, glClosed=released,
            glErrorType='none', glErrorStage='none', eglError=0, glesError=0, codecStage='dequeue_output')
    def stage(label, count):
        ids = [4] if label == 'fresh' else range(count)
        return dict(label=label, count=count, passed=True, before=[snapshot(i) for i in ids], after=[snapshot(i, True) for i in ids])
    with patch.object(socket, 'socket', forbidden), patch.object(subprocess, 'run', forbidden), \
         patch.object(Path, 'read_bytes', forbidden), patch.object(Path, 'read_text', forbidden), \
         patch.object(Path, 'write_bytes', forbidden), patch.object(Path, 'write_text', forbidden):
        value = dict(kind='final', sequence=5, pid=123, codec='vendor', codecName=CODECS['vendor'],
            mediaSha256='a'*64, mediaBytes=170250, runError='none', startedByButton=True, cancelled=False,
            cacheDeleted=True, passed=True, stages=[stage('one', 1), stage('three', 3), stage('four', 4)],
            released=[snapshot(i, True, True) for i in range(4)], releaseAllPassed=True,
            fresh=stage('fresh', 1), freshReleased=snapshot(4, True, True), loopEnabled=True,
            codecInventoryStatus='observed',
            codecInventory=dict(vendorAvailable=True, googleAvailable=False, selectedAvailable=True,
                avcDecoderCount=1, avcDecoders=[{'kind': 'vendor'}]))
        ok('complete_progress_and_release_is_verified', sanitize_report(value)['host_verified_passed'])
        no_loop = deepcopy(value); no_loop['loopEnabled'] = False
        for item in [s for st in no_loop['stages'] + [no_loop['fresh']] for key in ('before', 'after') for s in st[key]] + no_loop['released'] + [no_loop['freshReleased']]:
            item['loopEnabled'] = False
        ok('long_no_loop_progress_before_eof_is_verified', sanitize_report(no_loop)['host_verified_passed'])
        for key, item in (('inputEos', True), ('outputEos', True), ('seekCount', 1),
                          ('glThreadAlive', False), ('glTicks', 0), ('glErrorType', 'illegal_state'), ('glLastTickAgeMs', 1001)):
            bad = deepcopy(no_loop); bad['stages'][2]['after'][0][key] = item
            ok('no_loop_or_gl_failure_rejected_' + key, not sanitize_report(bad)['host_verified_passed'])
        unsupported = deepcopy(value); unsupported.update(codec='google', codecName=CODECS['google'],
            runError='unsupported', passed=False, stages=[], released=[], fresh=None, freshReleased=None)
        unsupported['codecInventory']['selectedAvailable'] = False
        ok('unavailable_selected_codec_is_unsupported_never_pass', sanitize_report(unsupported)['host_verified_unsupported']
            and not sanitize_report(unsupported)['host_verified_passed'])
        bad = deepcopy(unsupported); bad['codecInventory']['avcDecoders'].append({'kind': 'google'})
        ok('inconsistent_inventory_cannot_authorize_unsupported', sanitize_report(bad) is None)
        bad = deepcopy(unsupported); bad.update(runError='orchestration_failed', codecInventoryStatus='failed', codecInventory=None)
        ok('inventory_query_failure_is_received_as_failure_never_unsupported', sanitize_report(bad) is not None
            and not sanitize_report(bad)['host_verified_unsupported'] and not sanitize_report(bad)['host_verified_passed'])
        bad = deepcopy(value); bad['codecInventory']['avcDecoders'].append({'kind': 'other', 'nameSha256': 'b'*64, 'raw': 'PRIVATE_NAME'})
        bad['codecInventory']['avcDecoderCount'] += 1
        ok('unknown_codec_names_are_hash_only', 'PRIVATE_' not in json.dumps(sanitize_report(bad)))
        for key in ('outputFrames', 'outputPtsUs', 'consumedFrames', 'consumedPtsNs'):
            bad = deepcopy(value); bad['stages'][2]['after'][3][key] = bad['stages'][2]['before'][3][key]
            ok('stalled_' + key + '_cannot_pass', not sanitize_report(bad)['host_verified_passed'])
        for key in ('released', 'threadAlive'):
            bad = deepcopy(value); bad['released'][0][key] = key == 'threadAlive'
            ok('unreleased_' + key + '_cannot_pass', not sanitize_report(bad)['host_verified_passed'])
        bad = deepcopy(value); bad['fresh']['after'][0]['errorType'] = 'codec_exception'
        ok('fresh_single_codec_error_cannot_pass', not sanitize_report(bad)['host_verified_passed'])
        bad = deepcopy(value); bad['freshReleased']['stopFailed'] = True
        ok('stop_failure_cannot_be_hidden_by_successful_release', not sanitize_report(bad)['host_verified_passed'])
        bad = deepcopy(value); bad['fresh'] = deepcopy(bad['stages'][0])
        ok('replayed_initial_single_cannot_impersonate_fresh_identity', not sanitize_report(bad)['host_verified_passed'])
        bad = deepcopy(value); bad['secret'] = 'PRIVATE_TOKEN'; bad['stages'][0]['after'][0]['message'] = 'PRIVATE_TOKEN'
        ok('arbitrary_fields_are_not_serialized', 'PRIVATE_' not in json.dumps(sanitize_report(bad), allow_nan=False))
        for key, item in (('diagnostic', 'PRIVATE_DIAGNOSTIC'), ('errorStage', 'PRIVATE_PATH'), ('inputFrames', True), ('outputPtsUs', float('nan'))):
            bad = snapshot(0); bad[key] = item
            ok('unsafe_snapshot_rejected_' + key, sanitize_snapshot(bad) is None)
        for name in CODECS:
            item = {'kind': 'progress', 'sequence': 1, 'pid': 1, 'codec': name, 'codecName': CODECS[name], 'label': 'one'}
            ok('explicit_codec_' + name, sanitize_report(item) == item)
        root = ET.Element('hierarchy')
        button = ET.SubElement(root, 'node', {'package': PACKAGE, 'class': 'android.widget.Button',
            'text': START_LABEL, 'enabled': 'true', 'bounds': '[10,20][210,80]'})
        ok('native_start_exact_label_has_unique_numeric_bounds', start_button_observation(root)['bounds'] == [10, 20, 210, 80])
        button.set('text', START_LABEL.upper()); button.set('private', 'PRIVATE_UI')
        observed = start_button_observation(root)
        ok('uppercase_mismatch_has_safe_count_without_injection_or_ui_leak', observed['casefold_label_count'] == 1
           and observed['exact_label_count'] == 0 and observed['bounds'] is None
           and 'PRIVATE_' not in json.dumps(observed))
        button.set('text', START_LABEL)
        ET.SubElement(root, 'node', dict(button.attrib))
        ok('ambiguous_native_start_labels_never_authorize_tap', start_button_observation(root)['bounds'] is None
           and start_button_observation(root)['exact_label_count'] == 2)
    print(json.dumps({'result': 'PASS', 'checks': len(checks), 'real_io': 0, 'checks_passed': checks}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', default='emulator-5554')
    parser.add_argument('--allow-physical', action='store_true')
    parser.add_argument('--codec', choices=tuple(CODECS), default='vendor')
    parser.add_argument('--media', type=Path, help='Synthetic 320x180 AVC MP4; default preserves the short fixture')
    parser.add_argument('--no-loop', action='store_true', help='Require progress before EOF without extractor seeks')
    parser.add_argument('--output-prefix', default='native-codec')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test: self_test(); return
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}', args.serial): raise DriverError('invalid_serial')
    if not args.serial.startswith('emulator-') and not args.allow_physical: raise DriverError('physical_opt_in_required')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', args.output_prefix): raise DriverError('invalid_prefix')
    media_path = args.media if args.media is not None else ROOT / 'build/qa/navigation-test.mp4'
    try:
        if not 0 < media_path.stat().st_size <= MAX_MEDIA_BYTES: raise DriverError('invalid_media_size')
        media = media_path.read_bytes()
    except OSError: raise DriverError('media_read_failed') from None
    if not 0 < len(media) <= MAX_MEDIA_BYTES: raise DriverError('invalid_media_size')
    digest = hashlib.sha256(media).hexdigest(); token = secrets.token_hex(16); path = '/' + token + '/'
    state, lock = {'reports': []}, threading.Lock()
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *values): pass
        def do_GET(self):
            if self.path != path + 'media.mp4': self.send_error(404); return
            self.send_response(200); self.send_header('Content-Type', 'video/mp4'); self.send_header('Content-Length', str(len(media))); self.end_headers()
            try: self.wfile.write(media)
            except (BrokenPipeError, ConnectionResetError): pass
        def do_POST(self):
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if self.path != path + 'metrics' or not 0 < length <= MAX_POST: raise ValueError()
                report = sanitize_report(json.loads(self.rfile.read(length)))
                if report is None or report['codec'] != args.codec: raise ValueError()
                with lock:
                    if len(state['reports']) < 12: state['reports'].append(report)
                    if report['kind'] == 'final': state['final'] = report
                self.send_response(204); self.end_headers()
            except (ValueError, TypeError, UnicodeError, RecursionError): self.send_error(400)
    base = [str(ROOT / '.toolchain/sdk/platform-tools/adb.exe'), '-s', args.serial]
    def adb(*parts):
        try: value = subprocess.run(base + list(parts), capture_output=True, timeout=30)
        except subprocess.TimeoutExpired: raise DriverError('adb_timeout') from None
        if value.returncode: raise DriverError('adb_command_failed')
        return value.stdout
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler); port = str(server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    report = {'result': 'FAIL', 'codec': args.codec, 'codec_name': CODECS[args.codec], 'media_bytes': len(media),
              'media_sha256': digest, 'start_clicks_injected': 0, 'qa_package': PACKAGE,
              'loop_enabled': not args.no_loop, 'custom_media': args.media is not None,
              'scope': 'native_mediacodec_consumed_egl_surface_1_3_4_release_fresh_single', 'cleanup_errors': [],
              'start_button_observations': []}
    reverse = False; failure = None
    try:
        adb('shell', 'am', 'force-stop', PACKAGE)
        adb('reverse', 'tcp:' + port, 'tcp:' + port); reverse = True
        adb('shell', 'am', 'start', '-W', '-n', COMPONENT, '--es', 'endpoint', 'http://127.0.0.1:' + port + path,
            '--es', 'codec', args.codec, '--es', 'media_sha256', digest, '--ei', 'media_bytes', str(len(media)),
            '--ez', 'loop', str(not args.no_loop).lower())
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            adb('shell', 'uiautomator', 'dump', '/sdcard/native-codec-qa.xml')
            root = ET.fromstring(adb('shell', 'cat', '/sdcard/native-codec-qa.xml'))
            observed = start_button_observation(root)
            report['start_button_observations'].append(observed)
            report['start_button_observations'] = report['start_button_observations'][-8:]
            if observed['exact_label_count'] > 1: raise DriverError('owned_qa_start_button_ambiguous')
            if observed['bounds'] is not None:
                x1, y1, x2, y2 = observed['bounds']
                report['start_clicks_injected'] += 1
                adb('shell', 'input', 'tap', str((x1+x2)//2), str((y1+y2)//2)); break
            time.sleep(.25)
        else: raise DriverError('owned_qa_start_button_unavailable')
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            with lock: final = deepcopy(state.get('final'))
            if final is not None: break
            time.sleep(.3)
        else: raise DriverError('native_qa_final_report_timeout')
        report['native_report'] = final
        if final['mediaSha256'] != digest or final['mediaBytes'] != len(media): raise DriverError('media_identity_mismatch')
        if final['loopEnabled'] != (not args.no_loop): raise DriverError('loop_mode_mismatch')
        if final['host_verified_unsupported']: report['result'] = 'UNSUPPORTED'
        elif not final['host_verified_passed']: raise DriverError('native_codec_ladder_failed')
        else: report['result'] = 'PASS'
    except Exception as error:
        failure = error; report['error'] = str(error) if isinstance(error, DriverError) else 'driver_operation_failed'
    finally:
        for label, action in [('stop_owned_qa', lambda: adb('shell', 'am', 'force-stop', PACKAGE)),
            ('remove_owned_reverse', lambda: adb('reverse', '--remove', 'tcp:' + port) if reverse else None),
            ('remove_owned_ui_dump', lambda: adb('shell', 'rm', '-f', '/sdcard/native-codec-qa.xml')),
            ('stop_server', server.shutdown), ('close_server', server.server_close)]:
            try: action()
            except Exception: report['cleanup_errors'].append(label)
        with lock: report['reports'] = deepcopy(state['reports'])
        if report['cleanup_errors']: report['result'] = 'FAIL'
        output = ROOT / 'build/private/native-codec-probe' / (args.output_prefix + '-result.json')
        output.parent.mkdir(parents=True, exist_ok=True); output.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps({'result': report['result'], 'codec': args.codec, 'report': output.relative_to(ROOT).as_posix()}))
    if failure is not None or report['result'] == 'FAIL': raise SystemExit(1)
    if report['result'] == 'UNSUPPORTED': raise SystemExit(2)


if __name__ == '__main__':
    try: main()
    except DriverError as error: print(json.dumps({'result': 'ERROR', 'reason': str(error)})); raise SystemExit(1)
