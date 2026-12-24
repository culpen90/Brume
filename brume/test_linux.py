"""Offline checks on a packaged Linux build."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

from linux import DIGESTS, SOURCES, package_name
from test_build import ResourceChecks

from build import APP_VERSION, BRAND, IDENTIFIER, REVISION, ROOT, VERSION, checksum, require

linux_user = unittest.skipUnless(sys.platform == "linux" and os.getuid() != 0, "Needs a Linux user")


class LinuxTests(ResourceChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sums = cls.archive.with_name(cls.archive.name + ".sha256")
        require(sums.read_text() == f"{checksum(cls.archive)}  {cls.archive.name}\n", "Bad digest")
        work = tempfile.TemporaryDirectory(prefix="Brume 100% ")
        cls.addClassCleanup(work.cleanup)
        cls.root = Path(work.name)
        with tarfile.open(cls.archive, "r:xz") as tar:
            tar.extractall(cls.root, filter="data")
        cls.app = cls.root / "brume"
        cls.open_resources(cls.app / "Browser")

    def test_release(self):
        meta = json.loads((self.resources / "tbb_version.json").read_bytes())
        self.assertEqual(meta["version"], VERSION)
        self.assertEqual(meta["channel"], "release")
        self.assertEqual(meta["architecture"], f"linux-{self.arch}")
        ini = (self.resources / "application.ini").read_text()
        self.assertIn(f"SourceStamp={REVISION}\n", ini)
        self.assertIn("RemotingName=Brume\n", ini)
        self.assertIn("CodeName=Brume\n", ini)
        self.assertIn(b"\0Brume\0", (self.resources / "firefox.real").read_bytes())
        for path in SOURCES:
            self.assertEqual((self.app / "Source" / path).read_bytes(), (ROOT / path).read_bytes())

    def test_native_binaries(self):
        tor = self.resources / "TorBrowser/Tor"
        for path in [
            self.resources / "firefox.real",
            self.resources / "libxul.so",
            tor / "tor",
            tor / "PluggableTransports/lyrebird",
            tor / "PluggableTransports/conjure-client",
        ]:
            with self.subTest(path=path.name), path.open("rb") as f:
                header = f.read(20)
                self.assertEqual(header[:6], b"\x7fELF\x02\x01")
                self.assertEqual(
                    int.from_bytes(header[18:20], "little"),
                    {"x86_64": 62, "aarch64": 183}[self.arch],
                )
                self.assertTrue(path.stat().st_mode & 0o100)

    def test_fresh_portable_install(self):
        data = self.resources / "TorBrowser/Data"
        self.assertFalse(list((data / "Tor").iterdir()))
        profile = data / "Browser/profile.default"
        self.assertEqual([p.name for p in profile.iterdir()], ["extensions"])
        self.assertTrue(list((profile / "extensions").glob("*.xpi")))
        self.assertIn("Path=profile.default", (data / "Browser/profiles.ini").read_text())
        self.assertFalse((self.app / "start-tor-browser.desktop").exists())
        self.assertTrue((self.app / "start-brume").stat().st_mode & 0o100)
        self.assertEqual(
            (self.app / "start-brume").read_bytes(), (ROOT / "brume/start-brume").read_bytes()
        )
        for icon in BRAND.glob("default*.png"):
            actual = self.resources / "browser/chrome/icons/default" / icon.name
            self.assertEqual(actual.read_bytes(), icon.read_bytes())

    @linux_user
    def test_launcher_isolation(self):
        copy = self.root / "launcher test"
        browser = copy / "Browser"
        tor = browser / "TorBrowser/Tor"
        for path in (
            tor,
            browser / "TorBrowser/Data/Browser/profile.default",
            browser / "TorBrowser/Data/Tor",
        ):
            path.mkdir(parents=True)
            path.chmod(0o755)
        launcher = shutil.copy(self.app / "start-brume", copy)
        stub = browser / "firefox"
        stub.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$HOME" "$BB_ORIGINAL_HOME" "$XDG_CACHE_HOME" "$@"\n'
        )
        stub.chmod(0o700)
        result = subprocess.check_output([launcher, "--verbose", "two words"], text=True)
        self.assertEqual(
            result.splitlines(),
            [str(browser), str(Path.home()), str(browser / ".cache"), "two words"],
        )
        for path in (browser, tor, browser / "TorBrowser/Data", browser / "TorBrowser/Data/Tor"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o700)

    @linux_user
    def test_desktop_registration(self):
        home = self.root / "home"
        data = home / "shared"
        env = {**os.environ, "HOME": str(home), "XDG_DATA_HOME": str(data)}
        launcher = self.app / "start-brume"
        version = subprocess.check_output([launcher, "--version"], env=env, text=True)
        self.assertEqual(version.strip(), f"Brume {APP_VERSION} (Tor Browser {VERSION})")
        desktop = data / "applications" / f"{IDENTIFIER}.desktop"
        subprocess.run([launcher, "--register-app"], env=env, check=True)
        entry = desktop.read_text()
        escaped = str(launcher).replace("%", "%%")
        self.assertIn(f'Exec=bash -- "{escaped}"\n', entry)
        self.assertIn("StartupWMClass=Brume\n", entry)
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", desktop], check=True)
        subprocess.run([launcher, "--unregister-app"], env=env, check=True)
        self.assertFalse(desktop.exists())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args, rest = parser.parse_known_args()
    LinuxTests.archive = args.archive
    targets = {package_name(arch): arch for arch in DIGESTS}
    if args.archive.name not in targets:
        parser.error("Expected a Brume Linux release filename")
    LinuxTests.arch = targets[args.archive.name]
    unittest.main(argv=[sys.argv[0], *rest])
