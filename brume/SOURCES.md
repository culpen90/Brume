# Brume 1.1.0-beta.1 source and notices

Brume is an independent, modified build of Tor™ Browser 16.0.4 for Windows, macOS and Linux.
The Tor Project, Mozilla and Microsoft do not produce or endorse Brume.
Tor is a trademark of The Tor Project. All rights reserved. Other names and
marks belong to their respective owners.

## Source code

The [v1.1.0-beta.1 source tree](https://github.com/culpen90/Brume/tree/v1.1.0-beta.1)
includes the browser code, Meeting Mode helper, artwork and build scripts for all
four platforms. Follow `brume/README.md` for desktop builds and `brume/ANDROID.md`
for Android builds. The Windows and Linux packages include platform build files
in `Source/`.

* [Upstream browser source](https://gitlab.torproject.org/tpo/applications/tor-browser/-/tree/a2bc39eae8c51682d01c390fee3991c097e76e17)
* [Tor Browser 16.0.4 release artifacts](https://dist.torproject.org/torbrowser/16.0.4/) and [build recipes, patches and dependency versions](https://gitlab.torproject.org/tpo/applications/tor-browser-build/-/tree/tbb-16.0.4-build2)
* [Tor 0.4.9.18](https://gitlab.torproject.org/tpo/core/tor/-/tree/tor-0.4.9.18), [OpenSSL 3.5.10](https://github.com/openssl/openssl/tree/openssl-3.5.10) and [libevent 2.1.13](https://github.com/libevent/libevent/tree/release-2.1.13-stable)
* [Lyrebird 0.10.0](https://gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/lyrebird/-/tree/0.10.0) and [Conjure](https://gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/conjure/-/tree/14e660f0a64bcbb2b55f01f69c1aafdfd5a6dcfa)
* [NoScript source and build system](https://github.com/hackademix/noscript/tree/13.6.40) and [the packaged 13.6.40.1984 extension](https://dist.torproject.org/torbrowser/noscript/noscript-13.6.40.1984.xpi). The XPI in `distribution/extensions` is a ZIP containing the extension scripts and license.

## Licenses

Original licenses and copyright notices continue to apply to upstream files.
The Brume changes are available under the [Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/)
where the original files permit it. Modified files under other terms retain
those terms. The Bing icon comes from the upstream Firefox top sites artwork.

The Windows launcher is built with [MinGW-w64](https://www.mingw-w64.org/)
and the portable installer uses [NSIS](https://nsis.sourceforge.io/License).
Open `about:license` in Brume for the browser notices. Resources are under
`Browser/` on Windows and Linux and `Contents/Resources/` on macOS. In that directory,
`TorBrowser/Docs/Licenses` contains the licenses for bundled components,
including Tor, the transports, NoScript and the fonts. This source guide
is installed as `Brume-Sources.md`.
