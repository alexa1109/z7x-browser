#!/usr/bin/env python3
"""Offline source-derived four-pane paging regression; no APK/JVM build or ADB.

Executes the production Java-embedded JavaScript in a local Node VM with a
minimal scroll-coordinate double. Native page movement is explicitly simulated;
this is not an Android/WebView rendering or native-scheduler test. The real
RemoteWebView Java callback/scheduler checks remain scroll-page-host-test.py.
"""
import ast
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app/src/main/java/com/lantern/tvbrowser'
POPUP_SOURCE = APP / 'WebPopupController.java'


def source_helpers():
    # Reuse only the two pure extraction functions; do not import Playwright or
    # run the navigation suite, a browser, localhost server, or Java compiler.
    source = (ROOT / 'scripts/navigation-browser-test.py').read_text(encoding='utf-8-sig')
    parsed = ast.parse(source)
    wanted = {'java_block', 'production_scroll_program'}
    definitions = [node for node in parsed.body
                   if isinstance(node, ast.FunctionDef) and node.name in wanted]
    assert len(definitions) == len(wanted)
    scope = {'re': re, 'json': json}
    exec(compile(ast.Module(body=definitions, type_ignores=[]), '<pure-scroll-extractors>', 'exec'), scope)
    return scope['java_block'], scope['production_scroll_program']


def expression(text, variables):
    pattern = r'"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z_0-9]*|\+'
    tokens = re.findall(pattern, text)
    assert not re.sub(r'\s+', '', re.sub(pattern, '', text)), 'unhandled Java expression'
    output = []
    for i, token in enumerate(tokens):
        if i % 2:
            assert token == '+'
        elif token.startswith('"'):
            output.append(json.loads(token))
        else:
            assert token in variables, 'unhandled Java variable: ' + token
            output.append(str(variables[token]))
    return ''.join(output)


NODE = r'''
const vm = require('vm');
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let checks = 0;
function check(value, message) { checks++; if (!value) throw Error(message); }
function fixture(before, height, maximum) {
  let y = before, writes = 0;
  function setY(value) { y = Math.max(0, Math.min(maximum, value)); writes++; }
  const root = {clientHeight: height, scrollHeight: maximum + height};
  Object.defineProperty(root, 'scrollTop', {get: () => y, set: setY});
  const body = {scrollHeight: maximum + height};
  Object.defineProperty(body, 'scrollTop', {get: () => y, set: setY});
  const window = {innerHeight: height, scrollTo: (x, n) => setY(n),
                  scrollBy: (x, n) => setY(y + n)};
  Object.defineProperty(window, 'scrollY', {get: () => y});
  return {context: vm.createContext({window, document: {scrollingElement: root,
                  documentElement: root, body}}), getY: () => y,
          native: delta => setY(y + delta), writes: () => writes};
}
let cases = [];
for (const p of input.programs) {
  for (const step of [0, .36, .72, .95]) {
    const f = fixture(p.before, p.height, p.maximum);
    const baseline = vm.runInContext(p.baseline, f.context);
    check(baseline.y === p.before && baseline.viewport === p.height, 'baseline mismatch');
    f.native(p.sign * p.height * step); // Explicit native-movement double.
    const after = vm.runInContext(p.correction, f.context);
    const delta = (after.y - p.before) * p.sign;
    check(delta >= p.height * .72 - 1 && delta <= p.height * 1.1,
          'single coordinated page must remain bounded');
    check(after.y === f.getY(), 'correction must return current DOM position');
    cases.push({sign: p.sign, native_fraction: step, delta});
  }
  // The old four-window call pair adds the real relative document program at
  // 100ms after native success. The 240ms fixed-target correction cannot undo
  // that overshoot. This negative control must reproduce >1 viewport.
  const old = fixture(p.before, p.height, p.maximum);
  vm.runInContext(p.baseline, old.context);
  old.native(p.sign * p.height * .72);
  vm.runInContext(p.document, old.context);
  const after = vm.runInContext(p.correction, old.context);
  const oldDelta = (after.y - p.before) * p.sign;
  check(Math.abs(oldDelta - p.height * 1.5) < 1, 'old dual-call negative control missing');
  check(oldDelta > p.height * 1.1, 'old sequence must violate the new upper bound');
}
// Reverse page action uses a fresh baseline and request key, not an independent
// pending relative document timer. Both actual scripts operate in one context.
const down = input.programs.find(p => p.sign === 1);
const up = input.reverse;
const f = fixture(down.before, down.height, down.maximum);
vm.runInContext(down.baseline, f.context);
vm.runInContext(down.correction, f.context);
check(f.getY() === up.before, 'reverse baseline does not match settled down');
vm.runInContext(up.baseline, f.context);
vm.runInContext(up.correction, f.context);
check(Math.abs(f.getY() - down.before) < 1, 'source-derived reverse action failed');
// Old request's actual correction program is null after the new baseline.
const before = f.getY();
check(vm.runInContext(down.correction, f.context) === null && f.getY() === before,
      'old correction must not move the new request');
process.stdout.write(JSON.stringify({checks, cases,
  old_dual_call_negative_control: 'REPRODUCED_1_50_VIEWPORTS',
  reverse_and_stale_request: 'PASS'}));
'''


def assert_native_owner(method):
    # One immediate range-bounded native writer owns an accepted request.
    # Preserve the fallback and stale-callback contracts below.
    code = re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', method))
    producer = (
        'finalintnativeExtent=Math.max(0,computeVerticalScrollExtent());'
        'finallongnativeMaximum=Math.max(0L,(long)computeVerticalScrollRange()-nativeExtent);'
        'finallongnativeStep=nativeExtent>48?nativeExtent-24L:nativeExtent/2L;'
        'finalintnativeTarget=(int)Math.max(0L,Math.min(nativeMaximum,'
        '(long)nativeBefore+sign*nativeStep));'
        'RemoteWebView.super.scrollTo(getScrollX(),nativeTarget);')
    owner = ('booleannativeAccepted=nativeTarget!=nativeBefore&&getScrollY()==nativeTarget;'
             'if(nativeAccepted)return;')
    assert code.count(producer + owner) == 1, 'one bounded immediate producer must own accepted native movement'
    assert code.count('RemoteWebView.super.scrollTo(') == 1, 'duplicate immediate producer'
    assert 'pageDown(' not in code and 'pageUp(' not in code, 'provider animated paging producer remains'
    rejected = code.split(owner, 1)[1].split('postDelayed(', 1)[0]
    assert rejected == (
        'if(!(baseline[1]>0&&baseline[1]<=Double.MAX_VALUE'
        '&&baseline[2]>=0&&baseline[2]<=Double.MAX_VALUE'
        '&&baseline[0]>=0&&baseline[0]<=baseline[2]))return;'
        'finaldoubletarget=Math.max(0,Math.min(baseline[2],'
        'baseline[0]+sign*baseline[1]*0.72));'
        'finaldoubledistance=(target-baseline[0])*sign;'
        'if(distance<1)return;'), 'rejected native fallback must retain coordinate/distance guards'
    guard = ('if(generation!=pageGeneration||request!=pageScrollRequest'
             '||!isAttachedToWindow())return;')
    assert code.index(guard) < code.index(producer), 'stale request must not invoke native paging'
    assert 'postDelayed(()->{' + guard in code, 'delayed fallback must reject stale requests'


def main():
    block, document_program = source_helpers()
    remote = (APP / 'RemoteWebView.java').read_text(encoding='utf-8-sig')
    multi = (APP / 'MultiWindowActivity.java').read_text(encoding='utf-8-sig')
    main_source = (APP / 'MainActivity.java').read_text(encoding='utf-8-sig')
    popup = POPUP_SOURCE.read_text(encoding='utf-8-sig')
    # Assert the actual action dispatch and retain both directions, enter(),
    # and focus-restore cancellation; do not merely test a copied implementation.
    match = re.search(r'case 9: case 10:(.*?)break;', multi, re.S)
    assert match is not None
    action = re.sub(r'\s+', ' ', match[1]).strip()
    expected = ('if (page != null) { enter(); ++paneFocusTicket[slot]; '
                'int direction = which == 9 ? 1 : -1; page.scrollPage(direction); }')
    assert action == expected, 'four-window paging must use the shared coordinated operation once'
    assert 'page.scrollPage(direction);' in main_source
    assert 'page.scrollPage(direction);' in popup
    assert 'address.setText(url); web.prepareForNavigation(); web.loadUrl(url);' in main_source
    assert 'hint.setFocusableInTouchMode(true);' in multi
    assert not re.search(r'\.scrollDocumentPage\s*\(', multi), 'independent timer remains'
    start = remote.index('public void scrollPage(int direction)')
    method = block(remote, remote.index('{', start))
    metrics = expression(re.search(r'final String metrics = (.*?);\s*\n', method, re.S)[1], {})
    baseline_expr = re.search(r'evaluateJavascript\((.*?), baselineValue ->', method, re.S)[1]
    correction_expr = re.search(r'evaluateJavascript\(\s*(.*?),\s*correctedValue ->',
                                method[method.index('postDelayed(() ->'):], re.S)[1]
    fraction = float(re.search(r'baseline\[1\] \* ([0-9.]+)', method)[1])
    assert fraction == .72
    # Keep the DOM/fallback checks and bind the source assertion to the native
    # acceptance contract; actual Java scheduling has separate host tests.
    assert_native_owner(method)
    writer = 'RemoteWebView.super.scrollTo(getScrollX(), nativeTarget);'
    mutations = (
        method.replace('if (nativeAccepted) return;', '', 1),
        method.replace('if (nativeAccepted) return;', 'if (!nativeAccepted) return;', 1),
        method.replace(writer, writer + ' ' + writer, 1),
        method.replace('baseline[0] <= baseline[2]', 'baseline[0] <= Double.MAX_VALUE', 1),
        method.replace('if (distance < 1) return;', '', 1),
        method.replace(writer, 'pageDown(false);', 1),
        method.replace('Math.min(nativeMaximum,', 'Math.min(Long.MAX_VALUE,', 1),
        method.replace('nativeTarget != nativeBefore && getScrollY() == nativeTarget',
                       'nativeTarget != nativeBefore', 1),
    )
    for mutant in mutations:
        assert mutant != method, 'native owner negative control was a no-op'
        try:
            assert_native_owner(mutant)
        except AssertionError:
            continue
        raise AssertionError('native owner negative control was not rejected')
    for required in ('window.scrollTo(0,goal)', 'r.scrollTop=goal',
                     'RemoteWebView.super.scrollBy(0, sign * supplement)',
                     'request != pageScrollRequest'):
        assert required in method, 'shared paging fallback removed: ' + required
    def program(before, sign, request):
        variables = {'requestKey': '1:' + str(request), 'metrics': metrics,
                     'sign': sign, 'target': before + sign * 600 * fraction}
        return {'before': before, 'height': 600, 'maximum': 6000, 'sign': sign,
                'baseline': expression(baseline_expr, variables),
                'correction': expression(correction_expr, variables),
                'document': document_program(remote, 'scrollDocumentPage', sign)[0]}
    payload = {'programs': [program(1200, 1, 1), program(1200, -1, 1)],
               'reverse': program(1632, -1, 2)}
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Existing local Node is required; no download attempted')
    run = subprocess.run([node, '-e', NODE], input=json.dumps(payload), capture_output=True,
                         text=True, encoding='utf-8', timeout=20, check=True)
    result = json.loads(run.stdout)
    result.update({'result': 'PASS', 'offline_only': True, 'device_commands_executed': 0,
                   'apk_built': False, 'source_dispatch_checks': 4,
                   'native_owner_negative_controls': len(mutations),
                   'navigation_intent_dispatch_checks': 1, 'selection_hint_focus_checks': 1,
                   'network_requests': 0, 'android_behavior_verified': False,
                   'source_sha256': {name: hashlib.sha256(path.read_bytes()).hexdigest()
                      for name, path in [('RemoteWebView', APP / 'RemoteWebView.java'),
                                         ('MainActivity', APP / 'MainActivity.java'),
                                         ('MultiWindowActivity', APP / 'MultiWindowActivity.java'),
                                         ('WebPopupController', POPUP_SOURCE)]},
                   'scope': 'actual embedded JS with simulated DOM/native movement; not Android execution'})
    print(json.dumps(result))


if __name__ == '__main__':
    main()
