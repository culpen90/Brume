# Brume

Brume is a browser for Android, Windows, Linux and macOS that searches Bing through the Tor™ network. It's an independent fork of [Tor Browser](https://gitlab.torproject.org/tpo/applications/tor-browser). The Tor Project, Mozilla and Microsoft do not maintain or endorse it.

## Brume 1.1.0-beta.1 prerelease

[Download the beta for Android, Windows, Linux or macOS](https://github.com/culpen90/Brume/releases/tag/v1.1.0-beta.1) · [Meeting helper](https://github.com/culpen90/Brume/releases/download/v1.1.0-beta.1/Brume-Meeting-Helper.zip) · [Helper SHA-256](https://github.com/culpen90/Brume/releases/download/v1.1.0-beta.1/Brume-Meeting-Helper.zip.sha256) · [All beta checksums](https://github.com/culpen90/Brume/releases/download/v1.1.0-beta.1/SHA256SUMS)

The beta adds [self-hosted Meeting Mode](brume/meeting/README.md). Pair with a temporary browser on a computer you control to listen and type in Google Meet as a guest. The helper can see and hear the meeting. It starts a separate Tor connection without bridges. Real meeting admission and live Google media remain unverified.

The beta uses the same app identifiers as the stable release. On Android it updates the installed app. Returning to an older APK can require uninstalling Brume and losing local data. Back up bookmarks before testing.

## Download Brume 1.0.0 (stable)

| Download | Processor | Verify |
| --- | --- | --- |
| [Android ARM64 (.apk)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-aarch64.apk) | Most phones and tablets (`arm64-v8a`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-aarch64.apk.sha256) |
| [Android ARMv7 (.apk)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-armv7.apk) | 32-bit ARM (`armeabi-v7a`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-armv7.apk.sha256) |
| [Android x86-64 (.apk)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-x86_64.apk) | 64-bit Intel or AMD (`x86_64`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-x86_64.apk.sha256) |
| [Windows 64-bit installer (.exe)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-x86_64-portable.exe) | Intel or AMD (`x86_64`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-x86_64-portable.exe.sha256) |
| [Windows 64-bit portable (.zip)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-x86_64-portable.zip) | Intel or AMD (`x86_64`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-x86_64-portable.zip.sha256) |
| [Windows 32-bit installer (.exe)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-i686-portable.exe) | Intel or AMD (`i686`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-i686-portable.exe.sha256) |
| [Windows 32-bit portable (.zip)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-i686-portable.zip) | Intel or AMD (`i686`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-windows-i686-portable.zip.sha256) |
| [Linux x86-64 (.tar.xz)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-linux-x86_64.tar.xz) | Intel or AMD (`x86_64`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-linux-x86_64.tar.xz.sha256) |
| [Linux ARM64 (.tar.xz)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-linux-aarch64.tar.xz) | 64-bit ARM (`aarch64`) | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-linux-aarch64.tar.xz.sha256) |
| [macOS Universal (.dmg)](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-macOS-universal.dmg) | Apple silicon or Intel | [SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-macOS-universal.dmg.sha256) |

**Security updates are manual.** See the [release notes](https://github.com/culpen90/Brume/releases/tag/v1.0.0) and the installation instructions for [Android](#android), [Windows](#windows), [Linux](#linux) or [macOS](#macos).

![Brume start page with Bing search, a lighthouse at dusk and the Check Tor button](brume/start-page.png)

## Android

Brume requires Android 8.0 or later. Choose **ARM64** for most phones and tablets. You can install Brume alongside Tor Browser.

1. Download the APK and matching SHA-256 file above. Follow the [Android guide](https://github.com/culpen90/Brume/blob/684358787f5cef17d508a924761b67ea64a588e6/brume/ANDROID.md#install) to verify the download and install it from Files.
2. Open Brume and allow a few minutes for the first Tor connection. Tap **Check Tor** to check your route.
3. Search Bing from the start page. Use the address bar to open websites or search with the engine selected in Settings.

[Signing certificate and test results](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-verification.txt) · [Android source ZIP](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-source.zip) · [Source SHA-256](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-android-source.zip.sha256) · [Build instructions](https://github.com/culpen90/Brume/blob/684358787f5cef17d508a924761b67ea64a588e6/brume/ANDROID.md#build-the-apk)

<img src="brume/android/start-page.png" alt="Brume on Android with the Bing search field, lighthouse and Check Tor button" width="288">

## Windows

Brume runs on Windows 10 or later. Choose **64-bit** (`x86_64`) for most Intel or AMD PCs and **32-bit** (`i686`) for 32-bit Windows. The installer and ZIP contain the same browser.

**The Windows packages are unsigned.** [Check the SHA-256](https://github.com/culpen90/Brume/blob/684358787f5cef17d508a924761b67ea64a588e6/brume/WINDOWS.md#first-launch), then run the installer or use **Extract All** on the ZIP. Choose a new, empty folder and open **Brume.exe**. After Tor connects, select **Check Tor** on the start page. Press **Ctrl+L** to search.

The folder contains your profile. Keep it private and outside cloud storage. See the [Windows guide](brume/WINDOWS.md) for updates, moving and removal, or learn how to [rebuild the Windows packages](https://github.com/culpen90/Brume/blob/684358787f5cef17d508a924761b67ea64a588e6/brume/README.md#build-for-windows).

## Linux

Brume requires a Linux desktop with GTK 3. Run `uname -m` to identify your processor. Download the matching archive and SHA-256 file into a new private folder, then run these commands there as a regular user.

```sh
file="Brume-1.0.0-linux-$(uname -m).tar.xz"
sha256sum -c "$file.sha256" && tar -xJf "$file" && ./brume/start-brume
```

Allow time for Tor to connect, select **Check Tor** on the start page and press **Ctrl+L** to search. To add Brume to your applications menu, run `./brume/start-brume --register-app`.

The extracted `brume` folder contains your profile. Keep it private. Its `README.md` covers updates and removal, and `Source/brume/README.md` explains how to rebuild the Linux package from the [v1.0.0 source](https://github.com/culpen90/Brume/tree/v1.0.0) and the included Linux changes.

## macOS

Requires macOS Sonoma 14 or later. The app is ad hoc signed and has **no Apple notarization**.

1. Download the DMG. Verify its SHA-256 against the [release](https://github.com/culpen90/Brume/releases/tag/v1.0.0) with `shasum -a 256 ~/Downloads/Brume-1.0.0-macOS-universal.dmg`.
2. Open the DMG, drag **Brume** to **Applications**, then eject the disk image.
3. Open **Brume** from Applications. If macOS cannot verify the developer, review [Apple’s guidance](https://support.apple.com/en-us/102445). Only if you trust the download and the checksum matches, you can use **System Settings → Privacy & Security → Open Anyway** after trying to open it. Stop if the app is reported as damaged or harmful.
4. Allow time for the first Tor connection. Select **Check Tor** on the start page to verify your route. Search on the start page or press **⌘L** to enter a search or website.

Brume starts its own Tor client, keeps its own profile and leaves the system proxy alone. Bing is the default search engine in ordinary and private windows. Search suggestions are off. If Tor stops, the browser holds address-bar searches on the connection screen until you reconnect.

## Privacy and updates

Bing sees the terms you submit and the Tor exit address. Signing in or including personal details may identify you. Some exits encounter verification pages. A positive route check confirms that request only. This fork has not had an independent security audit.

Brume 1.0.0 uses verified prebuilt engines from Tor Browser 16.0.4. Upstream automatic updates are disabled to prevent them from replacing the fork. Check [Brume releases](https://github.com/culpen90/Brume/releases/latest) for updates. For sensitive browsing, use the [official Tor Browser](https://www.torproject.org/download/).

[Desktop build and test guide](brume/README.md) · [Desktop sources](brume/SOURCES.md) · [Android sources](brume/android/SOURCES.md) · [Report a security issue privately](https://github.com/culpen90/Brume/security/advisories/new)

Tor is a trademark of The Tor Project. All rights reserved.

## Upstream

The tor-browser repository is based on Mozilla Firefox.

See the following wiki links for more information:

+ [Repository Overview](https://gitlab.torproject.org/tpo/applications/wiki/-/wikis/Development-Information/Tor-Browser/Tor-Browser-Repository-Overview)
+ [Contributing](https://gitlab.torproject.org/tpo/applications/wiki/-/wikis/Development-Information/Tor-Browser/Contributing-to-Tor-Browser)
