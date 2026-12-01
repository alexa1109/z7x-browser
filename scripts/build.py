#!/usr/bin/env python3
"""Build a signed Z7X Browser APK without Gradle or network access.

Run scripts/bootstrap.py once before this script. Requires Python 3.10+ on
Windows. The project-local signing key is generated once and must be backed up
privately: Android requires the same certificate for in-place app updates.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import zipfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".toolchain"
BUILD = ROOT / "build" / "manual"
DIST = ROOT / "dist"
SDK = TOOLS / "sdk"
BUILD_TOOLS = SDK / "build-tools" / "35.0.0"
ANDROID = SDK / "platforms" / "android-35" / "android.jar"
JAVA_HOME = Path(os.environ.get("Z7X_JAVA_HOME", str(TOOLS / "jdk")))
JAVA = JAVA_HOME / "bin" / "java.exe"
JAVAC = JAVA_HOME / "bin" / "javac.exe"
KEYTOOL = JAVA_HOME / "bin" / "keytool.exe"
APP = ROOT / "app" / "src" / "main"
LIBRARIES = TOOLS / "libraries"


def run(arguments: list[str | Path], *, private: bool = False) -> str:
    args = [str(value) for value in arguments]
    display = [Path(args[0]).name] + args[1:]
    if not private:
        print("+", subprocess.list2cmdline(display), flush=True)
    environment = dict(os.environ, JAVA_HOME=str(JAVA_HOME))
    environment["JAVA_TOOL_OPTIONS"] = "-Dfile.encoding=UTF-8 -Duser.language=en -Duser.country=US"
    environment["PATH"] = str(JAVA_HOME / "bin") + os.pathsep + environment.get("PATH", "")
    process = subprocess.run(args, cwd=ROOT, env=environment, text=True,
                             encoding="utf-8", errors="replace",
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if process.stdout:
        print(process.stdout, end="" if process.stdout.endswith("\n") else "\n", flush=True)
    if process.returncode:
        raise RuntimeError(f"{Path(args[0]).name} failed with exit code {process.returncode}")
    return process.stdout


def create_zip(destination: Path, directory: Path) -> None:
    # Stable metadata keeps the unsigned package deterministic for the same input.
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                item = zipfile.ZipInfo(path.relative_to(directory).as_posix(), (2026, 1, 1, 0, 0, 0))
                item.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(item, path.read_bytes())


def signing_identity() -> tuple[Path, Path]:
    folder = ROOT / "signing"
    folder.mkdir(exist_ok=True)
    key = folder / "z7x-release.jks"
    password_file = folder / "password.txt"
    if key.exists() and not password_file.exists():
        raise RuntimeError("Signing keystore exists but signing/password.txt is missing. Restore the existing password; do not replace the signing key.")
    if not key.exists() and (password_file.exists() or any(DIST.glob("Z7X-Browser-v*.apk"))):
        raise RuntimeError("A prior release or password exists but its signing keystore is missing. Restore the original signing/z7x-release.jks before building an update; refusing to silently create an incompatible signing identity.")
    if not key.exists():
        password = secrets.token_urlsafe(36)
        password_file.write_text(password, encoding="ascii")
        print("Generating a persistent local release signing key (not a debug certificate).", flush=True)
        run([KEYTOOL, "-genkeypair", "-keystore", key, "-storetype", "JKS",
             "-storepass:file", password_file, "-keypass:file", password_file,
             "-alias", "z7x-release", "-keyalg", "RSA", "-keysize", "3072",
             "-validity", "10000", "-dname", "CN=Z7X Browser Release,OU=Independent Android Application,O=Z7X Browser,C=CN"], private=True)
    return key, password_file


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="1.3.4")
    parser.add_argument("--version-code", type=int, default=15)
    args = parser.parse_args()
    for path in [JAVA, JAVAC, KEYTOOL, ANDROID, BUILD_TOOLS / "aapt2.exe", LIBRARIES / "webkit" / "classes.jar"]:
        if not path.exists():
            raise RuntimeError(f"Missing tool/dependency: {path}. Run scripts/bootstrap.py first.")
    if not (APP / "AndroidManifest.xml").exists():
        raise RuntimeError("app/src/main/AndroidManifest.xml is not present yet.")
    if BUILD.exists():
        shutil.rmtree(BUILD)
    for directory in [BUILD, BUILD / "generated", BUILD / "classes", BUILD / "dex", DIST]:
        directory.mkdir(parents=True, exist_ok=True)
    resources = BUILD / "resources.zip"
    run([BUILD_TOOLS / "aapt2.exe", "compile", "--dir", APP / "res", "-o", resources])
    resource_apk = BUILD / "resources.apk"
    command = [BUILD_TOOLS / "aapt2.exe", "link", "-o", resource_apk,
               "--manifest", APP / "AndroidManifest.xml", "-I", ANDROID,
               "--java", BUILD / "generated", "--min-sdk-version", "21",
               "--target-sdk-version", "35", "--version-code", str(args.version_code),
               "--version-name", args.version, resources]
    if (APP / "assets").exists():
        command += ["-A", APP / "assets"]
    run(command)
    dependency_jars = [LIBRARIES / name / "classes.jar" for name in ["webkit", "annotation", "annotation-experimental"]]
    shared_sources = ROOT / "shared" / "src"
    sources = (sorted((APP / "java").rglob("*.java"))
               + (sorted(shared_sources.rglob("*.java")) if shared_sources.exists() else [])
               + sorted((BUILD / "generated").rglob("*.java")))
    if not sources:
        raise RuntimeError("No Java source files found.")
    # A javac argument file handles spaces and Windows command-line length limits.
    source_list = BUILD / "sources.txt"
    source_list.write_text("\n".join('"' + path.as_posix() + '"' for path in sources), encoding="utf-8")
    run([JAVAC, "-encoding", "UTF-8", "-source", "8", "-target", "8", "-Xlint:-options",
         "-bootclasspath", str(ANDROID) + os.pathsep + str(BUILD_TOOLS / "core-lambda-stubs.jar"), "-classpath", os.pathsep.join(str(path) for path in dependency_jars),
         "-d", BUILD / "classes", "@" + str(source_list)])
    app_jar = BUILD / "application.jar"
    create_zip(app_jar, BUILD / "classes")
    # AndroidX uses reflection to speak with the device's Chromium WebView. Keep
    # its published boundary interface names and signatures exactly intact.
    official_rules = (LIBRARIES / "webkit" / "proguard.txt").read_text(encoding="utf-8")
    rules = BUILD / "r8-rules.pro"
    rules.write_text(official_rules + "\n" + "\n".join([
        "-dontobfuscate",
        "-keepattributes Signature,InnerClasses,EnclosingMethod,*Annotation*",
        "-keep public class com.lantern.tvbrowser.** { *; }",
        "-keep public class com.lantern.net.** { *; }",
        "-keep class ** extends android.app.Activity { *; }",
        "-keepclassmembers class * { @android.webkit.JavascriptInterface <methods>; }",
        # These optional APIs belong only to unused WebViewAssetLoader and
        # annotations. R8 removes their callers; none appear in the final DEX.
        "-dontwarn androidx.core.**",
        "-dontwarn kotlin.**",
        "-dontwarn org.jetbrains.annotations.**",
        "-printmapping " + (BUILD / "mapping.txt").as_posix(),
    ]) + "\n", encoding="utf-8")
    run([JAVA, "-cp", BUILD_TOOLS / "lib" / "d8.jar", "com.android.tools.r8.R8",
         "--release", "--min-api", "21", "--lib", ANDROID, "--pg-conf", rules,
         "--output", BUILD / "dex", app_jar, *dependency_jars])
    unsigned = BUILD / "unsigned.apk"
    shutil.copy2(resource_apk, unsigned)
    with zipfile.ZipFile(unsigned, "a", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((BUILD / "dex").glob("classes*.dex")):
            item = zipfile.ZipInfo(path.name, (2026, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(item, path.read_bytes())
    aligned = BUILD / "aligned.apk"
    run([BUILD_TOOLS / "zipalign.exe", "-f", "-p", "4", unsigned, aligned])
    key, password_file = signing_identity()
    output = DIST / f"Z7X-Browser-v{args.version}.apk"
    signer = [JAVA, "-jar", BUILD_TOOLS / "lib" / "apksigner.jar"]
    run(signer + ["sign", "--ks", key, "--ks-key-alias", "z7x-release",
                  "--ks-pass", "file:" + str(password_file),
                  "--v1-signing-enabled", "true", "--v2-signing-enabled", "true", "--v3-signing-enabled", "true",
                  "--out", output, aligned], private=True)
    signature = run(signer + ["verify", "--verbose", "--print-certs", output])
    badging = run([BUILD_TOOLS / "aapt.exe", "dump", "badging", output])
    run([BUILD_TOOLS / "zipalign.exe", "-c", "-p", "4", output])
    sha256 = hashlib.sha256(output.read_bytes()).hexdigest()
    (DIST / (output.name + ".sha256")).write_text(sha256 + "  " + output.name + "\n", encoding="ascii")
    (DIST / "build-verification.txt").write_text(signature + "\n" + badging + "\nSHA-256: " + sha256 + "\n", encoding="utf-8")
    print(f"\nBuilt and verified: {output}\nSHA-256: {sha256}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BUILD FAILED:", exc, file=sys.stderr)
        sys.exit(1)
