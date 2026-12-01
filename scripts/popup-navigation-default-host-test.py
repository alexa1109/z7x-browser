#!/usr/bin/env python3
"""Source-derived navigation preference matrix; no build, device or network.

Interprets only the existing getString default and two-branch mode normalization
expressions. It does not execute Java or claim Android focus/input coverage.
"""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app/src/main/java/com/lantern/tvbrowser'


def preference_default(source):
    pattern = (r'prefs\.getString\("navigation_mode",\s*'
               r'RemoteWebView\.MODE_([A-Z]+)\)')
    values = re.findall(pattern, source)
    if len(values) != 1:
        raise AssertionError('Expected one production navigation preference default')
    return values[0]


def normalization(source, marker):
    source = source[source.index(marker):]
    pattern = (r'(?:RemoteWebView\.)?MODE_([A-Z]+)\.equals\(mode\)\s*\?\s*'
               r'(?:RemoteWebView\.)?MODE_([A-Z]+)\s*:\s*'
               r'(?:RemoteWebView\.)?MODE_([A-Z]+)\.equals\(mode\)\s*\?\s*'
               r'(?:RemoteWebView\.)?MODE_([A-Z]+)\s*:\s*'
               r'(?:RemoteWebView\.)?MODE_([A-Z]+)\s*;')
    match = re.search(pattern, source)
    if not match:
        raise AssertionError('Unsupported production navigation normalization')
    return match.groups()


def main():
    sources = {name: (APP / (name + '.java')).read_text(encoding='utf-8-sig')
               for name in ('MainActivity', 'WebPopupController', 'MultiWindowActivity', 'RemoteWebView')}
    constants = dict(re.findall(r'\bMODE_([A-Z]+)\s*=\s*"([a-z]+)"', sources['RemoteWebView']))
    assert set(constants) == {'TV', 'CURSOR', 'SCROLL'}
    defaults = {name: preference_default(sources[name]) for name in sources if name != 'RemoteWebView'}
    rules = {
        'MainActivity': normalization(sources['MainActivity'], 'private String savedNavigationMode()'),
        'WebPopupController': normalization(sources['RemoteWebView'], 'public void setNavigationMode(String mode)'),
        'MultiWindowActivity': normalization(sources['RemoteWebView'], 'public void setNavigationMode(String mode)'),
    }
    assert 'web.setNavigationMode(savedNavigationMode());' in sources['MainActivity']
    for name in ('WebPopupController', 'MultiWindowActivity'):
        assert re.search(r'page\.setNavigationMode\(prefs\.getString\("navigation_mode",\s*'
                         r'RemoteWebView\.MODE_[A-Z]+\)\);', sources[name])
    checks = 0
    def check(value):
        nonlocal checks
        checks += 1
        if not value:
            raise AssertionError('Source-derived navigation matrix check failed: ' + str(checks))
    def effective(name, value, missing=False):
        if missing:
            value = constants[defaults[name]]
        a, a_result, b, b_result, fallback = rules[name]
        return constants[a_result if value == constants[a] else
                         b_result if value == constants[b] else fallback]
    matrix = {}
    for name in defaults:
        matrix[name] = {'missing': effective(name, None, missing=True)}
        check(matrix[name]['missing'] == constants['CURSOR'])
        for mode in ('tv', 'cursor', 'scroll'):
            actual = effective(name, mode)
            matrix[name][mode] = actual
            check(actual == mode)  # Explicit user choices must remain unchanged.
        # Existing normalization behavior for null/unknown is preserved, too.
        check(effective(name, None) == constants['TV'])
        check(effective(name, 'unsupported') == constants['TV'])
    popup = sources['WebPopupController']
    # Recreate only the original fallback in memory, leaving real files intact.
    old = re.sub(r'(prefs\.getString\("navigation_mode",\s*RemoteWebView\.MODE_)CURSOR(\))',
                 r'\g<1>TV\2', popup)
    old_default = constants[preference_default(old)]
    check(old_default == constants['TV'])
    check(old_default != matrix['MainActivity']['missing'])
    print(json.dumps({'result': 'PASS', 'checks': checks, 'matrix': matrix,
                      'old_popup_default_negative_control': 'REPRODUCED_TV_VS_CURSOR',
                      'offline_only': True, 'device_commands_executed': 0,
                      'apk_built': False,
                      'scope': 'production preference/normalization expressions; not Android input execution'}))


if __name__ == '__main__':
    main()
