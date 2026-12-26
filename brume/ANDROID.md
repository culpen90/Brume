# Brume for Android

Brume 1.1.0-beta.1 uses the Android frontend, GeckoView engine, Tor client, bridges and NoScript from Tor Browser 16.0.4. It runs on Android 8.0 (API 26) or later. It uses its own app ID, `io.github.culpen90.brume`, and can coexist with the official browser. It does not require a separate Tor app or a change to Android's network settings.

## Meeting Mode preview

Choose **Meeting Mode** on the start page. You can also paste a Google Meet link into the start-page search field. Pair with the [meeting helper](meeting/README.md) running on your own computer. You can listen and type without granting a device permission. The helper uses a separate Tor connection without the phone's bridge settings. For testing, `brume/smoke_android.py` accepts `--meeting-only` or `--meeting-live` with the normal emulator arguments.

## Install

Choose the APK for the processor that Android uses. With [ADB](https://developer.android.com/tools/adb) connected, `adb shell getprop ro.product.cpu.abi` prints the ABI.

| Android ABI | APK |
| --- | --- |
| `arm64-v8a` (most current phones and tablets) | `Brume-1.1.0-beta.1-android-aarch64.apk` |
| `armeabi-v7a` (32-bit ARM) | `Brume-1.1.0-beta.1-android-armv7.apk` |
| `x86_64` (64-bit Intel or AMD) | `Brume-1.1.0-beta.1-android-x86_64.apk` |

All three builds include Tor and Lyrebird. The upstream x86-64 APK omits the Conjure transport, so Conjure is available only on ARM.

1. Obtain the APK and matching `.sha256` from a trusted source. Check the digest on your computer. On macOS, for example, run `shasum -a 256 -c Brume-1.1.0-beta.1-android-aarch64.apk.sha256` in the download directory. To inspect the signing certificate, use `apksigner verify --print-certs Brume-1.1.0-beta.1-android-aarch64.apk` and compare the SHA-256 fingerprint with one you trust.
2. Transfer the APK to your Android device and open it from Files. If prompted, allow that source to install the app. You can turn the permission off again after installation. See [Android's installation guidance](https://support.google.com/android/answer/9457058).
3. Open **Brume**. The first Tor connection may take a few minutes. If needed, use **Configure connection** to set up a bridge. Tap **Check Tor** on the start page. If Tor stops, use **Restart Tor process**, then **Connect** if prompted. Check the route again.

The beta uses the same package and signing certificate as Brume 1.0.0. It installs as an update. Android can block downgrades. Uninstalling to return to an older version deletes local app data. Export important bookmarks first.

## Browsing and updates

The start page sends your submitted search to Bing. The address bar accepts URLs and uses Bing by default. **Settings → Search** changes the address bar engine. The Bing plugin has no suggestions endpoint. Android keyboards have their own settings. Use **Settings → Security Level** to change the protections for sites. Screenshots are blocked by default.

Bing sees the submitted terms and a Tor exit address. Accounts and personal details can identify you. Some exits receive a challenge or an error. The route check applies to that request only. This independent fork has not had a security audit. For sensitive browsing use the [official Tor Browser](https://www.torproject.org/download/).

Updates are manual. Check [Brume releases](https://github.com/culpen90/Brume/releases) for a newer Android build and compare its base version with the Tor Project release. Install an update with the same app ID and signing key. Uninstalling removes the app's private data. Files already saved in Downloads can remain.

## Build the APK

Use the current Brume checkout or extract `Brume-1.1.0-beta.1-android-source.zip`. Run commands from the directory containing `brume/`. The source ZIP includes the inputs for this packager. See [Android sources and notices](android/SOURCES.md) for the upstream source tree and licenses.

On macOS or Linux, install [uv](https://docs.astral.sh/uv/), curl, a JDK with Java 17 support, [Apktool](https://apktool.org/) 3.0.3, and the Android SDK with platform 36, Build Tools 36.0.0 and the latest Command-line Tools. Add Platform Tools and an ARM64 or x86-64 emulator for live checks. Set `JAVA_HOME` and `ANDROID_HOME`. Brume uses `$HOME/Library/Android/sdk` as a fallback on macOS.

For a first personal build, create a dedicated signing key once. The script refuses to overwrite an existing key.

```sh
uv run --script brume/android.py --create-key
```

Keep both files in `~/.android/brume/` private and back them up securely. They are needed to sign compatible updates. Each personal key produces its own certificate. You can instead supply an existing single-password keystore with `--keystore /path/to/key.p12 --alias brume` and set `BRUME_KEYSTORE_PASSWORD` privately in the environment. Keep signing material outside the checkout.

Subsequent builds reuse your key. ARM64 is the default. Pass `--arch armv7`, `--arch x86_64` or `--arch all` to select other outputs.

```sh
uv run --script brume/android.py --arch all
```

Outputs go to `obj-brume/`. The script verifies the official APK digest, Android signing certificate, ABI and source revision. It downloads the pinned APK from the Tor Project or uses a cached copy. For an offline build with dependencies already installed, pass `--apk /path/to/tor-browser-android-aarch64-16.0.4.apk` for one architecture.

The packager compiles the native Android start page with javac and D8. The small [Compose adapter](android/HomePage.smali) binds it to the existing home screen and opens URLs through the browser's own tab handling. Apktool rebuilds Android resources and the affected frontend DEX. The browser libraries, transports and NoScript stay byte-for-byte identical to the matching original. The build also updates the bundled search plugins, Gecko search definitions, branding and automatic connection defaults. It regenerates the Gecko archive checksum, aligns the APK with [zipalign](https://developer.android.com/tools/zipalign) and signs and verifies it with [apksigner](https://developer.android.com/tools/apksigner).

## Verify a build

Run the offline checks on each APK. They require the original pinned APK in `obj-brume/` or via `--upstream /path/to/original.apk`. To check a particular signer, add `--certificate` with the lower-case SHA-256 certificate digest.

```sh
for arch in aarch64 armv7 x86_64
do
  uv run --python 3.12 brume/test_android.py "obj-brume/Brume-1.1.0-beta.1-android-$arch.apk" -v
done
```

For live checks, start a disposable, unlocked, English-language Android emulator in portrait orientation. Use a fresh profile and its serial from `adb devices`. This command installs or updates the app, restarts it, declines the optional notification prompt if shown, opens the Tor Project checker and submits two sample Bing searches. The optional `--disconnect` flag requires an AOSP test image with `su`. It stops only the Tor child of the running Brume process, restarts it through the UI and checks the route again.

```sh
uv run --python 3.12 brume/smoke_android.py --serial emulator-5554 \
  --install obj-brume/Brume-1.1.0-beta.1-android-aarch64.apk --disconnect
```

The adapter and the resources it uses are specific to this upstream revision. Before updating, [verify the upstream signatures](https://support.torproject.org/tor-browser/getting-started/verifying-tor-browser/) and review each architecture, host activity, navigation callback, preference and search configuration. Update the release metadata and increase the Android version code. Repeat offline and emulator verification.
