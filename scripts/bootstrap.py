#!/usr/bin/env python3
"""Fetch a pinned, project-local Windows Android toolchain (standard library only)."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".toolchain"
CACHE = TOOLS / "downloads"
GOOGLE = "https://dl.google.com/android/repository/"
MAVEN = "https://dl.google.com/dl/android/maven2/"
ARTIFACTS = [
    dict(name="jdk", url="https://download.java.net/java/GA/jdk21.0.2/f2283984656d49d69e91c558476027ac/13/GPL/openjdk-21.0.2_windows-x64_bin.zip", algorithm="sha256", checksum="b6c17e747ae78cdd6de4d7532b3164b277daee97c007d3eaa2b39cca99882664", destination="jdk"),
    dict(name="platform", url=GOOGLE + "platform-35_r02.zip", algorithm="sha1", checksum="0bb560a90a7a2cbd0dd8348224d518b638fe7949", destination="sdk/platforms/android-35"),
    dict(name="build-tools", url=GOOGLE + "build-tools_r35_windows.zip", algorithm="sha1", checksum="af059bb67cf7786f45ee0db85e2d24985df1b4b6", destination="sdk/build-tools/35.0.0"),
    dict(name="platform-tools", url=GOOGLE + "platform-tools_r37.0.3-win.zip", algorithm="sha1", checksum="7fea85bc18d0480bc81d3603952d666f49496e5a", destination="sdk/platform-tools"),
]
# Maven checksums below are pinned official publisher metadata; after download
# SHA-256 values are also recorded in .toolchain/artifacts.json for auditing.
LIBRARIES = [
    ("webkit", "androidx/webkit/webkit/1.12.1/webkit-1.12.1.aar", "952ea5c16ab05a40f3b95c68e38c56cdc1ef2e97"),
    ("annotation", "androidx/annotation/annotation-jvm/1.8.1/annotation-jvm-1.8.1.jar", "b8a16fe526014b7941c1debaccaf9c5153692dbb"),
    ("annotation-experimental", "androidx/annotation/annotation-experimental/1.4.1/annotation-experimental-1.4.1.aar", "7851235e2a16ce50270a74b555edaf9209b42864"),
]


def digest(path: Path, algorithm: str) -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def download(url: str, path: Path, algorithm: str, expected: str) -> None:
    if path.exists() and digest(path, algorithm) == expected:
        print("Cached:", path.name, flush=True)
        return
    partial = path.with_suffix(path.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Z7X-Browser-build/1.0"})
    print("Downloading:", path.name, flush=True)
    with urllib.request.urlopen(req, timeout=180) as response, partial.open("wb") as output:
        shutil.copyfileobj(response, output, 1024 * 1024)
    actual = digest(partial, algorithm)
    if actual.lower() != expected.lower():
        raise RuntimeError(f"Checksum mismatch for {path.name}: {actual}")
    partial.replace(path)


def provision(item: dict) -> dict:
    archive = CACHE / item["url"].rsplit("/", 1)[1]
    download(item["url"], archive, item["algorithm"], item["checksum"])
    destination = TOOLS / item["destination"]
    marker = destination / ".z7x-toolchain.json"
    if not marker.exists():
        staging = TOOLS / ("extract-" + item["name"])
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True)
        with zipfile.ZipFile(archive) as source:
            source.extractall(staging)
        children = list(staging.iterdir())
        folder = children[0] if len(children) == 1 and children[0].is_dir() else staging
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            shutil.rmtree(destination)
        shutil.move(str(folder), str(destination))
        if staging.exists():
            shutil.rmtree(staging)
        marker.write_text(json.dumps(item, indent=2), encoding="utf-8")
    return dict(item, sha256=digest(archive, "sha256"))


def provision_library(library: tuple[str, str, str]) -> dict:
    name, relative, expected = library
    url = MAVEN + relative
    archive = CACHE / relative.rsplit("/", 1)[1]
    download(url, archive, "sha1", expected)
    destination = TOOLS / "libraries" / name
    destination.mkdir(parents=True, exist_ok=True)
    if archive.suffix == ".aar":
        with zipfile.ZipFile(archive) as source:
            source.extractall(destination)
    else:
        shutil.copy2(archive, destination / "classes.jar")
    return dict(name=name, url=url, algorithm="sha1", checksum=expected, sha256=digest(archive, "sha256"))


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        sdk = list(pool.map(provision, ARTIFACTS))
        libraries = list(pool.map(provision_library, LIBRARIES))
    inventory = dict(toolchain=sdk, libraries=libraries)
    (TOOLS / "artifacts.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    print("Toolchain ready:", TOOLS)


if __name__ == "__main__":
    main()
