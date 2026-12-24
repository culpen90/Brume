#!/usr/bin/env python3
"""Build portable Brume packages for Linux from the pinned Tor Browser release."""

import argparse
import json
import platform
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from build import (
    APP_VERSION,
    BRAND,
    OUT,
    REVISION,
    ROOT,
    VERSION,
    checksum,
    replace_count,
    require,
    resources,
    run,
)

DIGESTS = {
    "x86_64": "8c2a2a21b697264e5e6fdd9d0646429db14672d2c0d0b4dae3b5c93dca121855",
    "aarch64": "ab682eda5be62bc0341e05973c31a5f4b04fb6d7414b5c67482d058953b61c45",
}
SOURCES = (
    "browser/app/profile/000-tor-browser.js",
    "brume/build.py",
    "brume/linux.py",
    "brume/start-brume",
    "brume/smoke.py",
    "brume/test_build.py",
    "brume/test_linux.py",
    "brume/LINUX.md",
    "brume/README.md",
    "brume/SOURCES.md",
)


def package_name(arch):
    return f"Brume-{APP_VERSION}-linux-{arch}.tar.xz"


def download(filename, target):
    args = [
        "curl",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "-fsSL",
        "--retry",
        "3",
        "--max-time",
        "900",
        "-o",
        target,
    ]
    try:
        run(*args, f"https://dist.torproject.org/torbrowser/{VERSION}/{filename}")
    except subprocess.CalledProcessError:
        base = "https://archive.torproject.org/tor-package-archive/torbrowser"
        run(*args, f"{base}/{VERSION}/{filename}")


def release(arch, archive, work):
    filename = f"tor-browser-linux-{arch}-{VERSION}.tar.xz"
    cached = OUT / filename
    if archive is None:
        archive = cached if cached.exists() else work / filename
        if archive != cached:
            download(filename, archive)
    require(checksum(archive) == DIGESTS[arch], f"Unexpected {arch} archive checksum")
    if archive == work / filename:
        archive = archive.replace(cached)
    with tarfile.open(archive, "r:xz") as source:
        source.extractall(work, filter="data")
    bundle = (work / "tor-browser").rename(work / "brume")
    browser = bundle / "Browser"
    meta = json.loads((browser / "tbb_version.json").read_bytes())
    require(
        meta == {"version": VERSION, "architecture": f"linux-{arch}", "channel": "release"},
        "Unexpected Linux release",
    )
    ini = (browser / "application.ini").read_text()
    require(f"SourceStamp={REVISION}\n" in ini, "Source and app do not match")
    print(f"Verified {arch} release checksum, architecture and source revision.", flush=True)
    return bundle


def customize(bundle):
    browser = bundle / "Browser"
    resources(browser)
    exe = browser / "firefox.real"
    old = b"\0Tor Browser\0"
    exe.write_bytes(replace_count(exe.read_bytes(), old, b"\0Brume".ljust(len(old), b"\0"), 1))
    icons = browser / "browser/chrome/icons/default"
    for icon in BRAND.glob("default*.png"):
        shutil.copyfile(icon, icons / icon.name)
    shutil.copyfile(BRAND / "content/about-logo.svg", icons / "about-logo.svg")
    shutil.copyfile(BRAND / "default32.png", browser / "icons/updater.png")
    for path in (
        bundle / "start-tor-browser.desktop",
        browser / "start-tor-browser.desktop",
        browser / "start-tor-browser",
        browser / "execdesktop",
    ):
        path.unlink()
    shutil.copyfile(ROOT / "brume/start-brume", bundle / "start-brume")
    (bundle / "start-brume").chmod(0o700)
    (browser / "Brume-Version").write_text(f"Brume {APP_VERSION} (Tor Browser {VERSION})\n")
    shutil.copyfile(ROOT / "brume/LINUX.md", bundle / "README.md")
    for path in SOURCES:
        dest = bundle / "Source" / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, dest)


def package(bundle, arch):
    stamp = int((bundle / "Browser/firefox").stat().st_mtime)

    def normalize(info):
        info.uid = info.gid = 0
        info.uname = info.gname = ""
        info.mtime = stamp
        info.mode = 0o700 if info.isdir() or info.mode & 0o100 else 0o600
        return info

    name = package_name(arch)
    path = bundle.parent / name
    with tarfile.open(path, "w:xz", preset=4) as tar:
        tar.add(bundle, arcname=bundle.name, filter=normalize)
    digest = checksum(path)
    sums = bundle.parent / f"{name}.sha256"
    sums.write_text(f"{digest}  {name}\n")
    path.replace(OUT / name)
    sums.replace(OUT / sums.name)
    print(f"{OUT / name}\nSHA-256  {digest}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    native = {"arm64": "aarch64", "AMD64": "x86_64"}.get(platform.machine(), platform.machine())
    parser.add_argument("--arch", choices=[*DIGESTS, "all"], default=native)
    parser.add_argument("--archive", type=Path, help="Local official Linux tar.xz for one CPU")
    args = parser.parse_args()
    if args.arch == "all" and args.archive:
        parser.error("--archive requires a single architecture")
    if args.arch != "all" and args.arch not in DIGESTS:
        parser.error("Select a target with --arch")
    OUT.mkdir(exist_ok=True)
    for arch in DIGESTS if args.arch == "all" else [args.arch]:
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            bundle = release(arch, args.archive, Path(tmp))
            customize(bundle)
            package(bundle, arch)


if __name__ == "__main__":
    main()
