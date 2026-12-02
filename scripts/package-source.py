#!/usr/bin/env python3
"""Create a public source/documentation archive from an allowlist."""
from pathlib import Path
import argparse
import hashlib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOP = {'.gitignore', 'README.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md',
       'CHANGELOG.md', 'toolchain.txt', 'build.gradle', 'settings.gradle', 'gradle.properties'}
FOLDERS = ('app/src', 'shared/src', 'proxy/src', 'scripts', 'tests')
PUBLIC_DOCS = ('README.md', 'CHANGELOG.md', 'THIRD_PARTY_NOTICES.md', 'docs/QA.md',
               'docs/MEDIA-RELIABILITY.md',
               'docs/TESTS.md', 'docs/RUNTIME-TESTS.md', 'docs/runtime-api30-results.json',
               'docs/GOOGLE-SYNC.md', 'docs/UPGRADING.md', 'docs/PC-CAST.md', 'proxy/README.md',
               'docs/BROWSER-FEATURES.md', 'docs/FLCLASH-NETWORK.md',
               'docs/PROXY-1.3.0-QA.md', 'docs/PROXY-DEVICE-VALIDATION.md')
PUBLIC_DOC_DIRS = ('docs/screenshots',)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', default='1.3.7')
    args = parser.parse_args()
    files = [ROOT / name for name in TOP if (ROOT / name).is_file()]
    if (ROOT / 'app/build.gradle').is_file(): files.append(ROOT / 'app/build.gradle')
    if (ROOT / 'proxy/build.gradle').is_file(): files.append(ROOT / 'proxy/build.gradle')
    for name in FOLDERS:
        files.extend(p for p in (ROOT / name).rglob('*') if p.is_file()
                     and '__pycache__' not in p.parts and p.suffix not in ('.pyc', '.jks', '.keystore'))
    files.extend(ROOT / name for name in PUBLIC_DOCS if (ROOT / name).is_file())
    for name in PUBLIC_DOC_DIRS:
        folder = ROOT / name
        if folder.is_dir(): files.extend(p for p in folder.rglob('*') if p.is_file())
    out = ROOT / 'dist' / f'Z7X-Browser-v{args.version}-source.zip'
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(set(files)):
            relative = file.relative_to(ROOT)
            assert not any(part in ('signing', '.toolchain', 'build', 'dist', '.git', 'qa-1.1.1') for part in relative.parts)
            assert not relative.as_posix().startswith(('docs/DEVICE-', 'docs/NAVIGATION-'))
            archive.write(file, 'z7x-browser/' + relative.as_posix())
    with zipfile.ZipFile(out) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert not any('/signing/' in n or n.endswith(('.jks', '.keystore', 'password.txt')) for n in names)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(out.suffix + '.sha256').write_text(digest + '  ' + out.name + '\n', encoding='ascii')
    print(f'{out}\n{len(names)} public source/documentation files; private signing key, device records and tools excluded.\nSHA-256 {digest}')

if __name__ == '__main__':
    main()
