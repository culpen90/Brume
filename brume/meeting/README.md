# Brume Meeting Mode

Meeting Mode is a self-hosted preview for **listening and typing in Google Meet as a guest**. Brume for macOS, Windows, Linux and Android can display the guest window. Run the helper on a computer you control. Nothing needs to be hosted by Brume, and you do not need to publish a port.

The guest browser can see and hear the meeting. Only use your own helper. Your name, the meeting code, what you type and traffic timing can identify you. Use a guest name you are comfortable sharing. Avoid signing in or entering sensitive data.

## Start one session

1. Use [Brume 1.1.0-beta.1](https://github.com/culpen90/Brume/releases/tag/v1.1.0-beta.1). The stable 1.0.0 release predates Meeting Mode.
2. On your computer, start a local Docker engine with **Linux containers** and Compose v2 or later. You also need Python 3.9 or later. The computer can be a Mac, a Linux PC or a Windows PC with Docker Desktop. Android connects to this computer over Tor.
3. Extract **Brume-Meeting-Helper.zip** into a private folder. On Linux and Windows the ZIP is in the preview's `Browser` directory. On macOS, choose **Show Package Contents** on Brume.app and open `Contents/Resources`. You can also use the [standalone helper ZIP](https://github.com/culpen90/Brume/releases/download/v1.1.0-beta.1/Brume-Meeting-Helper.zip) ([SHA-256](https://github.com/culpen90/Brume/releases/download/v1.1.0-beta.1/Brume-Meeting-Helper.zip.sha256)) or the `brume/meeting` folder in the source.
4. In the extracted **Brume Meeting** folder, open **Start.command** on macOS or **Start.cmd** on Windows. From a terminal, run `python3 start.py` on macOS or Linux, or `py -3 start.py` on Windows. Keep this window open. The first build downloads software directly and may take several minutes. The helper starts its own Tor connection without your browser's bridge settings. **If you require a bridge, do not start this helper.**
5. In Brume, connect to Tor and choose **Meeting Mode** on the start page. Enter your Meet link or a code such as `abc-defg-hij`. Paste the entire private pairing link from the terminal. Select **Continue over Tor**, verify the code, then **Open guest window**. You decide whether to ask to join in Google's guest window.
6. Use **End session** when finished. You can also press **Ctrl+C** in the helper terminal. Wait for cleanup. Clear any clipboard history or terminal scrollback containing the link.

The link is valid for ten minutes and one successful pairing. Anyone with a fresh link can use it. Never post it, include it in a bug report or send it through an untrusted service. On Android transfer it privately. For a QR code generated on the computer, run `python3 start.py --qr` or `py -3 start.py --qr`. Use a trusted offline reader to copy the text into Brume. Opening it in another browser may expose it. Brume does not ask for camera access to pair.

## Use the guest window

Select the name or chat field inside the guest window before typing. The bottom text field and **Type** enter text in the selected field. **Enter** submits it. The preview supports printable English keyboard characters, up to 120 at a time. **Zoom** lets you pan around the window on a small screen. **Mute audio** affects your playback only.

Meet may show an available microphone. This is a **silent virtual device** in the helper. The helper has no mount for your camera, microphone or Brume profile. The viewer sends only the meeting code and pairing key, controls, clicks and text you enter. Firefox has permission to use the virtual microphone on Meet to enable relay discovery in the isolated network. Camera and screen sharing are blocked. Leave the Meet microphone off.

## Limits and privacy

- A host may need to admit guests. Meetings that require sign-in, a managed account, device verification or unsupported network endpoints may fail. Google can restrict Tor exits. There is no direct connection option. Ask the organizer whether guests are allowed.
- Two Tor paths and TCP relaying add delay. The guest display is a 1024 × 640 stream at up to about four frames per second with mono audio. A slow link or backgrounded mobile tab can disconnect. If Tor times out before the viewer loads, retry while the link is valid. After opening the guest window, start a new helper to reconnect. An idle connection times out after about 20 seconds and sessions end after four hours.
- The viewer needs JavaScript and WebSockets. Keep your normal Brume security settings. If scripts are blocked, the guest session cannot start.
- The onion address authenticates the helper address and Tor encrypts the path from the viewer to that address. The `http://` prefix is expected. The pairing secret and code travel in the URL fragment until the page removes them. The viewer submits them over the onion connection after your confirmation. The helper may receive and act on every click and keystroke sent to the guest window. [Tor onion services](https://support.torproject.org/tor-browser/features/onion-services/)
- Your computer, Docker and the helper must be trusted. They can access meeting content. Meeting Mode does not provide end-to-end encryption against Google or prevent recording. Other participants can see information you share. The helper browser has a different fingerprint from Brume. [Google Meet encryption](https://support.google.com/meet/answer/11605714?hl=en)
- Docker image downloads and the helper's connection to the Tor network are visible to your network. Each launch starts a fresh Tor instance with fresh guard state. Repeated launches can expose you to more entry relays. This preview has no independent security audit. Do not rely on it for anonymity or high-risk calls.

## How it works

Brume keeps WebRTC and device capture disabled. The helper runs two unprivileged containers. Only Tor has an external network interface. The guest Firefox ESR browser and viewer server share a Docker network namespace with only loopback active. A private Unix socket connects the viewer to the temporary v3 onion service. The Firefox proxy accepts CONNECT on port 443 for selected Google hosts and Meet media ranges, checks for a TLS handshake and sends traffic to a separate Unix-domain Tor SOCKS port. Firefox uses proxy-only, relay-only ICE. Google must offer a working TURN/TLS route. [Google's network requirements](https://knowledge.workspace.google.com/admin/meet/prepare-your-network-for-meet-meetings-and-live-streams) and [Docker network isolation](https://docs.docker.com/engine/network/drivers/none/)

The disposable Firefox profile uses a normal window on temporary storage so Firefox can apply the origin-specific microphone permission. The helper checks for an isolated network, read-only root, dropped capabilities, temporary storage and absent hardware devices. It closes connections if the Tor socket disappears or an additional interface comes up. The launcher removes the containers and temporary volume on normal exit. Docker build caches remain. Temporary memory can be swapped to disk, and the operating system or other software can leave traces. [Docker temporary storage](https://docs.docker.com/engine/storage/tmpfs/)

Run `python3 start.py --refresh` to rebuild with updated Debian packages. Use a current helper and browser together. If the launcher was forcibly killed, use `docker compose ls` to identify the specific `brume-meeting-…` project, then run `docker compose -f compose.yaml -p PROJECT down --volumes --rmi local` in this directory with that exact project name. Never remove unrelated projects.

## Offline verification

Run from this directory on a local Docker engine. Building downloads dependencies. The actual tests run without an external network. They use temporary certificates, a simulated Tor socket, a local TURN/TLS server, synthetic audio and video, and the production Firefox policies. They open no real meeting or physical devices.

```sh
docker build --target tests -t brume-meeting-tests .
docker run --rm --init --read-only --network none --cap-drop ALL \
  --security-opt no-new-privileges --shm-size=256m --memory=1600m --pids-limit=512 \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=512m,mode=1777 \
  --tmpfs /run/brume:rw,nosuid,nodev,noexec,size=1m,uid=10001,gid=10001,mode=0700 \
  brume-meeting-tests
```
