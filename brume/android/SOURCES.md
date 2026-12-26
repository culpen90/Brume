# Brume 1.1.0-beta.1 for Android

Brume is an independent, modified version of Tor Browser 16.0.4. The Tor Project, Mozilla and Microsoft do not produce or endorse Brume. Tor is a trademark of The Tor Project. Other names and marks belong to their owners.

## Rebuilding the app

The companion `Brume-1.1.0-beta.1-android-source.zip` contains the Brume build scripts, Android code, tests, artwork, search definitions and build guide. Extract it and follow `brume/ANDROID.md`. The same files are part of the [v1.1.0-beta.1 source tree](https://github.com/culpen90/Brume/tree/v1.1.0-beta.1).

The build starts with the [Tor Project's signed Android APKs](https://dist.torproject.org/torbrowser/16.0.4/). The pinned SHA-256 digests and the expected upstream signing certificate are in `brume/android.py`. The build changes the Android package identity, frontend, search resources, and Gecko preferences and signs the result independently. The packaged native binaries, transports, and NoScript extension are from the matching upstream APK.

- [Tor Browser and GeckoView source at the embedded revision](https://gitlab.torproject.org/tpo/applications/tor-browser/-/tree/a2bc39eae8c51682d01c390fee3991c097e76e17)
- [Tor Browser build recipes, patches and component versions](https://gitlab.torproject.org/tpo/applications/tor-browser-build/-/tree/tbb-16.0.4-build2)
- [Tor source](https://gitlab.torproject.org/tpo/core/tor), [Lyrebird](https://gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/lyrebird) and [Conjure](https://gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/conjure)
- [NoScript sources](https://github.com/hackademix/noscript) and the extension archive under `assets/extensions/` in the APK
- [Apktool](https://apktool.org/), [Android SDK Build Tools](https://developer.android.com/tools/releases/build-tools) and [resvg-py](https://pypi.org/project/resvg-py/) are used at build time.

## Notices

The Brume changes are available under the [Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/) where the original files permit it. Upstream files retain their licenses. The Bing icon comes from the Firefox top sites artwork. See **Settings → About Brume → Licensing information** and **Libraries that we use**. The APK also contains upstream notices under `META-INF/` and `res/raw/`.
