#!/usr/bin/env python3
"""Offline, isolated build of the disposable native MediaCodec QA package.

Never invokes adb, the production builder, or a production signing identity.
All generated files, including the disposable signing key, are private build files.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests" / "android-native-codec-probe"
OUT = ROOT / "build" / "private" / "native-codec-probe"
BT = ROOT / ".toolchain" / "sdk" / "build-tools" / "35.0.0"
ANDROID = ROOT / ".toolchain" / "sdk" / "platforms" / "android-35" / "android.jar"
JDK = Path(os.environ.get("Z7X_JAVA_HOME", str(ROOT / ".toolchain" / "jdk")))
JAVA, JAVAC, KEYTOOL = (JDK / "bin" / (name + ".exe") for name in ("java", "javac", "keytool"))
PACKAGE = "com.lantern.nativecodecprobe"


class BuildError(Exception):
    pass


def run(stage: str, args: list[Path | str]) -> str:
    environment = dict(os.environ, JAVA_HOME=str(JDK))
    environment["PATH"] = str(JDK / "bin") + os.pathsep + environment.get("PATH", "")
    environment["JAVA_TOOL_OPTIONS"] = "-Dfile.encoding=UTF-8 -Duser.language=en -Duser.country=US"
    result = subprocess.run([str(v) for v in args], cwd=ROOT, env=environment,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", timeout=180)
    if result.returncode:
        # Tool output can include file paths or signing material: do not publish it.
        raise BuildError(stage + "_failed")
    return result.stdout


def archive_tree(path: Path, tree: Path) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for source in sorted(tree.rglob("*")):
            if source.is_file():
                entry = zipfile.ZipInfo(source.relative_to(tree).as_posix(), (2026, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, source.read_bytes())


def build() -> dict:
    required = {
        "java": JAVA, "javac": JAVAC, "keytool": KEYTOOL, "android35": ANDROID,
        "aapt2": BT / "aapt2.exe", "aapt": BT / "aapt.exe", "zipalign": BT / "zipalign.exe",
        "lambda_stubs": BT / "core-lambda-stubs.jar", "d8": BT / "lib" / "d8.jar",
        "apksigner": BT / "lib" / "apksigner.jar",
    }
    missing = sorted(name for name, path in required.items() if not path.is_file())
    if missing:
        return {"result": "ERROR", "reason": "toolchain_missing", "missing": missing}
    if not all((SOURCE / name).is_file() for name in ("NativeProbeActivity.java", "AndroidManifest.xml")):
        raise BuildError("source_missing")
    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / "work"
    if work.exists():
        # Resolve and constrain the only recursive deletion performed by this builder.
        if work.resolve().parent != OUT.resolve():
            raise BuildError("unsafe_work_path")
        shutil.rmtree(work)
    for folder in (work, work / "classes", work / "dex"):
        folder.mkdir(exist_ok=True)
    resources = work / "resources.apk"
    run("resources", [BT / "aapt2.exe", "link", "-o", resources, "--manifest",
                      SOURCE / "AndroidManifest.xml", "-I", ANDROID])
    run("compile", [JAVAC, "-encoding", "UTF-8", "-source", "8", "-target", "8",
                    "-Xlint:-options", "-bootclasspath", str(ANDROID) + os.pathsep + str(BT / "core-lambda-stubs.jar"),
                    "-d", work / "classes", SOURCE / "NativeProbeActivity.java"])
    classes = work / "classes.jar"
    archive_tree(classes, work / "classes")
    run("dex", [JAVA, "-cp", BT / "lib" / "d8.jar", "com.android.tools.r8.D8",
                "--min-api", "26", "--lib", ANDROID, "--output", work / "dex", classes])
    dex_files = sorted((work / "dex").glob("classes*.dex"))
    if not dex_files:
        raise BuildError("dex_missing")
    data = b"\n".join(p.read_bytes() for p in dex_files)
    expected = (b"Landroid/media/MediaCodec;", b"Lcom/lantern/nativecodecprobe/NativeProbeActivity;", b"createByCodecName", b"updateTexImage", b"eglCreatePbufferSurface")
    forbidden = (b"Landroid/webkit/WebView;", b"RemoteWebView", b"lanternTvFocus", b"evaluateJavascript", b"addJavascriptInterface",
                 b"javascript:", b"com/lantern/tvbrowser", b"com.lantern.tvbrowser")
    if not all(token in data for token in expected) or any(token in data for token in forbidden):
        raise BuildError("dex_isolation_failed")
    unsigned = work / "unsigned.apk"
    shutil.copy2(resources, unsigned)
    with zipfile.ZipFile(unsigned, "a", compression=zipfile.ZIP_DEFLATED) as archive:
        for dex in dex_files:
            entry = zipfile.ZipInfo(dex.name, (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, dex.read_bytes())
    aligned = work / "aligned.apk"
    run("align", [BT / "zipalign.exe", "-f", "-p", "4", unsigned, aligned])
    key, password = OUT / "temporary-qa.jks", OUT / "temporary-qa-password.txt"
    if key.exists() != password.exists():
        raise BuildError("temporary_identity_incomplete")
    if not key.exists():
        password.write_text(secrets.token_urlsafe(36) + "\n", encoding="ascii")
        run("temporary_key", [KEYTOOL, "-genkeypair", "-keystore", key, "-storetype", "JKS",
                              "-storepass:file", password, "-keypass:file", password, "-alias", "qa",
                              "-keyalg", "RSA", "-keysize", "2048", "-validity", "30",
                              "-dname", "CN=Disposable Native Codec Probe QA,O=Local QA,C=CN"])
    apk = OUT / "native-codec-1.0-qa.apk"
    signer = [JAVA, "-jar", BT / "lib" / "apksigner.jar"]
    run("sign", signer + ["sign", "--ks", key, "--ks-key-alias", "qa", "--ks-pass", "file:" + str(password),
                          "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
                          "--v3-signing-enabled", "true", "--out", apk, aligned])
    signature = run("verify_signature", signer + ["verify", "--verbose", "--print-certs", apk])
    badging = run("verify_package", [BT / "aapt.exe", "dump", "badging", apk])
    run("verify_alignment", [BT / "zipalign.exe", "-c", "-p", "4", apk])
    if not ("package: name='com.lantern.nativecodecprobe' versionCode='1' versionName='1.0-qa'" in badging
            and "sdkVersion:'26'" in badging and "targetSdkVersion:'35'" in badging):
        raise BuildError("package_metadata_mismatch")
    match = re.search(r"certificate SHA-256 digest:\s*([0-9a-f]{64})", signature, re.I)
    if not match:
        raise BuildError("certificate_digest_missing")
    result = {"result": "PASS", "package": PACKAGE, "version_name": "1.0-qa", "version_code": 1,
              "min_sdk": 26, "target_sdk": 35, "independent_native_mediacodec": True,
              "apk": apk.relative_to(ROOT).as_posix(), "apk_bytes": apk.stat().st_size,
              "apk_sha256": hashlib.sha256(apk.read_bytes()).hexdigest(),
              "certificate_sha256": match[1].lower(), "static_isolation": "PASS",
              "signature_verified": True, "alignment_verified": True,
              "sources_sha256": {name: hashlib.sha256((SOURCE / name).read_bytes()).hexdigest()
                                 for name in ("NativeProbeActivity.java", "AndroidManifest.xml")}}
    (OUT / "build-verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (OUT / (apk.name + ".sha256")).write_text(result["apk_sha256"] + "  " + apk.name + "\n", encoding="ascii")
    return result


if __name__ == "__main__":
    try:
        outcome = build()
    except BuildError as exc:
        outcome = {"result": "ERROR", "reason": str(exc)}
    except subprocess.TimeoutExpired:
        outcome = {"result": "ERROR", "reason": "tool_timeout"}
    except Exception:
        outcome = {"result": "ERROR", "reason": "unexpected_build_error"}
    print(json.dumps(outcome, ensure_ascii=True))
    raise SystemExit(0 if outcome["result"] == "PASS" else 1)
