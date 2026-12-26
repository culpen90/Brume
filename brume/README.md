# Building Brume

Brume 1.0.0 is based on the upstream [16.0.4 source tag](https://gitlab.torproject.org/tpo/applications/tor-browser/-/tree/tor-browser-153.9.0esr-16.0-1-build2), commit `a2bc39eae8c51682d01c390fee3991c097e76e17`. The [first GitHub commit](https://github.com/culpen90/Brume/commit/d7d3c17a7db7bff945d44445a51e624f3e4f95f8) contains the entire tagged source tree. The earlier Firefox and Tor Browser histories remain upstream.

## Meeting Mode preview

Use the current checkout for [Meeting Mode](meeting/README.md). The original 1.0.0 source tag predates this feature. Desktop builds package the helper separately as `Brume-Meeting-Helper.zip` in the browser resources. Its programs run only when started by the user. An Android client can connect to the same helper on a computer. The Android source ZIP includes the helper source.

For a disposable desktop test, use `--meeting-only` with the platform's `brume/smoke.py` command below. To exercise a live one-time onion link, start a test helper and use `--meeting-live` instead. The test prompts for the pairing link and opens a deliberately invalid Meet code without requesting admission. Use the same switches with `brume/smoke_android.py` on a disposable Android emulator. See [offline helper tests](meeting/README.md#offline-verification) for synthetic media checks.

## Get the source

If your checkout already has the packager, continue to [Windows](#build-for-windows), [Linux](#build-for-linux) or [macOS](#build-for-macos). To rebuild from a Windows or Linux package, start with the v1.0.0 source and copy in the supplied changes.

```sh
git clone --filter=blob:none --sparse --depth 1 --branch v1.0.0 \
  https://github.com/culpen90/Brume.git brume-source
cd brume-source
git sparse-checkout set browser/app/profile browser/base/content browser/branding/tb-release \
  browser/components/abouttor browser/components/torconnect browser/config \
  browser/modules brume toolkit/components/search \
  toolkit/torbutton/chrome/locale/en-US toolkit/xre
```

From the checkout root, copy the contents of the extracted `Source` directory over the checkout. Use `cp -R /path/to/extracted/brume/Source/. .` in a shell or `Copy-Item -Recurse -Force "C:\path\to\Brume\Source\*" .` in PowerShell. The original v1.0.0 tag alone contains only the Mac packager.

## Restoring the fork from the patch

Skip this step if you already have the Brume checkout. To recreate the source tree elsewhere, start in a directory containing `Brume-1.0.0.patch` and run the following commands.

```sh
git clone --sparse --depth 1 --origin upstream \
  --branch tor-browser-153.9.0esr-16.0-1-build2 \
  https://gitlab.torproject.org/tpo/applications/tor-browser.git brume-source
cd brume-source
git switch -c brume
git sparse-checkout set .github browser/app/profile browser/base/content browser/branding/tb-release \
  browser/components/abouttor browser/components/torconnect browser/config \
  browser/modules brume toolkit/components/search \
  toolkit/torbutton/chrome/locale/en-US toolkit/xre
git apply --index ../Brume-1.0.0.patch
```

The changes are staged so you can review them with `git diff --cached --stat`.

## Build for Windows

Use Python 3.12 or newer, [uv](https://docs.astral.sh/uv/), curl, recent [7-Zip](https://www.7-zip.org/), [LLVM-MinGW](https://github.com/mstorsjo/llvm-mingw/releases) and [NSIS 3](https://nsis.sourceforge.io/). Put `7zz` or `7z`, the MinGW-w64 `gcc` and `windres` tools for the selected architecture and `makensis` on PATH. The compiler names start with `x86_64-w64-mingw32-` or `i686-w64-mingw32-`. You can build on Windows, Linux or macOS.

```sh
uv run --script brume/windows.py --arch all
uv run --script brume/test_windows.py obj-brume/Brume-1.0.0-windows-x86_64-portable.zip -v
uv run --script brume/test_windows.py obj-brume/Brume-1.0.0-windows-i686-portable.zip -v
```

The default target is `x86_64`. Use `--arch i686` for 32-bit Windows. Pass `--zip-only` to both scripts to skip NSIS. To use a local input, pass `--installer /path/to/tor-browser-windows-x86_64-portable-16.0.4.exe` for a single architecture. The build checks the pinned SHA-256 before unpacking the [official installer](https://dist.torproject.org/torbrowser/16.0.4/) with 7-Zip. It checks the architecture, channel, version and source stamp, installs the shared Brume resources and updates the native display name, Windows icons and version information. The Gecko library, Tor client and transports come from the pinned release.

The unsigned installer, ZIP and SHA-256 files are in `obj-brume/`. See the [Windows guide](WINDOWS.md) for installation. Both packages include a native launcher that starts the bundled browser with the correct working directory. They use the upstream portable profile layout. Windows uses loopback TCP for SOCKS and control on ports 9250 and 9251 to avoid conflicts with the usual Tor Browser ports.

The offline tests check the browser settings, architecture, icons, portable profile and packaged files. On Windows they run the installer twice in a temporary directory to check that an existing profile is protected. On other systems they compare the installer payload with the ZIP using 7-Zip. To test on Windows, close any running Brume copy, then run the following in PowerShell. The first check stops before connecting. The others make live requests to Bing and the Tor Project. Use `--recovery-only` in place of `--disconnect` to verify the Tor route, local listeners and restart independently of Bing.

```powershell
$zip = "obj-brume/Brume-1.0.0-windows-x86_64-portable.zip"
python brume/smoke.py --windows $zip --startup-only
uv run --with psutil brume/smoke.py --windows $zip --disconnect
python brume/smoke.py --windows $zip --manual
```

## Build for Linux

Use Python 3.12 or newer with LZMA support and curl on Linux or macOS. The script can assemble either Linux architecture on either host. The default is the host CPU. Use `--arch x86_64` for Intel/AMD, `--arch aarch64` for ARM64 or `--arch all` for both.

```sh
python3 brume/linux.py --arch all
python3 brume/test_linux.py obj-brume/Brume-1.0.0-linux-x86_64.tar.xz -v
python3 brume/test_linux.py obj-brume/Brume-1.0.0-linux-aarch64.tar.xz -v
```

The archives and their `.sha256` files are in `obj-brume/`. For use on a matching Linux desktop, follow the [Linux instructions](LINUX.md). The build downloads the [official Linux releases](https://dist.torproject.org/torbrowser/16.0.4/) or uses the Tor Project archive if the release has rotated. Pass `--archive /path/to/tor-browser-linux-x86_64-16.0.4.tar.xz --arch x86_64` for an offline build. Both paths verify the pinned SHA-256 before extracting and check the release, architecture and source stamp.

The Linux build uses the prebuilt Gecko engine, Tor client, transports, NoScript and fonts. It installs Brume's shared browser resources and update policy, replaces the display name in `firefox.real` with an equal-size padded string and supplies a portable launcher and icons. It keeps the upstream Linux in-bundle profile layout. The Tor control and SOCKS endpoints use private Unix sockets. No system Tor service is needed.

The offline checks verify package contents, native architectures, the initial profile and shared browser settings. On Linux as a regular user they also check shortcut registration with a temporary home. Install `desktop-file-utils` to include desktop entry validation. To exercise the browser on a matching Linux system with GTK 3 and procps, run the following commands as a regular user. These tests make live requests to the Tor Project and Bing.

```sh
package="obj-brume/Brume-1.0.0-linux-$(uname -m).tar.xz"
python3 brume/smoke.py --linux "$package" --disconnect
python3 brume/smoke.py --linux "$package" --manual
```

## Build for macOS

Use macOS 14 or later with Python 3.10 or newer and recent Xcode command-line tools. The default build needs no Apple account. Run these commands from the repository root.

```sh
python3 brume/build.py
python3 brume/test_build.py -v
open "$HOME/Library/Caches/io.github.culpen90.brume/build/Brume.app"
```

The script downloads the [pinned Mac release](https://dist.torproject.org/torbrowser/16.0.4/), checks its SHA-256 digest and verifies the upstream application's Apple signing chain, Tor Project team identifier and source revision. To use an existing official disk image, pass `--dmg /path/to/image.dmg`. The [Tor Project archive](https://archive.torproject.org/tor-package-archive/torbrowser/16.0.4/) can supply older images after the main mirror rotates.

The build uses the universal Mac engine and bundled Tor client from that release. It packages the modified frontend files from this checkout into Gecko's resource archives and applies the corresponding brand and profile path literals in both architectures of the native artifacts. It checks the exact old strings, their lengths and their counts. It does not compile Gecko from C++ and Rust. Full upstream builds require the separate Tor Browser build infrastructure.

Brume uses hardened runtime and ad hoc signing. Ad hoc signatures have no Apple developer team ID. The app and browser helpers use [library load constraints](https://developer.apple.com/videos/play/wwdc2023/10266/) in place of same-team library validation. They permit the bundled library code hashes for both architectures and files protected by System Integrity Protection, including Apple’s Rosetta translation cache. macOS 14 is the minimum because earlier systems do not enforce these constraints. There is no Developer ID signature or notarization. For a personal build with a local identity, pass `--identity "Apple Development"`.

## Package for macOS

With [uv](https://docs.astral.sh/uv/) installed, run `uv run --script brume/package.py` after a default build. This creates `obj-brume/Brume-1.0.0-macOS-universal.dmg` and a SHA-256 file. The packager uses Swift and dmgbuild, verifies the image, mounts it read-only, compares it to the original build and runs the offline tests against the copy in the DMG. It rejects local development signatures. Binary signatures, build metadata and filesystem timestamps can differ between builds.

For a local ZIP, use `python3 brume/build.py --zip`. Keep the unpacked app out of synced folders. File providers can add Finder metadata that invalidates strict signature checks. For normal use place **Brume.app** in **/Applications**.

## Use and privacy

- Brume starts its own Tor process automatically on a fresh profile. If a connection fails, use **Connect** or **Configure Connection** to retry or configure bridges. No system proxy changes are needed.
- The Mac build uses Tor Browser's Unix socket support for SOCKS and control traffic. A regular installation stores its profile and Tor data under `~/Library/Application Support/Brume-User-Data/`. A writable portable copy outside `/Applications` normally creates a sibling `Brume-User-Data/` folder. Keep it separate from other copies.
- The homepage search form submits directly to `https://www.bing.com/search` with only the `q` parameter. The same engine is the default in ordinary and private windows. The address bar still supports other engines through settings. No Bing autocomplete endpoint is configured.
- Use **Check Tor** on the start page or visit [the Tor Project checker](https://check.torproject.org/). A successful check verifies that request. It cannot establish anonymity or rule out every possible leak. Bing can see the query and the Tor exit address. Accounts and personally identifying terms can link activity to you. Bing may show a verification page, regional results or an error for some Tor exits.
- The start page is in English. Other browser controls retain the upstream localization resources. The Bing icon comes from the upstream Firefox top sites artwork at `browser/components/topsites/content/tippytop/images/bing-com@2x.svg`. To regenerate the Mac icon assets after editing the Brume mark, run `swift brume/Icons.swift`.
- See [source and license notices](SOURCES.md) and the [Tor Project’s trademark policy](https://www.torproject.org/about/trademark/).

## Verification

The offline tests inspect the signed result, engine definitions, privacy preferences, profile paths and packaged files. For live verification use the optional commands below. They make real requests through Tor to Bing and the Tor Project.

```sh
python3 brume/smoke.py --disconnect --preview obj-brume/preview.png
python3 brume/smoke.py --manual
```

Each run clones the Mac app or extracts the Linux or Windows package into a fresh local temporary directory, uses a disposable profile and enables local WebDriver control for that test process only. The disconnect test stops only its own Tor child, checks that a typed URL stays on the recovery screen, restarts Tor and checks the route again. The manual test submits a query before connecting, then checks that its punctuation survives the redirect. Slow relays may need a longer `--timeout`. The installed app never starts WebDriver by default. To test a particular slice of the universal Mac binary, pass `--arch arm64` or `--arch x86_64`. Running the Intel Mac build on Apple silicon requires Rosetta.

## Security updates

Do not rely on an old build. Official update packages would replace this fork with the upstream application. The packaged policy prevents that, so updates are manual. Compare Brume with [published releases](https://github.com/culpen90/Brume/releases) and the base version in the About window with the [current Tor Browser release](https://www.torproject.org/download/). Use the current official browser while waiting for a refreshed build.

For each update, fetch the matching release tag from [upstream](https://gitlab.torproject.org/tpo/applications/tor-browser), reapply the Brume changes and review upstream changes to Tor startup, URL handling, search settings and platform launchers. Verify [the upstream signatures](https://support.torproject.org/tor-browser/getting-started/verifying-tor-browser/) on the Mac image, Linux archives and Windows installers and check their source stamps against the tag. Update the version, source stamp and digests in `build.py`, `linux.py` and `windows.py`, the two About views and the source notices. Rebuild and run offline and live checks before replacing a local installation.
