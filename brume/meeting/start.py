#!/usr/bin/env python3
"""Start one self-hosted Meeting Mode session on this computer."""

import argparse
import os
import re
import secrets
import signal
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAIR = re.compile(r"http://[a-z2-7]{56}\.onion/#brume1\.[A-Za-z0-9_-]{43}")
WAIT = """
last=""
until test -s /tmp/pair; do
    if test -s /run/brume/progress; then
        read -r progress < /run/brume/progress || continue
        if test "$progress" != "$last"; then
            printf 'Connecting to Tor  %s%%\\n' "$progress" >&2
            last=$progress
        fi
    fi
    sleep 1
done
cat /tmp/pair
"""


def check_engine():
    endpoint = os.environ.get("DOCKER_HOST")
    if not endpoint or os.environ.get("DOCKER_CONTEXT"):
        endpoint = subprocess.check_output(
            ["docker", "context", "inspect", "--format", '{{(index .Endpoints "docker").Host}}'],
            text=True,
        ).strip()
    if not endpoint.startswith(("unix:///", "npipe:////./pipe/")):
        raise RuntimeError("Select a local Docker engine. Remote connections are disabled.")
    kind = subprocess.check_output(["docker", "info", "--format", "{{.OSType}}"], text=True)
    if kind.strip() != "linux":
        raise RuntimeError("Switch Docker to Linux containers.")


def session(qr=False, refresh=False):
    check_engine()
    project = "brume-meeting-" + secrets.token_hex(6)
    compose = ["docker", "compose", "-f", str(HERE / "compose.yaml"), "-p", project]

    def run(*args, capture=False, timeout=None):
        return subprocess.run(
            [*compose, *args],
            cwd=HERE,
            env={**os.environ, "COMPOSE_DISABLE_ENV_FILE": "true"},
            check=True,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE if capture else sys.stderr,
            timeout=timeout,
        ).stdout

    print("Preparing a temporary guest window. The first build downloads software directly.")
    print("The helper starts a separate Tor connection without bridges.", flush=True)
    try:
        run("build", *(["--no-cache", "--pull"] if refresh else []))
        run("up", "-d", "--no-build", "--pull", "never")
        print("Connecting to Tor. This can take several minutes. Press Ctrl+C to stop.", flush=True)
        link = run(
            "exec",
            "-T",
            "room",
            "sh",
            "-ec",
            WAIT,
            capture=True,
            timeout=620,
        ).strip()
        if not PAIR.fullmatch(link):
            raise RuntimeError("Could not verify the pairing link.")
        print("\nOpen Meeting Mode in Brume and paste this private link. It expires in 10 minutes.")
        print("Anyone with the unused link can take the session. Keep this window open.\n")
        print(link, flush=True)
        if qr:
            print(
                run(
                    "exec",
                    "-T",
                    "room",
                    "sh",
                    "-ec",
                    'printf %s "$(cat /tmp/pair)" | qrencode -t UTF8 -m 2 -l L',
                    capture=True,
                ),
                flush=True,
            )
        print("\nChoose End session in Brume to close the guest window.", flush=True)
        container = run("ps", "-aq", "room", capture=True).strip()
        if not re.fullmatch("[0-9a-f]{12,64}", container):
            raise RuntimeError("The helper stopped unexpectedly.")
        if subprocess.check_output(["docker", "wait", container], text=True).strip() != "0":
            raise RuntimeError("The helper stopped unexpectedly.")
    finally:
        print("\nRemoving the temporary browser and Tor service.", flush=True)
        run("down", "--timeout", "5", "--volumes", "--rmi", "local", timeout=90)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--qr", action="store_true", help="Also show an offline QR code in this terminal"
    )
    parser.add_argument(
        "--refresh", action="store_true", help="Rebuild with current Debian packages"
    )
    args = parser.parse_args()
    for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.default_int_handler)
    try:
        session(args.qr, args.refresh)
    except KeyboardInterrupt:
        return 130
    except FileNotFoundError:
        print("Install Docker with Compose v2, then run this command again.", file=sys.stderr)
        return 1
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Meeting Mode unavailable. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
