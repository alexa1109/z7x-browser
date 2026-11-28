#!/usr/bin/env python3
"""Optional project-local headless Android 9 QA image; not required to build."""
import concurrent.futures
import argparse
import hashlib
from pathlib import Path
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / '.toolchain'
DOWNLOADS = TOOLS / 'downloads'
ARTIFACTS = [
    ('https://dl.google.com/android/repository/emulator-windows_x64-16970787.zip', '7599293267e61ce67423f87848ff8219da09258b', 'sdk/emulator'),
    ('https://dl.google.com/android/repository/sys-img/android/x86_64-28_r04.zip', 'd47a85c8f4e9fd57df97814ad8884eeb0f3a0ef0', 'sdk/system-images/android-28/default/x86_64'),
]
parser = argparse.ArgumentParser()
parser.add_argument('--api', choices=['28', '30'], default='28')
arguments = parser.parse_args()
if arguments.api == '30':
    ARTIFACTS[1] = ('https://dl.google.com/android/repository/sys-img/android/x86_64-30_r11.zip', '5e4de3946d46f88856c35efcc4d797b381456347', 'sdk/system-images/android-30/default/x86_64')

def provision(item):
    url, expected, relative = item
    archive = DOWNLOADS / url.rsplit('/', 1)[1]
    if not archive.exists():
        print('Downloading:', archive.name, flush=True)
        partial = archive.with_suffix('.zip.part')
        with urllib.request.urlopen(url, timeout=90) as response, partial.open('wb') as stream:
            shutil.copyfileobj(response, stream, 1024 * 1024)
        partial.replace(archive)
    h = hashlib.sha1()
    with archive.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    if h.hexdigest() != expected: raise RuntimeError('Checksum mismatch: ' + archive.name)
    target = TOOLS / relative
    if not target.exists():
        staging = TOOLS / ('unpack-' + archive.stem)
        staging.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as source: source.extractall(staging)
        children = list(staging.iterdir())
        source = children[0] if len(children) == 1 and children[0].is_dir() else staging
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(target))
        if staging.exists(): shutil.rmtree(staging)
    print('Ready:', target, flush=True)

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    list(executor.map(provision, ARTIFACTS))
