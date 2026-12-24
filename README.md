# Brume

Brume is a macOS browser that searches Bing through the Tor™ network. It's an independent fork of [Tor Browser](https://gitlab.torproject.org/tpo/applications/tor-browser). The Tor Project, Mozilla and Microsoft do not maintain or endorse it.

**[Download Brume 1.0.0 for Mac](https://github.com/culpen90/Brume/releases/download/v1.0.0/Brume-1.0.0-macOS-universal.dmg)** · [Release notes and checksums](https://github.com/culpen90/Brume/releases/tag/v1.0.0) · [Build from source](brume/README.md)

Requires macOS Sonoma 14 or later. The universal disk image includes Brume.app for Apple silicon and Intel. The app is ad hoc signed and has **no Apple notarization**. Security updates are **manual**.

![Brume start page with Bing search, a lighthouse at dusk and the Check Tor button](brume/start-page.png)

## Install and browse

1. Download the DMG. Verify its SHA-256 against the [release](https://github.com/culpen90/Brume/releases/tag/v1.0.0) with `shasum -a 256 ~/Downloads/Brume-1.0.0-macOS-universal.dmg`.
2. Open the DMG, drag **Brume** to **Applications**, then eject the disk image.
3. Open **Brume** from Applications. If macOS cannot verify the developer, review [Apple’s guidance](https://support.apple.com/en-us/102445). Only if you trust the download and the checksum matches, you can use **System Settings → Privacy & Security → Open Anyway** after trying to open it. Stop if the app is reported as damaged or harmful.
4. Allow time for the first Tor connection. Select **Check Tor** on the start page to verify your route. Search on the start page or press **⌘L** to enter a search or website.

Brume starts its own Tor client, keeps its own profile and leaves the system proxy alone. Bing is the default search engine in ordinary and private windows. Search suggestions are off. If Tor stops, the browser holds address-bar searches on the connection screen until you reconnect.

## Privacy and updates

Bing sees the terms you submit and the Tor exit address. Signing in or including personal details may identify you. Some exits encounter verification pages. A positive route check confirms that request only. This fork has not had an independent security audit.

Brume 1.0.0 uses the verified prebuilt Mac engine from Tor Browser 16.0.4. Upstream automatic updates are disabled to prevent them from replacing the fork. Check [Brume releases](https://github.com/culpen90/Brume/releases/latest) for updates. For sensitive browsing, use the [official Tor Browser](https://www.torproject.org/download/).

[Build and test guide](brume/README.md) · [Sources and licenses](brume/SOURCES.md) · [Report a security issue privately](https://github.com/culpen90/Brume/security/advisories/new)

Tor is a trademark of The Tor Project. All rights reserved.

## Upstream

The tor-browser repository is based on Mozilla Firefox.

See the following wiki links for more information:

+ [Repository Overview](https://gitlab.torproject.org/tpo/applications/wiki/-/wikis/Development-Information/Tor-Browser/Tor-Browser-Repository-Overview)
+ [Contributing](https://gitlab.torproject.org/tpo/applications/wiki/-/wikis/Development-Information/Tor-Browser/Contributing-to-Tor-Browser)
