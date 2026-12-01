#!/usr/bin/env python3
"""Build temporary input and same-signature, read-only scheduler QA; no secrets."""
import importlib.util
import shutil
import zipfile

spec = importlib.util.spec_from_file_location('proxy_build', __file__.replace('build-proxy-input-qa.py', 'build-proxy.py'))
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
root = build.ROOT
out = root / 'build' / 'private' / 'proxy-input-qa'
resolved_out = out.resolve()
if (not resolved_out.is_relative_to(root.resolve())
        or not resolved_out.is_relative_to((root / 'build' / 'private').resolve())):
    raise RuntimeError('QA output must remain within build/private')
for folder in (out / 'classes', out / 'dex'):
    resolved = folder.resolve()
    if not resolved.is_relative_to(resolved_out) or resolved == resolved_out:
        raise RuntimeError('QA build cleanup target is outside its output directory')
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True, exist_ok=True)
source = root / 'tests' / 'android-proxy-input'
resources = out / 'resources.apk'
build.run([build.BT / 'aapt2.exe', 'link', '-o', resources, '--manifest', source / 'AndroidManifest.xml', '-I', build.ANDROID])
build.run([build.JAVAC, '-encoding', 'UTF-8', '-source', '8', '-target', '8', '-Xlint:-options', '-bootclasspath', build.ANDROID, '-d', out / 'classes', source / 'TextInputInstrumentation.java', source / 'ScheduledRefreshInstrumentation.java'])
jar = out / 'classes.jar'
build.zdir(jar, out / 'classes')
build.run([build.JAVA, '-cp', build.BT / 'lib' / 'd8.jar', 'com.android.tools.r8.D8', '--min-api', '26', '--lib', build.ANDROID, '--output', out / 'dex', jar])
unsigned = out / 'unsigned.apk'
shutil.copy2(resources, unsigned)
with zipfile.ZipFile(unsigned, 'a', zipfile.ZIP_DEFLATED) as archive:
    archive.write(out / 'dex' / 'classes.dex', 'classes.dex')
aligned = out / 'aligned.apk'
build.run([build.BT / 'zipalign.exe', '-f', '-p', '4', unsigned, aligned])
apk = out / 'proxy-input-qa.apk'
build.run([build.JAVA, '-jar', build.BT / 'lib' / 'apksigner.jar', 'sign', '--ks', root / 'signing' / 'z7x-release.jks', '--ks-key-alias', 'z7x-release', '--ks-pass', 'file:' + str(root / 'signing' / 'password.txt'), '--out', apk, aligned])
build.run([build.JAVA, '-jar', build.BT / 'lib' / 'apksigner.jar', 'verify', apk])
print('Built temporary proxy input QA APK')
