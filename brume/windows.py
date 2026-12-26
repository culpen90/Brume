#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pefile==2024.8.26", "pillow==13.0.0"]
# ///
"""Build portable Windows editions of Brume from verified Tor Browser installers."""

import argparse
import io
import json
import shutil
import struct
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

import pefile
from PIL import Image

from build import (
    APP_VERSION,
    BETA,
    BRAND,
    MEETING,
    OUT,
    RELEASE_VERSION,
    REVISION,
    ROOT,
    SHORT_BUILD,
    VERSION,
    checksum,
    download,
    replace_count,
    require,
    resources,
    run,
)

WINDOWS_VERSION = f"{RELEASE_VERSION}.{BETA or 65535}"
DIGESTS = {
    "x86_64": "ef457b65ffcaeff5f5b54ca8e9c0feaf69e225dc1c571f508c6bf31472982578",
    "i686": "9d0db0e5f4480ec22f7b27c1b8bd1c67201b24e18b39d575554bfef6c237c6c9",
}
SOURCES = (
    *("brume/meeting/" + name for name in MEETING),
    "browser/app/profile/000-tor-browser.js",
    "brume/build.py",
    "brume/windows.py",
    "brume/windows.rc",
    "brume/windows.nsi",
    "brume/start-brume.c",
    "brume/tor.exe.manifest",
    "brume/smoke.py",
    "brume/test_build.py",
    "brume/test_windows.py",
    "brume/WINDOWS.md",
    "brume/README.md",
    "brume/SOURCES.md",
)


def product(arch):
    return f"Brume-{APP_VERSION}-windows-{arch}-portable"


def extract(installer, target, *files):
    tool = shutil.which("7zz") or shutil.which("7z")
    require(tool, "Install 7-Zip and put 7zz or 7z on PATH")
    run(tool, "x", "-y", "-bso0", f"-o{target}", installer, *files)


def release(arch, installer, work):
    name = f"tor-browser-windows-{arch}-portable-{VERSION}.exe"
    cache = OUT / name
    if installer is None:
        installer = cache if cache.exists() else work / name
        if installer != cache:
            download(name, installer)
    require(checksum(installer) == DIGESTS[arch], f"Unexpected {arch} installer checksum")
    if installer == work / name:
        installer = installer.replace(cache)
    bundle = work / "Brume"
    extract(installer, bundle, "Browser")
    browser = bundle / "Browser"
    meta = json.loads((browser / "tbb_version.json").read_bytes())
    require(
        meta
        == {
            "version": VERSION,
            "architecture": f"windows-{arch}",
            "channel": "release",
        },
        "Unexpected Windows release",
    )
    ini = (browser / "application.ini").read_text()
    require(f"SourceStamp={REVISION}\n" in ini, "Source and app do not match")
    print(
        f"Verified {arch} release checksum, architecture and source revision.",
        flush=True,
    )
    return bundle


def icons(work, browser):
    frames = {}
    for size in (16, 32, 48, 64, 128, 256):
        with Image.open(BRAND / f"default{size}.png") as icon:
            require(icon.size == (size, size), "Unexpected icon dimensions")
            data = io.BytesIO()
            icon.save(data, "PNG", optimize=True, icc_profile=None)
            frames[size] = data.getvalue()
    with (work / "brume.ico").open("wb") as ico:
        ico.write(struct.pack("<HHH", 0, 1, len(frames)))
        offset = 6 + 16 * len(frames)
        for size, frame in frames.items():
            n = size % 256
            ico.write(struct.pack("<BBBBHHII", n, n, 0, 0, 1, 32, len(frame), offset))
            offset += len(frame)
        ico.writelines(frames.values())
    with Image.open(BRAND / "default256.png") as icon:
        for size in (70, 150):
            tile = browser / f"browser/VisualElements/VisualElements_{size}.png"
            icon.resize((size, size), Image.Resampling.LANCZOS).save(tile)
        header = Image.new("RGB", (150, 57), "white")
        mark = icon.resize((56, 56), Image.Resampling.LANCZOS)
        header.paste(mark, (88, 0), mark)
        header.save(work / "header.bmp")
    manifest = browser / "firefox.VisualElementsManifest.xml"
    manifest.write_bytes(replace_count(manifest.read_bytes(), b"#271339", b"#091f33", 1))
    return frames


def native_identity(path, frames, arch):
    data = path.read_bytes()
    for old, new, encoding in [
        ("\0Firefox\0Tor Browser\0", "\0Firefox\0Brume\0", "ascii"),
        ("\0Tor Browser Launcher\0", "\0Brume Launcher\0", "utf-16le"),
    ]:
        expected = old.encode(encoding)
        data = replace_count(data, expected, new.encode(encoding).ljust(len(expected), b"\0"), 1)
    pe = pefile.PE(data=data, fast_load=True)
    require(pe.FILE_HEADER.Machine == {"x86_64": 0x8664, "i686": 0x14C}[arch], "Wrong CPU")
    require(
        not pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size,
        "Unexpected signed browser binary",
    )
    pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]]
    )
    data = bytearray(data)
    table = pe.FileInfo[0][0].StringTable[0]
    for key, value in [
        (b"ProductName", "Brume"),
        (b"FileDescription", "Brume"),
        (b"InternalName", "Brume"),
        (b"CompanyName", "Brume"),
        (b"ProductVersion", SHORT_BUILD),
    ]:
        name, start = table.entries_offsets[key]
        length = table.entries_lengths[key][1]
        require(len(value) <= length, "Version resource too small")
        struct.pack_into("<H", data, name - 4, len(value) + 1)
        data[start : start + 2 * length] = value.ljust(length, "\0").encode("utf-16le")
    version = pe.VS_FIXEDFILEINFO[0]
    major, minor, patch, revision = map(int, WINDOWS_VERSION.split("."))
    struct.pack_into(
        "<II",
        data,
        version.get_field_absolute_offset("ProductVersionMS"),
        major << 16 | minor,
        patch << 16 | revision,
    )

    def entries(kind):
        root = next(e for e in pe.DIRECTORY_ENTRY_RESOURCE.entries if e.id == kind)
        return {e.id: e.directory.entries[0].data.struct for e in root.directory.entries}

    # Windows reads both the icon group and its individual resource lengths.
    groups = entries(pefile.RESOURCE_TYPE["RT_GROUP_ICON"])
    images = entries(pefile.RESOURCE_TYPE["RT_ICON"])
    for group_id in (1, 32512):
        group = groups[group_id]
        start = pe.get_offset_from_rva(group.OffsetToData)
        require(
            struct.unpack_from("<HHH", data, start) == (0, 1, len(frames)),
            "Wrong icon group",
        )
        for index in range(len(frames)):
            item = start + 6 + 14 * index
            frame = frames[data[item] or 256]
            image = images[struct.unpack_from("<H", data, item + 12)[0]]
            pos = pe.get_offset_from_rva(image.OffsetToData)
            require(len(frame) <= image.Size, "Icon does not fit resource")
            data[pos : pos + image.Size] = frame.ljust(image.Size, b"\0")
            struct.pack_into("<I", data, image.get_field_absolute_offset("Size"), len(frame))
            struct.pack_into("<I", data, item + 8, len(frame))
    path.write_bytes(data)


def launcher(bundle, arch):
    work = bundle.parent
    prefix = f"{arch}-w64-mingw32-"
    rc = (ROOT / "brume/windows.rc").read_text()
    (work / "brume.rc").write_text(
        f"#define BRUME_VERSION {WINDOWS_VERSION.replace('.', ',')}\n"
        f'#define BRUME_VERSION_STRING "{APP_VERSION}"\n' + rc
    )
    run(prefix + "windres", "-O", "coff", "brume.rc", "brume.res.o", cwd=work)
    run(
        prefix + "gcc",
        "-Os",
        "-Wall",
        "-Werror",
        "-municode",
        "-mwindows",
        "-s",
        "-Wl,--no-insert-timestamp",
        ROOT / "brume/start-brume.c",
        "brume.res.o",
        "-o",
        Path(bundle.name) / "Brume.exe",
        cwd=work,
    )


def customize(bundle, arch):
    browser = bundle / "Browser"
    resources(browser, windows=True)
    (browser / "TorBrowser/Data/Tor").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "brume/tor.exe.manifest", browser / "TorBrowser/Tor/tor.exe.manifest")
    frames = icons(bundle.parent, browser)
    native_identity(browser / "firefox.exe", frames, arch)
    launcher(bundle, arch)
    (browser / "Brume-Version").write_bytes(
        f"Brume {APP_VERSION} (Tor Browser {VERSION})\n".encode()
    )
    shutil.copyfile(ROOT / "brume/WINDOWS.md", bundle / "README.md")
    for path in SOURCES:
        dest = bundle / "Source" / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, dest)


def package(bundle, arch, zip_only):
    work = bundle.parent
    archive = work / f"{product(arch)}.zip"
    ini = (bundle / "Browser/application.ini").read_text()
    build_id = next(line[8:] for line in ini.splitlines() if line.startswith("BuildID="))
    stamp = datetime.strptime(build_id, "%Y%m%d%H%M%S").timetuple()[:6]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(bundle.rglob("*"), key=Path.as_posix):
            name = path.relative_to(work).as_posix()
            info = zipfile.ZipInfo(name + "/" if path.is_dir() else name, stamp)
            info.create_system = 0
            info.external_attr = 0x10 if path.is_dir() else 0x20
            if path.is_dir():
                z.writestr(info, b"")
            else:
                info.compress_type = zipfile.ZIP_DEFLATED
                with path.open("rb") as src, z.open(info, "w") as dst:
                    shutil.copyfileobj(src, dst)
    results = [archive]
    if not zip_only:
        installer = archive.with_suffix(".exe")
        shutil.copyfile(ROOT / "brume/windows.nsi", work / "windows.nsi")
        run(
            "makensis",
            "-V2",
            f"-DVERSION={APP_VERSION}",
            f"-DNUMERIC_VERSION={WINDOWS_VERSION}",
            f"-DARCH={arch}",
            f"-DOUTPUT={installer.name}",
            *(["-DX64"] if arch == "x86_64" else []),
            "windows.nsi",
            cwd=work,
        )
        results.append(installer)
    for result in results:
        digest = checksum(result)
        sums = result.with_name(result.name + ".sha256")
        sums.write_bytes(f"{digest}  {result.name}\n".encode())
        result.replace(OUT / result.name)
        sums.replace(OUT / sums.name)
        print(f"{OUT / result.name}\nSHA-256  {digest}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=[*DIGESTS, "all"], default="x86_64")
    parser.add_argument(
        "--installer", type=Path, help="Local official Windows installer for one CPU"
    )
    parser.add_argument("--zip-only", action="store_true", help="Skip the NSIS installer")
    args = parser.parse_args()
    if args.arch == "all" and args.installer:
        parser.error("--installer requires a single architecture")
    OUT.mkdir(exist_ok=True)
    for arch in DIGESTS if args.arch == "all" else [args.arch]:
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            bundle = release(arch, args.installer, Path(tmp))
            customize(bundle, arch)
            package(bundle, arch, args.zip_only)


if __name__ == "__main__":
    main()
