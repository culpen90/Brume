"""Offline checks for Brume resources and the Mac build."""

import json
import mmap
import os
import plistlib
import re
import subprocess
import unittest
from pathlib import Path
from zipfile import ZipFile

from build import (
    APP_VERSION,
    BRAND,
    BUILD,
    HOME,
    IDENTIFIER,
    MEETING,
    MIN_MACOS,
    RELEASE_VERSION,
    ROOT,
    SEARCH,
    SHORT_BUILD,
    VERSION,
    library_hashes,
)


class ResourceChecks:
    unix_sockets = True

    @classmethod
    def open_resources(cls, resources):
        cls.resources = resources
        cls.toolkit = ZipFile(resources / "omni.ja")
        cls.addClassCleanup(cls.toolkit.close)
        cls.browser = ZipFile(resources / "browser/omni.ja")
        cls.addClassCleanup(cls.browser.close)

    def test_release_identity(self):
        source = self.resources / "Brume-Sources.md"
        self.assertEqual(source.read_bytes(), (ROOT / "brume/SOURCES.md").read_bytes())
        self.assertIn(f"Brume {APP_VERSION}", source.read_text())
        self.assertTrue((self.resources / "TorBrowser/Docs/Licenses/tor.txt").is_file())
        dialog = self.browser.read("chrome/browser/content/browser/aboutDialog.js")
        self.assertEqual(dialog, (ROOT / "browser/base/content/aboutDialog.js").read_bytes())
        self.assertIn(f'version: "{APP_VERSION}"'.encode(), dialog)
        home = self.browser.read("chrome/browser/content/browser/abouttor/aboutTor.html")
        self.assertIn(f"Brume {APP_VERSION}".encode(), home)
        self.assertIn(f"Tor Browser {VERSION}".encode(), home)
        self.assertIn(f"https://github.com/culpen90/Brume/tree/v{APP_VERSION}".encode(), home)
        self.assertIn(b"https://github.com/culpen90/Brume/releases/latest", home)

    def test_private_and_regular_engine(self):
        storage = "chrome/toolkit/content/global/search/"
        file = "base-browser-search-engines.json"
        raw = self.toolkit.read(storage + file)
        self.assertEqual(raw, (SEARCH / file).read_bytes())
        records = {entry.get("identifier", entry["recordType"]): entry for entry in json.loads(raw)}
        self.assertEqual(records["defaultEngines"]["globalDefault"], "bing")
        self.assertEqual(records["defaultEngines"]["globalDefaultPrivate"], "bing")
        self.assertEqual(records["engineOrders"]["orders"][0]["order"][0], "bing")
        self.assertEqual(
            records["bing"]["base"]["urls"],
            {
                "search": {
                    "base": "https://www.bing.com/search",
                    "params": [],
                    "searchTermParamName": "q",
                }
            },
        )
        self.assertIn("ddg-onion", records)
        self.assertEqual(
            self.toolkit.read(storage + "bing.svg"), (SEARCH / "bing.svg").read_bytes()
        )

    def test_meeting_helper(self):
        with ZipFile(self.resources / "Brume-Meeting-Helper.zip") as archive:
            self.assertEqual(archive.namelist(), ["Brume Meeting/" + name for name in MEETING])
            for name in MEETING:
                data = archive.read("Brume Meeting/" + name)
                self.assertEqual(
                    data.replace(b"\r\n", b"\n"),
                    (ROOT / "brume/meeting" / name).read_bytes().replace(b"\r\n", b"\n"),
                )

    def test_browser_resources(self):
        root = "chrome/browser/content/browser/abouttor/"
        for name in ("aboutTor.html", "aboutTor.js", "aboutTor.css", "coast.svg"):
            self.assertEqual(self.browser.read(root + name), (HOME / name).read_bytes())
        self.assertIn(
            b'action="https://www.bing.com/search"', self.browser.read(root + "aboutTor.html")
        )
        home = self.browser.read(root + "aboutTor.html")
        self.assertIn(b'id="meeting-dialog"', home)
        self.assertIn(b'id="meeting-pair" type="password"', home)
        self.assertLess(home.index(b"</form>"), home.index(b'id="meeting-code"'))
        for path in self.browser.namelist():
            if path.endswith("/branding/brand.ftl"):
                self.assertIn(b"-brand-short-name = Brume", self.browser.read(path), path)
        self.assertEqual(
            self.browser.read("modules/URILoadingHelper.sys.mjs"),
            (ROOT / "browser/modules/URILoadingHelper.sys.mjs").read_bytes(),
        )
        child = "browser/components/torconnect/TorConnectChild.sys.mjs"
        self.assertEqual(self.toolkit.read("moz-src/" + child), (ROOT / child).read_bytes())

    def test_tor_defaults(self):
        prefs = self.browser.read("defaults/preferences/000-tor-browser.js").decode()
        for name, value in {
            "extensions.torlauncher.start_tor": "true",
            "extensions.torlauncher.socks_port_use_ipc": str(self.unix_sockets).lower(),
            "extensions.torlauncher.control_port_use_ipc": str(self.unix_sockets).lower(),
            "torbrowser.settings.quickstart.enabled": "true",
            "extensions.torlauncher.prompt_at_startup": "false",
            "network.proxy.type": "1",
            "network.proxy.socks_remote_dns": "true",
            "network.proxy.allow_bypass": "false, locked",
            "network.proxy.failover_direct": "false, locked",
            "network.proxy.no_proxies_on": '""',
            "network.dns.disabled": "true",
            "network.http.http3.enable": "false",
            "network.trr.mode": "5",
            "media.peerconnection.enabled": "false",
            "media.navigator.enabled": "false",
            "media.peerconnection.ice.relay_only": "true",
            "browser.search.suggest.enabled": "false",
            "browser.search.suggest.enabled.private": "false",
        }.items():
            self.assertIn(f'pref("{name}", {value});', prefs)

    def test_update_policy(self):
        policy = json.loads((self.resources / "distribution/policies.json").read_bytes())
        self.assertEqual(policy, {"policies": {"DisableAppUpdate": True}})


class BrumeTests(ResourceChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Path(os.environ.get("BRUME_TEST_APP", BUILD / "Brume.app"))
        cls.contents = cls.app / "Contents"
        cls.open_resources(cls.contents / "Resources")

    def test_application(self):
        info = plistlib.loads((self.contents / "Info.plist").read_bytes())
        self.assertEqual(info["CFBundleIdentifier"], IDENTIFIER)
        self.assertEqual(info["CFBundleName"], "Brume")
        self.assertEqual(info["CFBundleShortVersionString"], RELEASE_VERSION)
        self.assertEqual(info["CFBundleVersion"], SHORT_BUILD)
        self.assertEqual(info["BrumeVersion"], APP_VERSION)
        self.assertEqual(info["BrumeBaseVersion"], VERSION)
        self.assertEqual(info["LSMinimumSystemVersion"], MIN_MACOS)
        self.assertFalse((self.contents / "CodeResources").exists())
        self.assertEqual(
            json.loads((self.resources / "tbb_version.json").read_bytes())["version"], VERSION
        )
        self.assertEqual(
            (self.resources / "firefox.icns").read_bytes(), (BRAND / "firefox.icns").read_bytes()
        )
        self.assertTrue((self.contents / "MacOS/Tor/tor").is_file())
        subprocess.run(
            ["/usr/bin/codesign", "--verify", "--deep", "--strict", self.app], check=True
        )

    def test_universal_libraries_and_helpers(self):
        mac = self.contents / "MacOS"
        expected = {value.hex() for value in library_hashes(self.contents)}
        for target in [
            self.app,
            mac / "plugin-container.app",
            mac / "gpu-helper.app",
            mac / "media-plugin-helper.app",
        ]:
            for arch in ("arm64", "x86_64"):
                with self.subTest(app=target.name, cpu=arch):
                    info = subprocess.check_output(
                        ["/usr/bin/codesign", "-d", "--arch", arch, "-vvvvv", target],
                        stderr=subprocess.STDOUT,
                        text=True,
                    )
                    self.assertIn("runtime)", info)
                    self.assertIn("Has Library Load Constraints", info)
                    self.assertIn("[Key] is-sip-protected", info)
                    self.assertEqual(set(re.findall(r"\[Data\] ([a-f0-9]{40})", info)), expected)
        tor = mac / "Tor"
        for file in [tor / "tor", *tor.glob("*.dylib"), *tor.glob("PluggableTransports/*")]:
            with self.subTest(binary=file.name):
                archs = subprocess.check_output(["/usr/bin/lipo", "-archs", file], text=True)
                self.assertEqual(set(archs.split()), {"arm64", "x86_64"})

    def test_profile_isolation(self):
        with (
            (self.contents / "MacOS/XUL").open("rb") as file,
            mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data,
        ):
            self.assertLess(data.find(b"TorBrowser-Data"), 0)
            self.assertGreater(data.find(b"../Brume-User-Data/Browser"), 0)
            self.assertGreater(data.find(b"\0Brume-User-Data\0Browser"), 0)


if __name__ == "__main__":
    unittest.main()
