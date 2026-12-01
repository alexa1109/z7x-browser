#!/usr/bin/env python3
"""Build a fixture-only, release-signed instrumentation APK; never installs it."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
from pathlib import Path
import re
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests" / "android-hold"
OUTPUT = ROOT / "build" / "key-hold-qa"


def certificate(text: str) -> str:
    values = re.findall(r"Signer #1 certificate SHA-256 digest:\s*([0-9a-fA-F]+)", text)
    if len(values) != 1:
        raise RuntimeError("Cannot identify exactly one primary signer certificate")
    return values[0].lower()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-apk", type=Path, default=ROOT / "dist" / "Z7X-Browser-v1.3.4.apk",
                        help="Release APK whose signing certificate must match the QA APK")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("browser_manual_build", ROOT / "scripts" / "build.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load existing manual toolchain")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    key = ROOT / "signing" / "z7x-release.jks"
    password = ROOT / "signing" / "password.txt"
    required = [build.JAVA, build.JAVAC, build.ANDROID, build.BUILD_TOOLS / "aapt2.exe",
                build.BUILD_TOOLS / "zipalign.exe", build.BUILD_TOOLS / "lib" / "d8.jar",
                build.BUILD_TOOLS / "lib" / "apksigner.jar", key, password, args.target_apk]
    for path in required:
        if not path.is_file():
            raise RuntimeError(f"Missing required existing tool, release APK or signing file: {path}")
    # Never create/replace a signing identity. Target may be non-debuggable.
    signer = [build.JAVA, "-jar", build.BUILD_TOOLS / "lib" / "apksigner.jar"]
    target_cert = certificate(build.run(signer + ["verify", "--print-certs", args.target_apk]))
    work = OUTPUT / "work"
    if work.exists():
        if work.resolve().parent != OUTPUT.resolve():
            raise RuntimeError("Unexpected work path")
        shutil.rmtree(work)
    for path in [OUTPUT, work, work / "classes", work / "dex"]:
        path.mkdir(parents=True, exist_ok=True)
    resource_apk = work / "resources.apk"
    build.run([build.BUILD_TOOLS / "aapt2.exe", "link", "-o", resource_apk,
               "--manifest", SOURCE / "AndroidManifest.xml", "-I", build.ANDROID,
               "--min-sdk-version", "21", "--target-sdk-version", "28"])
    build.run([build.JAVAC, "-encoding", "UTF-8", "-source", "8", "-target", "8",
               "-Xlint:-options", "-bootclasspath", str(build.ANDROID) + build.os.pathsep
               + str(build.BUILD_TOOLS / "core-lambda-stubs.jar"), "-d", work / "classes",
               *sorted(SOURCE.glob("*.java"))])
    app_jar = work / "qa.jar"
    build.create_zip(app_jar, work / "classes")
    build.run([build.JAVA, "-cp", build.BUILD_TOOLS / "lib" / "d8.jar",
               "com.android.tools.r8.D8", "--release", "--min-api", "21",
               "--lib", build.ANDROID, "--output", work / "dex", app_jar])
    unsigned = work / "unsigned.apk"
    shutil.copy2(resource_apk, unsigned)
    with zipfile.ZipFile(unsigned, "a", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((work / "dex").glob("classes*.dex")):
            archive.write(path, path.name)
    aligned = work / "aligned.apk"
    build.run([build.BUILD_TOOLS / "zipalign.exe", "-f", "-p", "4", unsigned, aligned])
    apk = OUTPUT / "Lantern-KeyHold-QA.apk"
    build.run(signer + ["sign", "--ks", key, "--ks-key-alias", "z7x-release",
                       "--ks-pass", "file:" + str(password), "--v1-signing-enabled", "true",
                       "--v2-signing-enabled", "true", "--v3-signing-enabled", "true",
                       "--out", apk, aligned], private=True)
    qa_cert = certificate(build.run(signer + ["verify", "--verbose", "--print-certs", apk]))
    if qa_cert != target_cert:
        apk.unlink()
        raise RuntimeError("QA and target APK certificates differ; QA output removed")
    build.run([build.BUILD_TOOLS / "zipalign.exe", "-c", "-p", "4", apk])
    print(f"Built same-certificate instrumentation APK (not installed): {apk}")
    print("SHA-256: " + hashlib.sha256(apk.read_bytes()).hexdigest())
    print("Private QA output under ignored build/ only; never include it in releases.")


if __name__ == "__main__":
    main()
