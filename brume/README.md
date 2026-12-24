# Building Brume on macOS

This branch starts at the upstream [16.0.4 source tag](https://gitlab.torproject.org/tpo/applications/tor-browser/-/tree/tor-browser-153.9.0esr-16.0-1-build2), commit `a2bc39eae8c51682d01c390fee3991c097e76e17`. The checkout is shallow and sparse to save disk space. Git has the source tree for that revision. Use `git sparse-checkout disable` if you need every upstream file on disk.

## Restoring the fork from the patch

Skip this step if you already have the Brume checkout. To recreate the source tree elsewhere, start in a directory containing `Brume-16.0.4.patch` and run the following commands.

```sh
git clone --sparse --depth 1 --origin upstream \
  --branch tor-browser-153.9.0esr-16.0-1-build2 \
  https://gitlab.torproject.org/tpo/applications/tor-browser.git brume-source
cd brume-source
git switch -c brume
git sparse-checkout set browser/app/profile browser/branding/tb-release \
  browser/components/abouttor browser/components/torconnect browser/config \
  browser/modules brume toolkit/components/search \
  toolkit/torbutton/chrome/locale/en-US toolkit/xre
git apply --index ../Brume-16.0.4.patch
```

The changes are staged so you can review them with `git diff --cached --stat`.

## Build and run

Use macOS with Python 3.10 or newer, Xcode command-line tools and an Apple Development signing identity in your login keychain. Run these commands from the repository root.

```sh
python3 brume/build.py --zip
python3 brume/test_build.py -v
open "$HOME/Library/Caches/local.brume.browser/build/Brume.app"
```

The script downloads the [pinned Mac release](https://dist.torproject.org/torbrowser/16.0.4/), checks its SHA-256 digest and verifies the upstream application's Apple signing chain, Tor Project team identifier and source revision. To use an existing official disk image, pass `--dmg /path/to/image.dmg`. Use `--identity` to choose a specific development identity. The app and its browser helpers must have matching team signatures. No notarization is performed.

The build uses the universal Mac engine and bundled Tor client from that release. It packages the modified frontend files from this checkout into Gecko's resource archives and applies the corresponding brand and profile path literals in both architectures of the native artifacts. It checks the exact old strings, their lengths and their counts. It does not compile Gecko from C++ and Rust. Full upstream builds require the separate Tor Browser build infrastructure.

The optional ZIP is written to `obj-brume/Brume-16.0.4-macOS.zip`. Keep the unpacked app out of synced folders. File providers can add Finder metadata that invalidates strict signature checks. For normal use place **Brume.app** in **/Applications**. The app is signed for local development, so a different Mac may require its own local build.

## Use and privacy

- Brume starts its own Tor process automatically on a fresh profile. If a connection fails, use **Connect** or **Configure Connection** to retry or configure bridges. No system proxy changes are needed.
- The Mac build uses Tor Browser's Unix socket support for SOCKS and control traffic. A regular installation stores its profile and Tor data under `~/Library/Application Support/Brume-User-Data/`. A writable portable copy outside `/Applications` normally creates a sibling `Brume-User-Data/` folder. Keep it separate from other copies.
- The homepage search form submits directly to `https://www.bing.com/search` with only the `q` parameter. The same engine is the default in ordinary and private windows. The address bar still supports other engines through settings. No Bing autocomplete endpoint is configured.
- Use **Check Tor** on the start page or visit [the Tor Project checker](https://check.torproject.org/). A successful check verifies that request. It cannot establish anonymity or rule out every possible leak. Bing can see the query and the Tor exit address. Accounts and personally identifying terms can link activity to you. Bing may show a verification page, regional results or an error for some Tor exits.
- The start page is in English. Other browser controls retain the upstream localization resources. The Bing icon comes from the upstream Firefox top sites artwork at `browser/components/topsites/content/tippytop/images/bing-com@2x.svg`. To regenerate the Mac icon assets after editing the Brume mark, run `swift brume/Icons.swift`.
- The upstream [license notices](../LICENSE) remain applicable. This is an independent local fork. Review [Tor's guidance](https://www.torproject.org/about/trademark/) before distributing a modified build.

## Verification

The offline tests inspect the signed result, engine definitions, privacy preferences, profile paths and packaged files. For live verification use the optional commands below. They make real requests through Tor to Bing and the Tor Project.

```sh
python3 brume/smoke.py --disconnect --preview obj-brume/preview.png
python3 brume/smoke.py --manual
```

Each run clones the app into a fresh local temporary directory, uses a disposable profile and enables local WebDriver control for that test process only. The disconnect test stops only its own Tor child, checks that a typed URL stays on the recovery screen, restarts Tor and checks the route again. The manual test submits a query before connecting, then checks that its punctuation survives the redirect. Slow relays may need a longer `--timeout`. The installed app never starts WebDriver by default.

## Security updates

Do not rely on an old build. Official update packages would replace this fork with the upstream application. The packaged policy prevents that, so updates are manual. Compare the version in the About window with the [current Tor Browser release](https://www.torproject.org/download/). Use the current official browser while waiting for a refreshed build.

For each update, fetch the matching release tag from `upstream`, reapply the Brume changes and review upstream changes to Tor startup, URL handling, search settings and the Mac packaging layout. Update the version, source stamp and verified image digest in `build.py`. Verify the [official image signature](https://support.torproject.org/tor-browser/getting-started/verifying-tor-browser/) and check the embedded source stamp against the tag. Rebuild and run both sets of tests before replacing a local installation.
