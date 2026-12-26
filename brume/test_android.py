"""Check a signed Brume Android package against the pinned upstream APK."""

import argparse
import base64
import hashlib
import io
import json
import lzma
import os
import re
import shutil
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from android import (
    ABIS,
    ANDROID,
    DIGESTS,
    OMNI,
    PREFS,
    SEARCH_PATH,
    UPSTREAM,
    UPSTREAM_CERT,
    VERSION_CODE,
    certificate,
    package_name,
)

from build import (
    APP_VERSION,
    IDENTIFIER,
    OUT,
    REVISION,
    SEARCH,
    VERSION,
    checksum,
    require,
)

NS = "{http://schemas.android.com/apk/res/android}"


def manifest(path):
    return ET.fromstring(subprocess.check_output(["apkanalyzer", "manifest", "print", path]))


def resource_ids(path):
    dump = subprocess.check_output(["aapt2", "dump", "resources", "--no-values", path], text=True)
    return {name: code for code, name in re.findall(r"resource (0x[\da-f]+) (\S+)", dump)}


class AndroidTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not hasattr(cls, "path"):
            raise unittest.SkipTest("Run brume/test_android.py with a Brume APK")
        require(checksum(cls.base) == DIGESTS[cls.arch], "Wrong upstream APK")
        cls.original = zipfile.ZipFile(cls.base)
        cls.addClassCleanup(cls.original.close)
        cls.app = zipfile.ZipFile(cls.path)
        cls.addClassCleanup(cls.app.close)

    def test_distribution(self):
        digest = checksum(self.path)
        self.assertEqual(
            self.path.with_name(self.path.name + ".sha256").read_text(),
            f"{digest}  {self.path.name}\n",
        )
        self.assertEqual(certificate(self.base), UPSTREAM_CERT)
        signer = certificate(self.path)
        self.assertNotEqual(signer, UPSTREAM_CERT)
        if self.signer:
            self.assertEqual(signer, self.signer)
        subprocess.run(["zipalign", "-c", "-P", "16", "4", self.path], check=True)
        self.assertEqual(
            self.app.read("assets/Brume-Sources.md"), (ANDROID / "SOURCES.md").read_bytes()
        )
        names = self.app.namelist()
        self.assertEqual(len(names), len(set(names)))
        self.assertFalse(
            any(n.startswith("assets/dexopt/") or n.endswith((".p12", ".jks")) for n in names)
        )
        self.assertIsNone(self.app.testzip())

    def test_application(self):
        old = manifest(self.base)
        new = manifest(self.path)
        self.assertEqual(old.get("package"), UPSTREAM)
        self.assertEqual(old.attrib.pop(NS + "sharedUserId"), UPSTREAM + ".sharedID")
        old.set(NS + "versionCode", str(VERSION_CODE))
        old.set(NS + "versionName", APP_VERSION)
        expected = ET.tostring(old, encoding="unicode").replace(UPSTREAM, IDENTIFIER)
        expected = expected.replace('scheme="torbrowser"', 'scheme="brume"')
        self.assertEqual(
            ET.canonicalize(expected, strip_text=True),
            ET.canonicalize(ET.tostring(new), strip_text=True),
        )
        self.assertEqual(new.find("uses-sdk").get(NS + "minSdkVersion"), "26")
        self.assertEqual(new.find("application").get(NS + "allowBackup"), "false")
        self.assertNotEqual(new.find("application").get(NS + "debuggable"), "true")
        self.assertNotIn(UPSTREAM, ET.tostring(new, encoding="unicode"))
        badging = subprocess.check_output(["aapt2", "dump", "badging", self.path], text=True)
        self.assertIn("application-label:'Brume'", badging)

    def test_engine_and_transports(self):
        original = set(self.original.namelist())
        actual = set(self.app.namelist())
        prefix = f"lib/{ABIS[self.arch]}/"
        libraries = {n.removeprefix(prefix) for n in actual if n.startswith(prefix)}
        self.assertFalse({"libxul.so", "libTor.so", "libLyrebird.so"} - libraries)
        self.assertEqual("libConjure.so" in libraries, self.arch in {"aarch64", "armv7"})
        for group in ("lib/", "assets/common/", "assets/extensions/"):
            self.assertEqual(
                {n for n in original if n.startswith(group)},
                {n for n in actual if n.startswith(group)},
            )
        self.assertIn("assets/extensions/{73a6fe31-595d-460b-a920-fcc0f8843232}.xpi", actual)
        for entry in self.original.infolist():
            name = entry.filename
            if name.startswith(("lib/", "assets/common/", "assets/extensions/")) or name in (
                "classes.dex",
                "classes3.dex",
                "res/raw/third_party_licenses",
            ):
                with (
                    self.subTest(name=name),
                    self.original.open(name) as src,
                    self.app.open(name) as dst,
                ):
                    self.assertEqual(
                        hashlib.file_digest(src, "sha256").digest(),
                        hashlib.file_digest(dst, "sha256").digest(),
                    )

    def test_home(self):
        frontend = self.app.read("classes2.dex")
        self.assertIn(REVISION.encode(), frontend)
        self.assertIn(b"Lio/github/culpen90/brume/HomePage;", frontend)
        page = self.app.read("classes4.dex")
        for item in (
            b"StartPage;",
            b"MeetingLink;",
            b"brume1",
            b"loadUrlOrSearch$default",
            b"https://check.torproject.org/",
            b"https://www.bing.com/search",
            b"appendQueryParameter",
        ):
            self.assertIn(item, page)
        self.assertNotIn(b"Landroid/webkit/WebView;", page)

    def test_resources(self):
        original = resource_ids(self.base)
        resources = resource_ids(self.path)
        self.assertTrue(original)
        self.assertFalse(original.keys() - resources.keys())
        for name, code in original.items():
            if "/$" not in name:
                self.assertEqual(resources[name], code, name)
        for name in (
            "layout/brume_home",
            "layout/brume_meeting",
            "id/brume_meeting",
            "id/brume_meeting_pair",
            "id/brume_meeting_code",
            "drawable/brume_coast",
            "id/brume_query",
            "id/brume_check",
            "id/brume_submit",
            "id/brume_info",
        ):
            self.assertTrue(name in resources, name)

    def test_search(self):
        config = json.loads(self.app.read("assets/search/list.json"))
        self.assertFalse(config["regionOverrides"] or config["locales"])
        default = config["default"]
        self.assertEqual(default["searchDefault"], "Bing")
        self.assertEqual(default["searchOrder"][0], "Bing")
        self.assertEqual(default["visibleDefaultEngines"][0], "bing")
        old = json.loads(self.original.read("assets/search/list.json"))["default"]
        self.assertEqual(default["visibleDefaultEngines"][1:], old["visibleDefaultEngines"])
        plugin = ET.fromstring(self.app.read("assets/searchplugins/bing.xml"))
        self.assertEqual(plugin.findtext("{*}ShortName"), "Bing")
        (url,) = plugin.findall("{*}Url")
        self.assertEqual(
            url.attrib,
            {"type": "text/html", "method": "GET", "template": "https://www.bing.com/search"},
        )
        self.assertEqual([p.attrib for p in url], [{"name": "q", "value": "{searchTerms}"}])
        logo = plugin.findtext("{*}Image")
        self.assertTrue(base64.b64decode(logo.split(",")[1], validate=True).startswith(b"\x89PNG"))

    def test_gecko(self):
        data = lzma.decompress(self.app.read(OMNI + ".xz"))
        self.assertEqual(
            hashlib.sha256(data).hexdigest(), self.app.read(OMNI + ".sha256").decode().strip()
        )
        original = lzma.decompress(self.original.read(OMNI + ".xz"))
        with zipfile.ZipFile(io.BytesIO(data)) as out, zipfile.ZipFile(io.BytesIO(original)) as src:
            self.assertIn(ABIS[self.arch] + "/greprefs.js", out.namelist())
            self.assertEqual(set(out.namelist()), set(src.namelist()) | {SEARCH_PATH + "bing.svg"})
            for resource in (
                "base-browser-search-engines.json",
                "base-browser-search-engine-icons.json",
                "bing.svg",
            ):
                self.assertEqual(out.read(SEARCH_PATH + resource), (SEARCH / resource).read_bytes())
            prefs = out.read(PREFS).decode()
            old = src.read(PREFS).decode()
            expected = old.replace(
                'pref("torbrowser.settings.quickstart.enabled", false);',
                'pref("torbrowser.settings.quickstart.enabled", true);',
            ).replace(
                'pref("extensions.torlauncher.prompt_at_startup", true);',
                'pref("extensions.torlauncher.prompt_at_startup", false);',
            )
            self.assertEqual(prefs, expected)
            for name, value in {
                "browser.privatebrowsing.autostart": "true",
                "browser.search.suggest.enabled": "false",
                "browser.search.suggest.enabled.private": "false",
                "network.proxy.allow_bypass": "false, locked",
                "network.proxy.failover_direct": "false, locked",
                "network.proxy.socks_remote_dns": "true",
                "network.dns.disabled": "true",
                "media.peerconnection.enabled": "false",
                "media.navigator.enabled": "false",
                "media.peerconnection.ice.relay_only": "true",
                "torbrowser.settings.quickstart.enabled": "true",
            }.items():
                self.assertIn(f'pref("{name}", {value});', prefs)
            for name in src.namelist():
                if name.endswith(("/branding/brand.ftl", "/branding/brand.properties")):
                    self.assertIn(b"Brume", out.read(name))
                elif name != PREFS and not name.startswith(SEARCH_PATH):
                    self.assertEqual(src.read(name), out.read(name), name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--upstream", type=Path, help="Pinned Tor Browser APK if outside obj-brume")
    parser.add_argument(
        "--certificate", help="Expected SHA-256 fingerprint of the Brume signing certificate"
    )
    args, rest = parser.parse_known_args()
    targets = {package_name(arch): arch for arch in ABIS}
    if args.apk.name not in targets:
        parser.error("Expected a Brume Android release filename")
    arch = targets[args.apk.name]
    AndroidTests.arch = arch
    AndroidTests.path = args.apk
    AndroidTests.base = args.upstream or OUT / f"tor-browser-android-{arch}-{VERSION}.apk"
    AndroidTests.signer = args.certificate
    sdk = Path(
        os.getenv("ANDROID_HOME")
        or os.getenv("ANDROID_SDK_ROOT")
        or Path.home() / "Library/Android/sdk"
    )
    os.environ["PATH"] = os.pathsep.join(
        [str(sdk / "build-tools/36.0.0"), str(sdk / "cmdline-tools/latest/bin"), os.environ["PATH"]]
    )
    require(shutil.which("apkanalyzer"), "Install Android SDK Command-line Tools")
    if args.certificate:
        require(
            re.fullmatch("[a-f0-9]{64}", args.certificate),
            "Expected a lower-case SHA-256 hex digest",
        )
    unittest.main(argv=[sys.argv[0], *rest])
