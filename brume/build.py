#!/usr/bin/env python3
"""Assemble the Mac fork from edited sources and pinned Tor Browser artifacts."""

import argparse
import contextlib
import hashlib
import plistlib
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "obj-brume"
APP_VERSION = "1.1.0-beta.1"
RELEASE_VERSION, _, BETA = APP_VERSION.partition("-beta.")
SHORT_BUILD = APP_VERSION.replace("-beta.", "b")
IDENTIFIER = "io.github.culpen90.brume"
MIN_MACOS = "14.0"
BUILD = Path.home() / "Library/Caches" / IDENTIFIER / "build"
PRODUCT = f"Brume-{APP_VERSION}-macOS-universal"
BRAND = ROOT / "browser/branding/tb-release"
HOME = ROOT / "browser/components/abouttor/content"
MEETING = (
    ".dockerignore",
    "Dockerfile",
    "README.md",
    "Start.cmd",
    "Start.command",
    "compose.yaml",
    "desktop.py",
    "gateway.py",
    "policies.json",
    "room.py",
    "start.py",
    "tor.sh",
    "torrc",
    "client/index.html",
    "client/viewer.css",
    "client/viewer.js",
    "tests/media.html",
    "tests/test_media.py",
    "tests/test_room.py",
)
SEARCH = ROOT / "toolkit/components/search/content"
VERSION = "16.0.4"
REVISION = "a2bc39eae8c51682d01c390fee3991c097e76e17"
SHA256 = "9c545d60f154ee33f84d293edb026af053a1ed4ef74a5d6a3d5f0b7e479c7ca1"
DMG = f"tor-browser-macos-{VERSION}.dmg"
REQUIREMENT = (
    'anchor apple generic and identifier "org.torproject.torbrowser" '
    'and certificate leaf[subject.OU] = "MADPSAYN6T"'
)


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def checksum(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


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


@contextlib.contextmanager
def release(image):
    if image is None:
        image = OUT / DMG
        if not image.is_file():
            with tempfile.TemporaryDirectory(dir=OUT) as work:
                image_file = Path(work) / DMG
                download(DMG, image_file)
                require(checksum(image_file) == SHA256, "Unexpected download checksum")
                image_file.replace(image)
    require(checksum(image) == SHA256, "Unexpected Tor Browser disk image")
    with tempfile.TemporaryDirectory(dir=OUT) as mount:
        run(
            "/usr/bin/hdiutil",
            "attach",
            "-quiet",
            "-readonly",
            "-nobrowse",
            "-mountpoint",
            mount,
            image,
        )
        try:
            original = Path(mount) / "Tor Browser.app"
            run(
                "/usr/bin/codesign", "--verify", "--deep", "--strict", "-R=" + REQUIREMENT, original
            )
            ini = (original / "Contents/Resources/application.ini").read_text()
            require(f"SourceStamp={REVISION}\n" in ini, "Source and app do not match")
            yield original
        finally:
            run("/usr/bin/hdiutil", "detach", "-quiet", mount)


def replace_count(data, old, new, count):
    require(data.count(old) == count, f"Unexpected number of occurrences of {old!r}")
    return data.replace(old, new)


def native_identity(contents):
    # The release has a system and a portable data path in each architecture.
    source = (ROOT / "toolkit/xre/nsXREDirProvider.cpp").read_text()
    portable = (ROOT / "mozconfig-macos").read_text()
    folder = re.search(r"--with-relative-data-dir=\.\./([\w-]+)/Browser", portable)[1]
    require(f'AppendNative("{folder}"_ns)' in source, "Profile location mismatch")
    old = b"TorBrowser-Data"
    new = folder.encode("ascii")
    require(len(new) == len(old) and new != old, "Invalid profile folder")
    xul = contents / "MacOS/XUL"
    data = xul.read_bytes()
    for prefix, suffix in [(b"\0", b"\0Browser\0"), (b"../", b"/Browser\0")]:
        data = replace_count(data, prefix + old + suffix, prefix + new + suffix, 2)
    require(old not in data, "Unexpected shared profile reference")
    xul.write_bytes(data)
    del data
    exe = contents / "MacOS/firefox"
    old_name = b"\0Firefox\0Tor Browser\0"
    new_name = b"\0Firefox\0Brume\0".ljust(len(old_name), b"\0")
    exe.write_bytes(replace_count(exe.read_bytes(), old_name, new_name, 2))


def preferences(data, *, windows):
    source = (ROOT / "browser/app/profile/000-tor-browser.js").read_text(encoding="utf-8")
    source = re.sub(
        r"#ifdef XP_UNIX\n(.*?)#else\n(.*?)#endif",
        r"\2" if windows else r"\1",
        source,
        flags=re.DOTALL,
    )
    for name in [
        "network.proxy.socks_port",
        "extensions.torlauncher.control_port",
        "extensions.torlauncher.socks_port_use_ipc",
        "extensions.torlauncher.control_port_use_ipc",
        "torbrowser.settings.quickstart.enabled",
        "extensions.torlauncher.prompt_at_startup",
    ]:
        pattern = rb'pref\("' + re.escape(name.encode()) + rb'", (?:true|false|\d+)\);'
        (current,) = re.findall(pattern, data)
        (modified,) = re.findall(pattern, source.encode())
        data = replace_count(data, current, modified, 1)
    return data


def localized_branding(data, filename):
    text = data.decode()
    for line in (BRAND / "locales/en-US" / filename).read_text(encoding="utf-8").splitlines():
        if line.startswith(("brand", "-brand-", "-vendor-")) and "=" in line:
            key = line.split("=")[0].strip()
            text = re.sub(rf"^{key}\s*=.*$", line, text, flags=re.MULTILINE)
    return text.encode()


def repack(path, files, *, browser=False, windows=False):
    remaining = dict(files)
    temporary = path.with_suffix(".new")
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(temporary, "w") as dest:
        first = src.infolist()[0]

        def write(name, data):
            entry = zipfile.ZipInfo(name, first.date_time)
            entry.create_system = first.create_system
            dest.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=5)

        for name in src.namelist():
            if name in remaining:
                data = remaining.pop(name).read_bytes()
            else:
                data = src.read(name)
            if browser and name == "defaults/preferences/000-tor-browser.js":
                data = preferences(data, windows=windows)
            if browser and name.endswith(("/branding/brand.ftl", "/branding/brand.properties")):
                data = localized_branding(data, Path(name).name)
            write(name, data)
        for name, asset in remaining.items():
            require(asset.name in {"coast.svg", "bing.svg"}, f"Missing release resource {name}")
            write(name, asset.read_bytes())
    temporary.replace(path)


def meeting_archive(path):
    with zipfile.ZipFile(path, "w") as archive:
        for name in MEETING:
            entry = zipfile.ZipInfo("Brume Meeting/" + name)
            entry.create_system = 3
            executable = name in {"start.py", "Start.command"}
            entry.external_attr = (0o100755 if executable else 0o100644) << 16
            data = (ROOT / "brume/meeting" / name).read_bytes().replace(b"\r\n", b"\n")
            if name.endswith(".cmd"):
                data = data.replace(b"\n", b"\r\n")
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)


def resources(res, *, windows=False):
    search = {
        f"chrome/toolkit/content/global/search/{item}": SEARCH / item
        for item in [
            "base-browser-search-engine-icons.json",
            "base-browser-search-engines.json",
            "bing.svg",
        ]
    }
    search["chrome/torbutton/locale/en-US/settings.properties"] = (
        ROOT / "toolkit/torbutton/chrome/locale/en-US/settings.properties"
    )
    search["moz-src/browser/components/torconnect/TorConnectChild.sys.mjs"] = (
        ROOT / "browser/components/torconnect/TorConnectChild.sys.mjs"
    )
    repack(res / "omni.ja", search)
    chrome = "chrome/browser/content"
    files = {
        f"{chrome}/browser/abouttor/{item}": HOME / item
        for item in ["aboutTor.css", "aboutTor.html", "aboutTor.js", "coast.svg"]
    }
    files[f"{chrome}/browser/torconnect/aboutTorConnect.css"] = (
        ROOT / "browser/components/torconnect/content/aboutTorConnect.css"
    )
    files["modules/URILoadingHelper.sys.mjs"] = ROOT / "browser/modules/URILoadingHelper.sys.mjs"
    files[f"{chrome}/browser/aboutDialog.js"] = ROOT / "browser/base/content/aboutDialog.js"
    for item in [
        "about-logo.svg",
        "about-logo-small.svg",
        "about-wordmark.svg",
        "about-logo.png",
        "about-logo@2x.png",
        "aboutDialog.css",
    ]:
        files[f"{chrome}/branding/{item}"] = BRAND / "content" / item
    for size in (16, 32, 48, 64, 128, 256):
        files[f"{chrome}/branding/icon{size}.png"] = BRAND / f"default{size}.png"
    repack(res / "browser/omni.ja", files, browser=True, windows=windows)
    shutil.copyfile(ROOT / "brume/policies.json", res / "distribution/policies.json")
    shutil.copyfile(ROOT / "brume/SOURCES.md", res / "Brume-Sources.md")
    meeting_archive(res / "Brume-Meeting-Helper.zip")
    ini = res / "application.ini"
    ini.write_bytes(ini.read_bytes().replace(b"=Tor Browser\n", b"=Brume\n"))


def mac_resources(res):
    resources(res)
    shutil.copyfile(BRAND / "firefox.icns", res / "firefox.icns")
    strings = res / "en.lproj/InfoPlist.strings"
    text = strings.read_text(encoding="utf-16")
    strings.write_text(text.replace("Tor Browser", "Brume"), encoding="utf-16")


def metadata(contents):
    info = contents / "Info.plist"
    plist = plistlib.loads(info.read_bytes())
    for key, value in plist.items():
        if isinstance(value, str) and key != "NSHumanReadableCopyright":
            plist[key] = value.replace("Tor Browser", "Brume")
    plist["CFBundleIdentifier"] = IDENTIFIER
    plist["CFBundleDisplayName"] = "Brume"
    plist["CFBundleSignature"] = "????"
    plist["CFBundleShortVersionString"] = RELEASE_VERSION
    plist["CFBundleVersion"] = SHORT_BUILD
    plist["BrumeVersion"] = APP_VERSION
    plist["BrumeBaseVersion"] = VERSION
    plist["LSMinimumSystemVersion"] = MIN_MACOS
    plist.pop("SMPrivilegedExecutables", None)
    info.write_bytes(plistlib.dumps(plist))
    (contents / "PkgInfo").write_bytes(b"APPL????")
    # The upstream notarization ticket only applies to the original bundle.
    (contents / "CodeResources").unlink(missing_ok=True)


def library_hashes(contents):
    mac = contents / "MacOS"
    libraries = [
        mac / "XUL",
        *sorted(mac.glob("*.dylib")),
        contents / "Frameworks/ChannelPrefs.framework",
    ]
    hashes = []
    for path in libraries:
        for arch in ("arm64", "x86_64"):
            info = subprocess.check_output(
                ["/usr/bin/codesign", "-d", "--arch", arch, "-vvv", path],
                stderr=subprocess.STDOUT,
                text=True,
            )
            match = re.search(r"^CDHash=([0-9a-f]{40})$", info, re.MULTILINE)
            require(match, f"Missing code directory hash for {path} on {arch}")
            hashes.append(bytes.fromhex(match[1]))
    return hashes


def sign_app(staging, identity):
    contents = staging / "Contents"
    mac = contents / "MacOS"
    sign = [
        "/usr/bin/codesign",
        "--force",
        "--sign",
        identity,
        "--timestamp=none",
        "--options",
        "runtime",
    ]
    run(*sign, mac / "XUL")
    if identity != "-":
        for library in [
            *sorted(mac.glob("*.dylib")),
            contents / "Frameworks/ChannelPrefs.framework",
        ]:
            run(*sign, library)

    # Ad hoc signatures have no team ID. Pin the bundled libraries for both
    # architectures and allow system-protected code such as Rosetta translations.
    with tempfile.TemporaryDirectory() as temp:
        constraint = Path(temp) / "libraries.coderequirement"
        allowed = {"cdhash": {"$in": library_hashes(contents)}, "is-sip-protected": True}
        constraint.write_bytes(plistlib.dumps({"$or": allowed}))
        entitlements = Path(temp) / "entitlements.plist"
        for target in [
            mac / "plugin-container.app",
            mac / "gpu-helper.app",
            mac / "media-plugin-helper.app",
            staging,
        ]:
            raw = subprocess.check_output(
                ["/usr/bin/codesign", "-d", "--entitlements", "-", "--xml", target],
                stderr=subprocess.DEVNULL,
            )
            rights = plistlib.loads(raw) if raw else {}
            if identity == "-":
                rights["com.apple.security.cs.disable-library-validation"] = True
            entitlements.write_bytes(plistlib.dumps(rights))
            run(
                *sign,
                "--library-constraint",
                constraint,
                "--enforce-constraint-validity",
                "--entitlements",
                entitlements,
                target,
            )
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", staging)


def build(image, identity, archive):
    OUT.mkdir(exist_ok=True)
    BUILD.mkdir(mode=0o700, parents=True, exist_ok=True)
    app = BUILD / "Brume.app"
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        staging = Path(tmp) / app.name
        with release(image) as original:
            print("Verified upstream checksum, signing identity and source revision.", flush=True)
            run("/usr/bin/ditto", "--norsrc", original, staging)
        contents = staging / "Contents"
        metadata(contents)
        mac_resources(contents / "Resources")
        native_identity(contents)
        sign_app(staging, identity)
        if archive:
            result = Path(tmp) / f"{PRODUCT}.zip"
            run("/usr/bin/ditto", "-c", "-k", "--keepParent", staging, result)
            result.replace(OUT / result.name)
            print(OUT / result.name)
        if app.exists():
            require(
                plistlib.loads((app / "Contents/Info.plist").read_bytes())["CFBundleIdentifier"]
                == IDENTIFIER,
                "Unexpected output app",
            )
            app.rename(Path(tmp) / "previous.app")
        staging.rename(app)
        run("/usr/bin/codesign", "--verify", "--deep", "--strict", app)
    print(app)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dmg", type=Path, help="Use an already downloaded official image")
    parser.add_argument(
        "--identity",
        default="-",
        help="Use a local Mac signing identity instead of the default ad hoc signature",
    )
    parser.add_argument("--zip", action="store_true", help="Also write a ZIP to obj-brume")
    args = parser.parse_args()
    build(args.dmg, args.identity, args.zip)
