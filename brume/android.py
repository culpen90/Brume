#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["resvg-py==0.6.0"]
# ///
"""Assemble and sign Brume for Android using the matching Tor Browser APK."""

import argparse
import base64
import hashlib
import io
import json
import lzma
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from build import (
    APP_VERSION,
    BRAND,
    HOME,
    IDENTIFIER,
    MEETING,
    OUT,
    REVISION,
    ROOT,
    SEARCH,
    VERSION,
    checksum,
    download,
    localized_branding,
    replace_count,
    require,
    run,
)

ANDROID = ROOT / "brume/android"
UPSTREAM = "org.torproject.torbrowser"
UPSTREAM_CERT = "20061f045e737c67375c17794cfedb436a03cec6bacb7cb9f96642205ca2cec8"
BASE_NAME = f"{VERSION} (153.9.0esr)"
ABIS = {"aarch64": "arm64-v8a", "armv7": "armeabi-v7a", "x86_64": "x86_64"}
DIGESTS = {
    "aarch64": "3d451868886e53a6443605b2cee6f782c61c84343b023f9ef0eb9220a1adc00a",
    "armv7": "627a84add32a16f382f6aa8ee397463783ea2273799078a269c243434614a91c",
    "x86_64": "ba74e4847c8aafc4b5755b21295727d27496677bbb315409ddecdb1f7eaf70f2",
}
VERSION_CODE = 10001
KEY_DIR = Path.home() / ".android/brume"
OMNI = "assets/omni.ja"
PREFS = "defaults/pref/000-tor-browser.js"
SEARCH_PATH = "chrome/toolkit/content/global/search/"
SIGNATURES = {"META-INF/1.SF", "META-INF/1.RSA", "META-INF/MANIFEST.MF"}


def package_name(arch):
    return f"Brume-{APP_VERSION}-android-{arch}.apk"


def tools():
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    sdk = Path(sdk) if sdk else Path.home() / "Library/Android/sdk"
    build_tools = sdk / "build-tools/36.0.0"
    android_jar = sdk / "platforms/android-36/android.jar"
    require(
        android_jar.is_file() and build_tools.is_dir(),
        "Set ANDROID_HOME to an SDK with API 36 and Build Tools 36.0.0",
    )
    paths = [str(build_tools), os.environ["PATH"]]
    if os.environ.get("JAVA_HOME"):
        paths.insert(0, str(Path(os.environ["JAVA_HOME"]) / "bin"))
    os.environ["PATH"] = os.pathsep.join(paths)
    for name in ("apktool", "aapt2", "d8", "zipalign", "apksigner", "javac", "keytool"):
        require(shutil.which(name), f"Missing build tool: {name}")
    return android_jar


def certificate(apk):
    output = subprocess.check_output(["apksigner", "verify", "--print-certs", apk], text=True)
    (digest,) = re.findall(
        r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-f]{64})$", output, re.MULTILINE
    )
    return digest


def release(arch, local):
    name = f"tor-browser-android-{arch}-{VERSION}.apk"
    apk = local or OUT / name
    if not local and not apk.exists():
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            path = Path(tmp) / name
            download(name, path)
            require(checksum(path) == DIGESTS[arch], "Unexpected Android download")
            path.replace(apk)
    require(checksum(apk) == DIGESTS[arch], "Unexpected Tor Browser APK")
    require(certificate(apk) == UPSTREAM_CERT, "Unexpected upstream signing identity")
    with zipfile.ZipFile(apk) as src:
        dex = src.read("classes2.dex")
        require(
            REVISION.encode() in dex and BASE_NAME.encode() in dex, "Source and APK do not match"
        )
        require(f"lib/{ABIS[arch]}/libTor.so" in src.namelist(), "Wrong APK architecture")
    print(f"Verified {arch} checksum, signing certificate and source revision.", flush=True)
    return apk


def signing_key(keystore, alias, create):
    if keystore:
        require(
            not create and keystore.is_file(), "Provide an existing keystore or use --create-key"
        )
        require(os.environ.get("BRUME_KEYSTORE_PASSWORD"), "Set BRUME_KEYSTORE_PASSWORD")
        return [
            "--ks",
            keystore,
            "--ks-key-alias",
            alias,
            "--ks-pass",
            "env:BRUME_KEYSTORE_PASSWORD",
        ]
    key = KEY_DIR / "brume.p12"
    password = KEY_DIR / "password"
    if create:
        KEY_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not key.exists() and not password.exists(), "Brume signing key already exists")
        with password.open("x", encoding="ascii") as out:
            password.chmod(0o600)
            out.write(secrets.token_urlsafe(40) + "\n")
        run(
            "keytool",
            "-genkeypair",
            "-storetype",
            "PKCS12",
            "-keystore",
            key,
            "-storepass:file",
            password,
            "-alias",
            "brume",
            "-dname",
            "CN=Brume",
            "-keyalg",
            "RSA",
            "-keysize",
            "3072",
            "-validity",
            "15000",
        )
        key.chmod(0o600)
        print(f"Created an independent local key. Back up {KEY_DIR} privately.", flush=True)
    require(key.is_file() and password.is_file(), "Use --create-key once or specify --keystore")
    return ["--ks", key, "--ks-key-alias", "brume", "--ks-pass", f"file:{password}"]


def replace_file(path, old, new):
    path.write_bytes(replace_count(path.read_bytes(), old.encode(), new.encode(), 1))


def identity(project):
    manifest = project / "AndroidManifest.xml"
    replace_file(manifest, f' android:sharedUserId="{UPSTREAM}.sharedID"', "")
    replace_file(manifest, 'android:scheme="torbrowser"', 'android:scheme="brume"')
    text = manifest.read_text()
    require(f'package="{UPSTREAM}"' in text, "Wrong application ID")
    manifest.write_text(text.replace(UPSTREAM, IDENTIFIER))
    config = project / "apktool.yml"
    replace_file(config, f"versionName: {BASE_NAME}", f"versionName: {APP_VERSION}")
    text, count = re.subn(
        r"(?m)^  versionCode: \d+$", f"  versionCode: {VERSION_CODE}", config.read_text()
    )
    require(count == 1, "Missing Android version code")
    config.write_text(text)
    fenix = project / "smali/org/mozilla/fenix"
    for target in (
        "settings/quicksettings/QuickSettingsSheetDialogFragment",
        "onboarding/OnboardingFragment$$ExternalSyntheticLambda4",
    ):
        replace_file(fenix / f"{target}.smali", f'"{UPSTREAM}"', f'"{IDENTIFIER}"')
    for target in (
        "intent/ExternalDeepLinkIntentProcessor",
        "home/intent/HomeDeepLinkIntentProcessor",
        "components/NimbusComponents$$ExternalSyntheticLambda3",
    ):
        replace_file(fenix / f"{target}.smali", '"torbrowser"', '"brume"')
    replace_file(
        fenix / "components/share/SendToDevicesDialogFragment.smali",
        '"torbrowser://turn_on_sync"',
        '"brume://turn_on_sync"',
    )
    about = fenix / "settings/about/AboutFragment.smali"
    text = about.read_text()
    start = text.index(f'    const-string v9, "{BASE_NAME}"')
    end = text.index("\n    :goto_3\n", start)
    require("https://blog.torproject.org/new-" in text[start:end], "Unexpected release URL")
    about.write_text(
        text[:start]
        + '    const-string v2, "https://github.com/culpen90/Brume/releases"'
        + text[end:]
    )
    replace_file(
        about, "https://tb-manual.torproject.org/mobile-tor", "https://github.com/culpen90/Brume"
    )

    # Keep the native Scaffold and toolbar, replacing just its TorHomePage content.
    content = fenix / "home/HomeFragment$$ExternalSyntheticLambda36.smali"
    old = content.read_text()
    start = old.index(
        "    iget-object v1, v0, Lorg/mozilla/fenix/home/HomeFragment;->torCampaignViewModel"
    )
    end = old.index("\n", old.index("Lorg/mozilla/fenix/tor/TorHomePageKt;->TorHomePage(", start))
    call = (
        "    invoke-static {p1, v0, p2}, Lio/github/culpen90/brume/HomePage;->compose("
        "Landroidx/compose/foundation/layout/PaddingValues;Landroidx/fragment/app/Fragment;"
        "Landroidx/compose/runtime/Composer;)V"
    )
    content.write_text(old[:start] + call + old[end:])
    # The upstream frontend already references 65,533 methods.
    (project / "smali_classes2").mkdir()
    shutil.copyfile(ANDROID / "HomePage.smali", project / "smali_classes2/HomePage.smali")


def theme(project):
    colors = project / "res/values/colors.xml"
    text = colors.read_text()
    components = project / "smali/mozilla/components"
    for path, palette in {
        "ui/colors/NovaColors": {
            "ff180e30": "ff0b2031",
            "80180e30": "800b2031",
            "b2180e30": "b20b2031",
            "ff281d44": "ff1c3d4d",
            "ffcdb7ff": "ff8debcf",
            "ff5939a8": "ff116777",
            "ff3e2976": "ff114956",
        },
        "ui/colors/PhotonColors": {"ff321c64": "ff0b2031"},
        "compose/base/theme/AcornColorsKt": {
            "ff11042b": "ff0b2333",
            "ff0d0321": "ff061925",
            "ff20163a": "ff153644",
        },
    }.items():
        source = components / f"{path}.smali"
        compiled = source.read_text()
        for old, new in palette.items():
            count = 2 if old == "ff11042b" else 1
            compiled = replace_count(compiled, f"0x{old}L", f"0x{new}L", count)
            text = text.replace(f"#{old}<", f"#{new}<")
        source.write_text(compiled)
    for key, value in {
        "fx_mobile_private_background": "#0B2031",
        "fx_mobile_private_surface": "#0B2031",
        "backgroundGradientLight": "#216074",
        "backgroundGradientDark": "#102D3A",
        "connect_button_purple": "#08756E",
        "disabled_connect_button_purple": "#1F5360",
        "disabled_text_gray_purple": "#AAC8CA",
        "tor_homepage_gradient_start": "#215B6C",
        "tor_homepage_gradient_middle": "#184257",
        "tor_homepage_gradient_end": "#0B2031",
        "tor_browser_close_tabs_notification_background": "#154659",
    }.items():
        text, count = re.subn(
            rf'<color name="{key}">[^<]+</color>', f'<color name="{key}">{value}</color>', text
        )
        require(count == 1, f"Missing color {key}")
    colors.write_text(text)


def branding(res):
    shutil.copytree(ANDROID / "res", res, dirs_exist_ok=True)
    attribution = f"%1$s is an independent fork of Tor Browser {VERSION}. Updates are manual."
    for strings in res.glob("values*/strings.xml"):
        text = strings.read_text().replace("Tor Browser", "Brume")
        text = re.sub(
            r'(<string name="(?:tor_)?about_content">).*?(</string>)',
            rf"\g<1>{attribution}\g<2>",
            text,
            flags=re.DOTALL,
        )
        strings.write_text(text)
    notice = (
        f"Brume is an independent fork of Tor Browser {VERSION}. The Tor Project, Mozilla "
        "and Microsoft do not maintain or endorse it.\\n\\nBing sees your search terms and "
        "the Tor exit address. Signing in can identify you. Check Tor verifies one request."
        "\\n\\nUpdates are manual. For sensitive browsing, use the official Tor Browser."
    )
    (res / "values/brume_version.xml").write_text(
        f'<resources><string name="brume_title">Brume {APP_VERSION}</string>'
        f'<string name="brume_notice">{notice}</string></resources>\n'
    )


def png(svg, width):
    import resvg_py

    return resvg_py.svg_to_bytes(svg_string=svg, width=width, skip_system_fonts=True)


def artwork(res):
    mark = (BRAND / "content/about-logo.svg").read_text()
    coast = (HOME / "coast.svg").read_text()
    bing = (SEARCH / "bing.svg").read_text()
    layers = mark[mark.index("<defs>") : mark.index("</svg>")]
    icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 160">'
        f'<g transform="translate(32 32)">{layers}</g></svg>'
    )
    for directory, scale in {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}.items():
        folder = res / f"mipmap-{directory}"
        for name, image, size in [
            (
                "ic_launcher",
                icon.replace("<g ", '<rect width="160" height="160" fill="#102D3A"/><g '),
                48,
            ),
            ("ic_launcher_foreground", icon, 108),
            ("ic_launcher_monochrome", icon, 108),
        ]:
            (folder / f"{name}.webp").unlink()
            (folder / f"{name}.png").write_bytes(png(image, int(size * scale)))
    replace_file(res / "drawable/ic_launcher_background.xml", "#f1e5fa", "#102d3a")
    paths = "".join(
        f'<path android:fillColor="#ffffff" android:pathData="{path}"/>'
        for path in re.findall(r'<path [^>]* d="([^"]+)"', mark)
    )
    vector = (
        '<vector xmlns:android="http://schemas.android.com/apk/res/android" '
        'android:width="108dp" android:height="108dp" android:viewportWidth="160" '
        'android:viewportHeight="160"><group android:translateX="32" android:translateY="32">'
        f"{paths}</group></vector>"
    )
    (res / "drawable/ic_launcher_monochrome_foreground.xml").write_text(vector)
    (res / "drawable/tor_browser_app_icon.png").write_bytes(png(mark, 144))
    (res / "drawable/connect.xml").unlink()
    (res / "drawable-xxxhdpi/connect.png").write_bytes(png(mark, 160))
    (res / "drawable-xxxhdpi/brume_mark.png").write_bytes(png(mark, 208))
    (res / "drawable-xxxhdpi/brume_bing.png").write_bytes(png(bing, 96))
    (res / "drawable-nodpi").mkdir(exist_ok=True)
    (res / "drawable-nodpi/brume_coast.png").write_bytes(png(coast, 2160))


def compile_page(work, frontend, android_jar):
    resources = subprocess.check_output(
        ["aapt2", "dump", "resources", "--no-values", frontend], text=True
    )
    ids = re.findall(r"resource (0x[0-9a-f]+) (id|layout|string|drawable)/(brume_\w+)", resources)
    code = ["package io.github.culpen90.brume;", "final class R {"]
    for kind in ("layout", "id", "string", "drawable"):
        code.append(f"  static final class {kind} {{")
        code.extend(
            f"    static final int {name} = {value};" for value, t, name in ids if t == kind
        )
        code.append("  }")
    (work / "R.java").write_text("\n".join([*code, "}"]))
    classes = work / "classes"
    classes.mkdir()
    run(
        "javac",
        "--release",
        "17",
        "-cp",
        android_jar,
        "-d",
        classes,
        work / "R.java",
        ANDROID / "StartPage.java",
        ANDROID / "MeetingLink.java",
    )
    with zipfile.ZipFile(frontend) as ui:
        (work / "bridge.dex").write_bytes(ui.read("classes2.dex"))
    run(
        "d8",
        "--release",
        "--min-api",
        "26",
        "--lib",
        android_jar,
        "--output",
        work,
        work / "bridge.dex",
        *sorted(classes.rglob("*.class")),
    )


def build_frontend(work, apk, android_jar):
    base = work / "base.apk"
    with zipfile.ZipFile(apk) as src, zipfile.ZipFile(base, "w") as out:
        for entry in src.infolist():
            name = entry.filename
            if name.startswith("res/") or name in (
                "AndroidManifest.xml",
                "resources.arsc",
                "classes2.dex",
            ):
                out.writestr(
                    "classes.dex" if name == "classes2.dex" else name,
                    src.read(entry),
                    compress_type=entry.compress_type,
                )
    frontend = work / "frontend.apk"
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "base"
        run("apktool", "d", "-j", "3", "-p", work / "framework", "-o", project, base)
        identity(project)
        theme(project)
        branding(project / "res")
        artwork(project / "res")
        run("apktool", "b", "-j", "3", "-p", work / "framework", "-o", frontend, project)
    compile_page(work, frontend, android_jar)
    return frontend


def gecko(src):
    archive = lzma.decompress(src.read(OMNI + ".xz"))
    require(
        hashlib.sha256(archive).hexdigest() == src.read(OMNI + ".sha256").decode().strip(),
        "Incorrect upstream omni.ja checksum",
    )
    defaults = (ROOT / "browser/app/profile/000-tor-browser.js").read_bytes()
    result = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(archive)) as original, zipfile.ZipFile(result, "w") as out:
        for entry in original.infolist():
            name = entry.filename
            data = original.read(entry)
            if name == PREFS:
                for pref in (
                    b"torbrowser.settings.quickstart.enabled",
                    b"extensions.torlauncher.prompt_at_startup",
                ):
                    pattern = rb'pref\("' + re.escape(pref) + rb'", (?:true|false)\);'
                    (old,) = re.findall(pattern, data)
                    (new,) = re.findall(pattern, defaults)
                    data = replace_count(data, old, new, 1)
            elif name in (
                SEARCH_PATH + "base-browser-search-engines.json",
                SEARCH_PATH + "base-browser-search-engine-icons.json",
            ):
                data = (SEARCH / Path(name).name).read_bytes()
            elif name.endswith(("/branding/brand.ftl", "/branding/brand.properties")):
                data = localized_branding(data, Path(name).name)
            out.writestr(entry, data)
        out.writestr(
            zipfile.ZipInfo(SEARCH_PATH + "bing.svg", entry.date_time),
            (SEARCH / "bing.svg").read_bytes(),
        )
    data = result.getvalue()
    return {
        OMNI + ".xz": lzma.compress(data, preset=5),
        OMNI + ".sha256": (hashlib.sha256(data).hexdigest() + "\n").encode(),
    }


def search_assets(src):
    config = json.loads(src.read("assets/search/list.json"))
    default = config["default"]
    require(
        default["searchDefault"] == "DuckDuckGo"
        and not config["locales"]
        and not config["regionOverrides"],
        "Unexpected bundled engines",
    )
    default["searchDefault"] = "Bing"
    default["searchOrder"].insert(0, "Bing")
    default["visibleDefaultEngines"].insert(0, "bing")
    icon = base64.b64encode(png((SEARCH / "bing.svg").read_text(), 32)).decode()
    plugin = f"""<SearchPlugin xmlns="http://www.mozilla.org/2006/browser/search/">
<ShortName>Bing</ShortName>
<InputEncoding>UTF-8</InputEncoding>
<Image width="32" height="32">data:image/png;base64,{icon}</Image>
<Url type="text/html" method="GET" template="https://www.bing.com/search">
  <Param name="q" value="{{searchTerms}}"/>
</Url>
<SearchForm>https://www.bing.com</SearchForm>
</SearchPlugin>
"""
    return {
        "assets/search/list.json": json.dumps(config, indent=2).encode(),
        "assets/searchplugins/bing.xml": plugin.encode(),
    }


def assemble(work, apk, frontend):
    output = work / "unaligned.apk"
    with (
        zipfile.ZipFile(apk) as src,
        zipfile.ZipFile(frontend) as ui,
        zipfile.ZipFile(output, "w") as out,
    ):
        stamp = src.getinfo("AndroidManifest.xml").date_time

        def write(name, data, compression=zipfile.ZIP_DEFLATED):
            out.writestr(
                zipfile.ZipInfo(name, stamp), data, compress_type=compression, compresslevel=5
            )

        for entry in src.infolist():
            name = entry.filename
            if (
                name in SIGNATURES
                or name
                in (
                    "AndroidManifest.xml",
                    "resources.arsc",
                    "classes2.dex",
                    "assets/search/list.json",
                )
                or name.startswith(("res/", "assets/dexopt/", OMNI + "."))
            ):
                continue
            write(name, src.read(entry), entry.compress_type)
        for entry in sorted(ui.infolist(), key=lambda item: item.filename):
            name = entry.filename
            if name == "classes2.dex":
                continue
            write(
                "classes2.dex" if name == "classes.dex" else name,
                ui.read(entry),
                entry.compress_type,
            )
        write("classes4.dex", (work / "classes.dex").read_bytes())
        for name, data in {**search_assets(src), **gecko(src)}.items():
            write(name, data, zipfile.ZIP_STORED if name.endswith(".xz") else zipfile.ZIP_DEFLATED)
        write("assets/Brume-Sources.md", (ANDROID / "SOURCES.md").read_bytes())
    return output


def package(work, apk, frontend, arch, key):
    raw = assemble(work, apk, frontend)
    aligned = work / "aligned.apk"
    signed = work / package_name(arch)
    run("zipalign", "-P", "16", "-f", "4", raw, aligned)
    run("apksigner", "sign", *key, "--v4-signing-enabled", "false", "--out", signed, aligned)
    run("zipalign", "-c", "-P", "16", "4", signed)
    signer = certificate(signed)
    require(signer != UPSTREAM_CERT, "Expected independent Brume signing certificate")
    digest = checksum(signed)
    sums = work / f"{signed.name}.sha256"
    sums.write_text(f"{digest}  {signed.name}\n")
    signed.replace(OUT / signed.name)
    sums.replace(OUT / sums.name)
    print(f"{OUT / signed.name}\nSHA-256  {digest}\nCertificate SHA-256  {signer}", flush=True)


def source_archive(work, apk):
    files = [
        ROOT / "brume" / name
        for name in ("android.py", "build.py", "test_android.py", "smoke_android.py", "ANDROID.md")
    ]
    files.extend(
        [
            ROOT / "LICENSE",
            HOME / "coast.svg",
            BRAND / "content/about-logo.svg",
            BRAND / "locales/en-US/brand.ftl",
            BRAND / "locales/en-US/brand.properties",
            ROOT / "browser/app/profile/000-tor-browser.js",
            SEARCH / "bing.svg",
            SEARCH / "base-browser-search-engines.json",
            SEARCH / "base-browser-search-engine-icons.json",
            ANDROID / "SOURCES.md",
            ANDROID / "HomePage.smali",
            ANDROID / "StartPage.java",
            ANDROID / "MeetingLink.java",
        ]
    )
    files.extend((ANDROID / "res").glob("*/*.xml"))
    files.extend(ROOT / "brume/meeting" / name for name in MEETING)
    entries = {path.relative_to(ROOT).as_posix(): path.read_bytes() for path in files}
    with (
        zipfile.ZipFile(apk) as src,
        zipfile.ZipFile(io.BytesIO(lzma.decompress(src.read(OMNI + ".xz")))) as omni,
    ):
        entries["toolkit/content/license.html"] = omni.read(
            "chrome/toolkit/content/global/license.html"
        )
    archive = work / f"Brume-{APP_VERSION}-android-source.zip"
    with zipfile.ZipFile(archive, "w") as out:
        for name, data in sorted(entries.items()):
            entry = zipfile.ZipInfo(name)
            entry.external_attr = 0o100644 << 16
            out.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    sums = work / f"{archive.name}.sha256"
    sums.write_text(f"{checksum(archive)}  {archive.name}\n")
    archive.replace(OUT / archive.name)
    sums.replace(OUT / sums.name)
    print(OUT / archive.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=[*ABIS, "all"], default="aarch64")
    parser.add_argument("--apk", type=Path, help="Local official APK for a single CPU")
    parser.add_argument(
        "--create-key", action="store_true", help="Create a private local Brume key once"
    )
    parser.add_argument(
        "--keystore", type=Path, help="Sign with this keystore and BRUME_KEYSTORE_PASSWORD"
    )
    parser.add_argument("--alias", default="brume", help="Signing alias in --keystore")
    args = parser.parse_args()
    if args.apk and args.arch == "all":
        parser.error("--apk requires a single architecture")
    android_jar = tools()
    OUT.mkdir(exist_ok=True)
    archs = ABIS if args.arch == "all" else [args.arch]
    inputs = {arch: release(arch, args.apk) for arch in archs}
    key = signing_key(args.keystore, args.alias, args.create_key)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work = Path(tmp)
        base = next(iter(inputs.values()))
        frontend = build_frontend(work, base, android_jar)
        for arch, apk in inputs.items():
            package(work, apk, frontend, arch, key)
        source_archive(work, base)


if __name__ == "__main__":
    main()
