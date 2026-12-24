#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["dmgbuild==2.0.0"]
# ///
"""Create and verify a drag-to-Applications disk image from the public build."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import dmgbuild

from build import APP_VERSION, BUILD, OUT, PRODUCT, ROOT, checksum, require, run


def check_image(image, source):
    run("/usr/bin/hdiutil", "verify", "-quiet", image)
    with tempfile.TemporaryDirectory() as mount:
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
            volume = Path(mount)
            app = volume / "Brume.app"
            require(
                (volume / "Applications").readlink() == Path("/Applications"),
                "Missing Applications link",
            )
            require((volume / ".DS_Store").is_file(), "Missing Finder layout")
            require((volume / ".background.tiff").is_file(), "Missing installer artwork")
            run("/usr/bin/diff", "-qr", source, app)
            subprocess.run(
                [sys.executable, ROOT / "brume/test_build.py", "-v"],
                env={**os.environ, "BRUME_TEST_APP": str(app)},
                check=True,
            )
        finally:
            run("/usr/bin/hdiutil", "detach", "-quiet", mount)


def main():
    app = BUILD / "Brume.app"
    info = subprocess.check_output(
        ["/usr/bin/codesign", "-dvvv", app], stderr=subprocess.STDOUT, text=True
    )
    require("Signature=adhoc" in info, "Rebuild without a personal signing identity")
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", app)
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as work:
        image = Path(work) / f"{PRODUCT}.dmg"
        subprocess.run(
            ["/usr/bin/swift", ROOT / "brume/Installer.swift", work], cwd=ROOT, check=True
        )
        dmgbuild.build_dmg(
            str(image),
            f"Brume {APP_VERSION}",
            settings={
                "format": "ULFO",
                "files": [str(app)],
                "symlinks": {"Applications": "/Applications"},
                "icon": str(app / "Contents/Resources/firefox.icns"),
                "background": str(image.parent / "install.png"),
                "window_rect": ((180, 160), (680, 408)),
                "icon_locations": {"Brume.app": (183, 172), "Applications": (497, 172)},
                "icon_size": 100,
                "text_size": 14,
            },
        )
        check_image(image, app)
        result = image.replace(OUT / image.name)
        digest = checksum(result)
        (OUT / f"{result.name}.sha256").write_text(f"{digest}  {result.name}\n")
        print(f"{result}\nSHA-256  {digest}")


if __name__ == "__main__":
    main()
