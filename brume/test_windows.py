# /// script
# requires-python = ">=3.12"
# dependencies = ["pefile==2024.8.26", "pillow==13.0.0"]
# ///
"""Offline checks on the Windows ZIP and matching portable installer."""

import argparse
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import pefile
from PIL import Image
from test_build import ResourceChecks
from windows import DIGESTS, SOURCES, WINDOWS_VERSION, extract, product, release

from build import APP_VERSION, BRAND, REVISION, ROOT, SHORT_BUILD, VERSION, checksum, require


def verify_sum(path):
    sums = path.with_name(path.name + ".sha256")
    require(sums.read_text() == f"{checksum(path)}  {path.name}\n", f"Bad digest for {path}")


def files(folder):
    return {
        p.relative_to(folder).as_posix(): checksum(p) for p in folder.rglob("*") if p.is_file()
    }


class WindowsTests(ResourceChecks, unittest.TestCase):
    unix_sockets = False

    @classmethod
    def setUpClass(cls):
        verify_sum(cls.archive)
        temp = tempfile.TemporaryDirectory(prefix="Brume 100% Ω ")
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        with zipfile.ZipFile(cls.archive) as archive:
            names = archive.namelist()
            require(
                len(names) == len(set(n.casefold() for n in names)),
                "Duplicate ZIP paths",
            )
            require(
                all(n.startswith("Brume/") and ".." not in n.split("/") for n in names),
                "Invalid ZIP path",
            )
            archive.extractall(cls.root)
        cls.app = cls.root / "Brume"
        cls.open_resources(cls.app / "Browser")

    def test_release(self):
        meta = json.loads((self.resources / "tbb_version.json").read_bytes())
        self.assertEqual(
            meta,
            {
                "version": VERSION,
                "architecture": f"windows-{self.arch}",
                "channel": "release",
            },
        )
        ini = (self.resources / "application.ini").read_text()
        self.assertIn(f"SourceStamp={REVISION}\n", ini)
        self.assertIn("RemotingName=Brume\n", ini)
        self.assertIn("CodeName=Brume\n", ini)
        self.assertEqual(
            (self.app / "README.md").read_bytes(),
            (ROOT / "brume/WINDOWS.md").read_bytes(),
        )
        for path in SOURCES:
            self.assertEqual((self.app / "Source" / path).read_bytes(), (ROOT / path).read_bytes())

    def test_windows_binaries(self):
        tor = self.resources / "TorBrowser/Tor"
        for path in [
            self.app / "Brume.exe",
            self.resources / "firefox.exe",
            self.resources / "xul.dll",
            tor / "tor.exe",
            tor / "PluggableTransports/lyrebird.exe",
            tor / "PluggableTransports/conjure-client.exe",
        ]:
            with self.subTest(path=path.name), pefile.PE(str(path), fast_load=True) as pe:
                self.assertEqual(
                    pe.FILE_HEADER.Machine, {"x86_64": 0x8664, "i686": 0x14C}[self.arch]
                )
                if path.name not in {"Brume.exe", "firefox.exe"}:
                    continue
                self.assertEqual(pe.OPTIONAL_HEADER.Subsystem, 2)
                pe.parse_data_directories(
                    directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]]
                )
                strings = pe.FileInfo[0][0].StringTable[0].entries
                self.assertEqual(strings[b"ProductName"], b"Brume")
                self.assertEqual(strings[b"FileDescription"], b"Brume")
                label = SHORT_BUILD if path.name == "firefox.exe" else APP_VERSION
                self.assertEqual(strings[b"ProductVersion"], label.encode())
                version = pe.VS_FIXEDFILEINFO[0]
                self.assertEqual(
                    (version.ProductVersionMS, version.ProductVersionLS),
                    struct.unpack(">II", struct.pack(">4H", *map(int, WINDOWS_VERSION.split(".")))),
                )
                self.check_icons(pe, path.name == "firefox.exe")
        exe = (self.resources / "firefox.exe").read_bytes()
        self.assertIn(b"\0Firefox\0Brume\0", exe)
        self.assertIn("TorBrowser/Data/Browser\0".encode("utf-16le"), exe)

    def check_icons(self, pe, browser):
        resources = {
            entry.id: entry.directory.entries for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries
        }

        def read(entry):
            data = entry.directory.entries[0].data.struct
            return pe.get_data(data.OffsetToData, data.Size)

        images = {entry.id: read(entry) for entry in resources[3]}
        groups = {entry.id: read(entry) for entry in resources[14]}
        for group in (1, 32512) if browser else (1,):
            sizes = set()
            for width, height, _, _, _, _, length, index in struct.iter_unpack(
                "<BBBBHHIH", groups[group][6:]
            ):
                self.assertEqual(width, height)
                self.assertEqual(length, len(images[index]))
                size = width or 256
                sizes.add(size)
                with (
                    Image.open(io.BytesIO(images[index])) as img,
                    Image.open(BRAND / f"default{size}.png") as expected,
                ):
                    self.assertEqual(img.size, (size, size))
                    self.assertEqual(
                        img.convert("RGBA").tobytes(),
                        expected.convert("RGBA").tobytes(),
                    )
            self.assertEqual(sizes, {16, 32, 48, 64, 128, 256})

    def test_fresh_profile_and_loopback_ports(self):
        data = self.resources / "TorBrowser/Data"
        self.assertEqual(list((data / "Tor").iterdir()), [])
        self.assertFalse((self.resources / "system-install").exists())
        profile = data / "Browser/profile.default"
        self.assertEqual([p.name for p in profile.iterdir()], ["extensions"])
        self.assertTrue(list((profile / "extensions").glob("*.xpi")))
        ini = (data / "Browser/profiles.ini").read_text()
        self.assertIn("IsRelative=1\nPath=profile.default", ini)
        prefs = self.browser.read("defaults/preferences/000-tor-browser.js").decode()
        for key, value in {
            "network.proxy.socks": '"127.0.0.1"',
            "network.proxy.socks_port": "9250",
            "extensions.torlauncher.control_host": '"127.0.0.1"',
            "extensions.torlauncher.control_port": "9251",
        }.items():
            self.assertEqual(prefs.count(f'pref("{key}",'), 1)
            self.assertIn(f'pref("{key}", {value});', prefs)

    def test_invalid_input_rejected(self):
        wrong = self.root / "wrong.exe"
        wrong.write_bytes(b"wrong release")
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            release(self.arch, wrong, self.root)

    def test_tor_path_encoding(self):
        tor = self.resources / "TorBrowser/Tor"
        manifest = (tor / "tor.exe.manifest").read_bytes()
        self.assertEqual(manifest, (ROOT / "brume/tor.exe.manifest").read_bytes())
        self.assertIn(b">UTF-8</activeCodePage>", manifest)
        if sys.platform == "win32":
            with tempfile.TemporaryDirectory(dir=self.root, prefix="Tor 漢字 ") as data:
                config = Path(data) / "torrc"
                config.touch()
                subprocess.run(
                    [
                        tor / "tor.exe",
                        "--verify-config",
                        "-f",
                        config,
                        "--defaults-torrc",
                        tor / "torrc-defaults",
                        "DataDirectory",
                        data,
                        "DisableNetwork",
                        "1",
                    ],
                    cwd=self.resources,
                    check=True,
                    timeout=30,
                    stdout=subprocess.PIPE,
                )

    def test_installer(self):
        if self.zip_only:
            self.skipTest("ZIP-only build")
        installer = self.archive.with_suffix(".exe")
        verify_sum(installer)
        target = self.root / "installed"
        if sys.platform == "win32":
            command = f'"{installer}" /S /D={target}'
            subprocess.run(command, check=True, timeout=300)
            marker = target / "Browser/TorBrowser/Data/Browser/profile.default/keep.txt"
            marker.write_bytes(b"Existing profile")
            self.assertEqual(subprocess.run(command, check=False, timeout=60).returncode, 2)
            self.assertEqual(marker.read_bytes(), b"Existing profile")
            marker.unlink()
        else:
            extract(installer, target, "Brume.exe", "Browser", "Source", "README.md")
        payload = files(target)
        self.assertEqual(payload, files(self.app))
        manifest = json.dumps(payload, sort_keys=True).encode()
        print("Installed file manifest SHA-256", hashlib.sha256(manifest).hexdigest(), flush=True)
        for name in (
            "Brume.exe",
            "Browser/firefox.exe",
            "Browser/omni.ja",
            "Browser/browser/omni.ja",
        ):
            print(name, payload[name], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--zip-only", action="store_true")
    args, rest = parser.parse_known_args()
    targets = {product(arch) + ".zip": arch for arch in DIGESTS}
    if args.archive.name not in targets:
        parser.error("Expected a Brume Windows ZIP filename")
    WindowsTests.archive = args.archive.resolve()
    WindowsTests.arch = targets[args.archive.name]
    WindowsTests.zip_only = args.zip_only
    unittest.main(argv=[sys.argv[0], *rest])
