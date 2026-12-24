#!/usr/bin/env python3
"""Exercise the Mac fork in a temporary portable install with a new profile."""

import argparse
import base64
import json
import os
import signal
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from build import BUILD, require, run


class Browser:
    def __init__(self, process, port):
        self.process = process
        self.serial = 0
        deadline = time.monotonic() + 180
        while True:
            require(process.poll() is None, "Browser exited during startup")
            try:
                self.socket = socket.create_connection(("127.0.0.1", port), timeout=45)
                break
            except ConnectionRefusedError:
                require(time.monotonic() < deadline, "Browser did not start")
                time.sleep(0.25)
        self.reader = self.socket.makefile("rb")
        require(self.read().get("marionetteProtocol") == 3, "Unexpected WebDriver protocol")
        self.command(
            "WebDriver:NewSession",
            capabilities={
                "alwaysMatch": {"pageLoadStrategy": "none", "acceptInsecureCerts": False}
            },
        )

    def read(self):
        size = bytearray()
        while True:
            char = self.reader.read(1)
            if char == b":":
                return json.loads(self.reader.read(int(size)))
            require(char.isdigit() and len(size) < 10, "Browser automation disconnected")
            size.extend(char)

    def command(self, method, **arguments):
        self.serial += 1
        data = json.dumps([0, self.serial, method, arguments]).encode()
        self.socket.sendall(str(len(data)).encode() + b":" + data)
        kind, serial, error, result = self.read()
        require(kind == 1 and serial == self.serial, "Invalid browser reply")
        if error:
            raise RuntimeError(error["message"])
        return result.get("value", result) if isinstance(result, dict) else result

    def js(self, script):
        return self.command("WebDriver:ExecuteScript", script=script, args=[], newSandbox=True)

    def wait(self, expression, description, timeout=45):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.js("return !!(" + expression + ")"):
                print("PASS", description, flush=True)
                return
            time.sleep(0.5)
        raise TimeoutError(description + " at " + self.js("return location.origin"))

    def element(self, selector):
        node = self.command("WebDriver:FindElement", using="css selector", value=selector)
        return next(iter(node.values()))

    def click(self, selector):
        self.command("WebDriver:ElementClick", id=self.element(selector))

    def enter(self, selector, text):
        element = self.element(selector)
        for value in (text, "\ue007"):
            self.command("WebDriver:ElementSendKeys", id=element, text=value, value=list(value))

    def address(self, text):
        self.command("Marionette:SetContext", value="chrome")
        try:
            self.js("window.gURLBar.select()")
            self.enter("#urlbar-input", text)
        finally:
            self.command("Marionette:SetContext", value="content")

    def check_architecture(self, arch):
        self.command("Marionette:SetContext", value="chrome")
        try:
            abi = self.js("return Services.appinfo.XPCOMABI.split('-')[0]")
            if arch:
                expected = "aarch64" if arch == "arm64" else arch
                require(abi == expected, f"Expected {expected}, got {abi}")
            print("Browser architecture", abi, flush=True)
        finally:
            self.command("Marionette:SetContext", value="content")

    def check_browser(self, root):
        self.command("Marionette:SetContext", value="chrome")
        try:
            config = self.js("""
              const { SearchService } = ChromeUtils.importESModule(
                "moz-src:///toolkit/components/search/SearchService.sys.mjs");
              const pref = Services.prefs;
              return [
                SearchService.defaultEngine.name,
                SearchService.defaultPrivateEngine.name,
                pref.getIntPref("network.proxy.type"),
                pref.getBoolPref("network.proxy.socks_remote_dns"),
                pref.getBoolPref("network.dns.disabled"),
                pref.getBoolPref("network.proxy.failover_direct"),
                pref.getBoolPref("network.proxy.allow_bypass"),
                pref.getBoolPref("browser.search.suggest.enabled"),
                Services.policies.isAllowed("appUpdate"),
                pref.getStringPref("network.proxy.socks")
              ];
            """)
            require(
                config[:-1] == ["Bing", "Bing", 1, True, True, False, False, False, False],
                "Unexpected active search, update or network settings",
            )
            require(
                config[-1].startswith("file:///") and config[-1].endswith("/socks.socket"),
                "Expected a private Tor socket",
            )
            require((root / "Brume-User-Data/Tor").is_dir(), "Unexpected Tor data folder")
            print("PASS live Bing, proxy, DNS, update and isolation settings", flush=True)
        finally:
            self.command("Marionette:SetContext", value="content")

    def bing(self, query, timeout):
        self.wait(
            "location.hostname === 'www.bing.com' && location.pathname === '/search'",
            "Bing HTTPS search loaded",
            timeout,
        )
        address = urlsplit(self.js("return location.href"))
        require(
            address.scheme == "https" and parse_qs(address.query).get("q") == [query],
            "Query did not survive URL encoding",
        )
        self.wait(
            "document.querySelector('#b_results .b_algo')?.innerText.trim().length > 0",
            "Bing returned visible results",
            timeout=60,
        )

    def tor_check(self, timeout, *, queued=False):
        if not queued:
            # Bing can still redirect the results tab after the first results appear.
            tab = self.command("WebDriver:NewWindow", type="tab")
            self.command("WebDriver:SwitchToWindow", handle=tab["handle"])
            self.command("WebDriver:Navigate", url="https://check.torproject.org/")
        self.wait(
            "location.origin === 'https://check.torproject.org' && document.querySelector('h1')",
            "queued Tor checker opened after reconnecting"
            if queued
            else "Tor Project checker loaded",
            timeout,
        )
        require(
            self.js(
                "return fetch('/api/ip', {cache:'no-store'}).then(r => r.json()).then(j => j.IsTor)"
            )
            is True,
            "The Tor Project did not confirm Tor routing",
        )
        print("PASS Tor Project returned IsTor=true", flush=True)

    def stop_tor(self, root):
        daemon = str((root / "Brume.app/Contents/MacOS/Tor/tor").resolve())
        processes = subprocess.check_output(["/bin/ps", "-axo", "pid=,ppid=,comm="], text=True)
        children = []
        for line in processes.splitlines():
            pid, ppid, path = line.split(None, 2)
            if int(ppid) == self.process.pid and str(Path(path).resolve()) == daemon:
                children.append(int(pid))
        require(len(children) == 1, "Expected one dedicated test Tor process")
        tabs = set(self.command("WebDriver:GetWindowHandles"))
        os.kill(children[0], signal.SIGTERM)
        self.command("Marionette:SetContext", value="chrome")
        try:
            self.wait(
                """ChromeUtils.importESModule('moz-src:///toolkit/modules/TorConnect.sys.mjs')
                      .TorConnect.shouldShowTorConnect""",
                "Tor stopped",
                timeout=20,
            )
        finally:
            self.command("Marionette:SetContext", value="content")
        deadline = time.monotonic() + 20
        while True:
            recovery = set(self.command("WebDriver:GetWindowHandles")) - tabs
            if recovery:
                self.command("WebDriver:SwitchToWindow", handle=recovery.pop())
                break
            if self.js("return location.href.startsWith('about:torconnect')"):
                break
            require(time.monotonic() < deadline, "No Tor recovery tab opened")
            time.sleep(0.25)
        self.address("https://check.torproject.org/")
        self.wait(
            "location.href.startsWith('about:torconnect?') && "
            "new URL(location.href).searchParams.get('redirect') === 'https://check.torproject.org/' && "
            "document.querySelector('#restart-provider-button')?.getClientRects().length",
            "offline navigation stayed on the Tor recovery screen",
        )
        self.click("#restart-provider-button")
        self.wait(
            "document.querySelector('#connectButton')?.getClientRects().length",
            "Tor restarted",
            timeout=30,
        )
        self.click("#connectButton")


def exercise(browser, root, args):
    b = browser
    if args.manual:
        b.wait(
            "location.href.startsWith('about:torconnect') && "
            "document.querySelector('#connectButton')?.getClientRects().length",
            "manual connection screen",
        )
        query = "c++ & tor browser"
        b.address(query)
        b.wait(
            "location.href.startsWith('about:torconnect?redirect=https')",
            "offline search stayed on Connect",
        )
        b.click("#connectButton")
        b.bing(query, args.timeout)
        b.tor_check(args.timeout)
        return
    b.wait(
        "location.href === 'about:tor' && document.querySelector('#search-input')",
        "auto-connect opened Brume",
        args.timeout,
    )
    b.check_browser(root)
    b.command("WebDriver:SetWindowRect", width=1320, height=920, x=0, y=0)
    b.click("#about")
    b.wait("document.querySelector('dialog').open", "About dialog")
    b.click("dialog button")
    if args.preview:
        time.sleep(0.5)
        args.preview.write_bytes(
            base64.b64decode(b.command("WebDriver:TakeScreenshot", full=False))
        )
    query = "planet mars"
    b.enter("#search-input", query)
    b.bing(query, args.timeout)
    b.tor_check(args.timeout)
    query = "solar system planets"
    b.address(query)
    b.bing(query, args.timeout)
    if args.disconnect:
        b.stop_tor(root)
        b.tor_check(args.timeout, queued=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=BUILD / "Brume.app")
    parser.add_argument("--arch", choices=["arm64", "x86_64"])
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--timeout", type=int, default=360)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--manual", action="store_true", help="Test searching before connection")
    mode.add_argument(
        "--disconnect", action="store_true", help="Stop and restart the test Tor child"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="brume-", dir="/private/tmp") as work:
        root = Path(work)
        app = root / "Brume.app"
        run("/bin/cp", "-cR", args.app, app)
        run("/usr/bin/codesign", "--verify", "--strict", "--deep", app)
        profile = root / "profile"
        profile.mkdir(mode=0o700)
        with socket.socket() as port_probe:
            port_probe.bind(("127.0.0.1", 0))
            port = port_probe.getsockname()[1]
        prefs = f'user_pref("marionette.port", {port});\n'
        if args.manual:
            prefs += 'user_pref("torbrowser.settings.quickstart.enabled", false);\n'
        (profile / "user.js").write_text(prefs)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("TOR_", "MOZ_"))}
        with (root / "test.log").open("w") as log:
            process = subprocess.Popen(
                [
                    *(["/usr/bin/arch", f"-{args.arch}"] if args.arch else []),
                    app / "Contents/MacOS/firefox",
                    "--headless",
                    "--no-remote",
                    "--profile",
                    profile,
                    "--marionette",
                    "--remote-allow-system-access",
                ],
                stdout=log,
                stderr=log,
                env=env,
            )
            try:
                browser = Browser(process, port)
                browser.check_architecture(args.arch)
                exercise(browser, root, args)
                browser.command("Marionette:Quit", flags=["eForceQuit"])
            finally:
                if process.poll() is None:
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        process.wait(timeout=15)


if __name__ == "__main__":
    main()
