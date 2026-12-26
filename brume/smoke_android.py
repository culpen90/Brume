"""Run Brume's live browser checks on a disposable, English-language Android emulator."""

import argparse
import re
import shlex
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from build import IDENTIFIER, require


class Emulator:
    def __init__(self, serial, timeout):
        require(
            re.fullmatch(r"emulator-\d+", serial),
            "Use a disposable emulator, not a physical device",
        )
        self.serial = serial
        self.timeout = timeout
        require(self.shell("getprop", "ro.kernel.qemu") == "1", "Expected an Android emulator")

    def adb(self, *args, timeout=40):
        return subprocess.check_output(["adb", "-s", self.serial, *args], timeout=timeout)

    def shell(self, *args):
        return self.adb("shell", shlex.join(args)).decode().strip()

    def screen(self):
        data = self.adb("exec-out", "uiautomator", "dump", "/dev/tty", timeout=20)
        start = data.find(b"<?xml")
        end = data.find(b"</hierarchy>")
        if start < 0 or end < 0:
            return []
        return [n.attrib for n in ET.fromstring(data[start : end + 12]).iter("node")]

    def wait(self, message, predicate):
        end = time.monotonic() + self.timeout
        while time.monotonic() < end:
            try:
                nodes = self.screen()
            except (subprocess.TimeoutExpired, ET.ParseError, subprocess.CalledProcessError):
                nodes = []
            deny = by_id(nodes, "permission_deny_button") or by_id(
                nodes, "permission_deny_and_dont_ask_again_button"
            )
            if deny and any("Allow Brume to send you notifications" in n["text"] for n in nodes):
                self.tap(deny)
            elif any(n["package"] == IDENTIFIER for n in nodes) and predicate(nodes):
                print(message, flush=True)
                return nodes
            time.sleep(0.7)
        raise RuntimeError(f"Timed out waiting for: {message}")

    def tap(self, node):
        x, y, right, bottom = map(int, re.findall(r"\d+", node["bounds"]))
        self.shell("input", "tap", str((x + right) // 2), str((y + bottom) // 2))

    def launch(self, apk):
        if apk:
            self.adb("install", "-r", apk, timeout=180)
        self.shell("am", "force-stop", IDENTIFIER)
        self.shell(
            "am",
            "start",
            "-W",
            "-a",
            "android.intent.action.MAIN",
            "-c",
            "android.intent.category.LAUNCHER",
            "-n",
            f"{IDENTIFIER}/.App",
        )
        nodes = self.wait("Connected to the native start page", lambda ns: by_id(ns, "brume_check"))
        require(
            any("Bing: search engine selector" in n["content-desc"] for n in nodes), "Expected Bing"
        )
        self.tap(by_id(nodes, "brume_info"))
        self.wait("Opened About Brume", lambda ns: any("independent fork" in n["text"] for n in ns))
        self.shell("input", "keyevent", "BACK")

    def route(self):
        nodes = self.wait("Found Check Tor", lambda ns: by_id(ns, "brume_check"))
        self.tap(by_id(nodes, "brume_check"))
        return self.wait(
            "The Tor Project checker confirmed this request",
            lambda ns: (
                any(
                    "check.torproject.org" in n["content-desc"]
                    for n in ns
                    if n["resource-id"].endswith("ADDRESSBAR_URL_BOX")
                )
                and any("This browser is configured to use Tor" in n["text"] for n in ns)
            ),
        )

    def new_tab(self, nodes):
        self.tap(next(n for n in nodes if n["content-desc"] == "New private tab"))
        last_bounds = None

        def settled(ns):
            nonlocal last_bounds
            field = by_id(ns, "brume_query")
            bounds = field["bounds"] if field else None
            ready = bounds is not None and bounds == last_bounds
            last_bounds = bounds
            return ready

        return self.wait("Opened another private tab", settled)

    def reconnect(self):
        parent = self.shell("pidof", IDENTIFIER)
        require(parent.isdigit(), "Missing Brume process")
        processes = self.shell("ps", "-A", "-o", "USER,PID,PPID,NAME").splitlines()
        (user,) = (p.split()[0] for p in processes if p.split()[1] == parent)
        (child,) = (
            p.split()[1]
            for p in processes
            if p.split()[0] == user and p.split()[2:] == [parent, "libTor.so"]
        )
        require(child.isdigit(), "Missing Brume Tor child")
        self.shell("su", "0", "kill", "-TERM", child)
        nodes = self.wait(
            "Tor stopped and Brume requested recovery",
            lambda ns: any(n["text"] == "Restart Tor process" for n in ns),
        )
        require(not by_id(nodes, "brume_query"), "Search should be hidden during recovery")
        self.tap(by_id(nodes, "tor_bootstrap_button_1"))
        nodes = self.wait(
            "Brume restarted Tor",
            lambda ns: (
                by_id(ns, "brume_check")
                or any(n["text"] == "Connect" and n["class"] == "android.widget.Button" for n in ns)
            ),
        )
        if not by_id(nodes, "brume_check"):
            self.tap(by_id(nodes, "tor_bootstrap_button_1"))
        return self.route()

    def query(self, field, text):
        target = (
            "brume_query"
            if field["resource-id"].endswith("brume_query")
            else "ADDRESSBAR_SEARCH_BOX"
        )

        def focused(nodes):
            editor = by_id(nodes, target)
            return editor is not None and editor["focused"] == "true"

        def refocus_if_moved(nodes):
            nonlocal field
            if focused(nodes):
                return True
            editor = by_id(nodes, target)
            if editor and editor["package"] == IDENTIFIER and editor["bounds"] != field["bounds"]:
                self.tap(editor)
                field = editor
            return False

        self.tap(field)
        nodes = self.wait(f"Focused {target}", refocus_if_moved)
        if target == "ADDRESSBAR_SEARCH_BOX":
            clear = next(n for n in nodes if n["content-desc"] == "Clear")
            self.tap(clear)
            self.wait(
                "Cleared previous address",
                lambda ns: focused(ns) and not any(n["content-desc"] == "Clear" for n in ns),
            )
            for char in text:
                self.shell("input", "text", char)
                time.sleep(0.1)
        else:
            self.shell("input", "text", text.replace(" ", "%s"))
        nodes = self.wait(
            "Verified the complete query before submission",
            lambda ns: focused(ns) and by_id(ns, target)["text"] == text,
        )
        if target == "brume_query":
            self.tap(by_id(nodes, "brume_submit"))
        else:
            self.shell("input", "keyevent", "ENTER")
        return self.wait(
            "Bing returned a page containing the exact search",
            lambda ns: any(n["resource-id"] == "sb_form_q" and n["text"] == text for n in ns),
        )


def by_id(nodes, name):
    return next((n for n in nodes if n["resource-id"].split("/")[-1] == name), None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--serial", required=True, help="ADB emulator serial, for example emulator-5554"
    )
    parser.add_argument("--install", type=Path, help="Install or update this APK before launching")
    parser.add_argument("--timeout", type=int, default=300, help="Maximum seconds per step")
    parser.add_argument(
        "--disconnect", action="store_true", help="Test recovery on an AOSP emulator with su"
    )
    args = parser.parse_args()
    emulator = Emulator(args.serial, args.timeout)
    emulator.launch(args.install)
    nodes = emulator.route()
    if args.disconnect:
        emulator.new_tab(nodes)
        nodes = emulator.reconnect()
    home = emulator.new_tab(nodes)
    nodes = emulator.query(by_id(home, "brume_query"), "brume coast a+b&c")
    emulator.query(by_id(nodes, "ADDRESSBAR_URL_BOX"), "brume android lighthouse")


if __name__ == "__main__":
    main()
