"""Offline checks for the Mac build and the Tor Browser sources it ships."""

import json
import mmap
import plistlib
import subprocess
import unittest
from zipfile import ZipFile

from build import BRAND, BUILD, HOME, IDENTIFIER, ROOT, SEARCH, VERSION


class BrumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = BUILD / "Brume.app"
        cls.contents = cls.app / "Contents"
        cls.resources = cls.contents / "Resources"
        cls.toolkit = ZipFile(cls.resources / "omni.ja")
        cls.browser = ZipFile(cls.resources / "browser/omni.ja")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.toolkit.close()

    def test_application(self):
        info = plistlib.loads((self.contents / "Info.plist").read_bytes())
        self.assertEqual(info["CFBundleIdentifier"], IDENTIFIER)
        self.assertEqual(info["CFBundleName"], "Brume")
        self.assertEqual(
            json.loads((self.resources / "tbb_version.json").read_bytes())["version"], VERSION
        )
        self.assertEqual(
            (self.resources / "firefox.icns").read_bytes(), (BRAND / "firefox.icns").read_bytes()
        )
        policy = json.loads((self.resources / "distribution/policies.json").read_bytes())
        self.assertEqual(policy, {"policies": {"DisableAppUpdate": True}})
        subprocess.run(
            ["/usr/bin/codesign", "--verify", "--deep", "--strict", self.app], check=True
        )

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

    def test_browser_resources(self):
        root = "chrome/browser/content/browser/abouttor/"
        for name in ("aboutTor.html", "aboutTor.js", "aboutTor.css", "coast.svg"):
            self.assertEqual(self.browser.read(root + name), (HOME / name).read_bytes())
        self.assertIn(
            b'action="https://www.bing.com/search"', self.browser.read(root + "aboutTor.html")
        )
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
            "extensions.torlauncher.socks_port_use_ipc": "true",
            "extensions.torlauncher.control_port_use_ipc": "true",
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
            "browser.search.suggest.enabled": "false",
            "browser.search.suggest.enabled.private": "false",
        }.items():
            self.assertIn(f'pref("{name}", {value});', prefs)
        self.assertTrue((self.contents / "MacOS/Tor/tor").is_file())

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
