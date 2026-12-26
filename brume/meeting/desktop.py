"""Disposable, guest-only meeting display and virtual audio devices."""

import asyncio
import io
import os
import re
import signal
import subprocess
from pathlib import Path

from PIL import ImageChops, ImageGrab
from Xlib import XK, X, display, error
from Xlib.ext import xtest

SIZE = (1024, 640)
CODE = re.compile(r"[a-z]{3}-[a-z]{4}-[a-z]{3}")
KEYS = {
    "Enter": "Return",
    "Backspace": "BackSpace",
    "Tab": "Tab",
    "Escape": "Escape",
    "ArrowRight": "Right",
    "ArrowLeft": "Left",
    "ArrowDown": "Down",
    "ArrowUp": "Up",
}


class Desktop:
    def __init__(self):
        self.processes = []
        self.display = None
        self.previous = None
        self.audio = None
        self.frames = 0

    async def spawn(self, *argv, pipe=False):
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE if pipe else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.processes.append(process)
        return process

    async def start(self, code):
        if not CODE.fullmatch(code):
            raise ValueError
        for name in ("HOME", "XDG_RUNTIME_DIR"):
            Path(os.environ[name]).mkdir(mode=0o700)
        profile = Path("/tmp/profile")
        profile.mkdir(mode=0o700)
        (profile / "user.js").write_text(
            'user_pref("privacy.resistFingerprinting", true);\n'
            'user_pref("privacy.resistFingerprinting.letterboxing", false);\n'
            'user_pref("privacy.sanitize.sanitizeOnShutdown", true);\n'
        )
        await self.start_display()
        await self.spawn(
            "firefox-esr",
            "--no-remote",
            "--profile",
            str(profile),
            "--kiosk",
            "--width",
            str(SIZE[0]),
            "--height",
            str(SIZE[1]),
            f"https://meet.google.com/{code}",
        )

    async def start_display(self):
        await self.spawn(
            "Xvfb",
            os.environ["DISPLAY"],
            "-screen",
            "0",
            "1024x640x24",
            "-nolisten",
            "tcp",
            "-noreset",
        )
        await self.spawn(
            "pulseaudio",
            "-n",
            "--daemonize=no",
            "--exit-idle-time=-1",
            "--load=module-native-protocol-unix",
            "--load=module-null-sink sink_name=playback rate=16000 channels=1",
            "--load=module-null-sink sink_name=input rate=16000 channels=1",
            "--load=module-remap-source master=input.monitor source_name=mic source_properties=device.description=Microphone",
        )
        while not (
            Path("/tmp/.X11-unix/X23").is_socket() and Path("/tmp/xdg/pulse/native").is_socket()
        ):
            self.check()
            await asyncio.sleep(0.05)
        self.display = display.Display()
        self.audio = await self.spawn(
            "parec",
            "--raw",
            "--device=playback.monitor",
            "--rate=16000",
            "--channels=1",
            "--format=s16le",
            "--latency-msec=80",
            pipe=True,
        )

    def check(self):
        if any(p.returncode is not None for p in self.processes):
            raise RuntimeError("The meeting window closed")

    def capture(self):
        image = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
        if image.size != SIZE:
            raise RuntimeError("Unexpected display size")
        if self.previous is None:
            low, high = image.crop((0, 0, 900, 510)).convert("L").getextrema()
            if high - low < 12:
                return None
        elif not ImageChops.difference(image, self.previous).getbbox():
            return None
        self.previous = image
        output = io.BytesIO()
        image.save(output, "WEBP", method=1, quality=60)
        return output.getvalue()

    def fit_window(self):
        for window in self.display.screen().root.query_tree().children:
            try:
                if window.get_attributes().map_state != X.IsViewable:
                    continue
                if window.get_wm_class() == ("Navigator", "firefox-esr"):
                    bounds = window.get_geometry()
                    if (bounds.width, bounds.height) != SIZE:
                        window.configure(x=0, y=0, width=SIZE[0], height=SIZE[1])
                        self.display.flush()
                    break
            except error.BadWindow:
                continue

    async def send_display(self, ws):
        ticks = 0
        while True:
            self.check()
            if ticks % 5 == 0:
                self.fit_window()
            ticks += 1
            if self.frames < 3:
                frame = await asyncio.to_thread(self.capture)
                if frame:
                    self.frames += 1
                    await ws.send_bytes(b"V" + frame)
            await asyncio.sleep(0.22)

    async def send_audio(self, ws):
        while True:
            block = await self.audio.stdout.readexactly(1280)
            if block.count(0) != len(block):
                await ws.send_bytes(b"A" + block)

    def key(self, key):
        sym = XK.string_to_keysym(KEYS.get(key, ""))
        if len(key) == 1 and " " <= key <= "~":
            sym = ord(key)
        code = self.display.keysym_to_keycode(sym) if sym else 0
        if not code:
            return
        shifted = self.display.keycode_to_keysym(code, 1) == sym
        shift = self.display.keysym_to_keycode(XK.XK_Shift_L)
        if shifted:
            xtest.fake_input(self.display, X.KeyPress, shift)
        xtest.fake_input(self.display, X.KeyPress, code)
        xtest.fake_input(self.display, X.KeyRelease, code)
        if shifted:
            xtest.fake_input(self.display, X.KeyRelease, shift)

    def input(self, command):
        match command:
            case ["ack"]:
                self.frames = max(0, self.frames - 1)
                return
            case ["click" | "up" | "down" as action, int(x), int(y)] if (
                0 <= x < SIZE[0] and 0 <= y < SIZE[1]
            ):
                button = {"click": 1, "up": 4, "down": 5}[action]
                xtest.fake_input(self.display, X.MotionNotify, x=x, y=y)
                xtest.fake_input(self.display, X.ButtonPress, button)
                xtest.fake_input(self.display, X.ButtonRelease, button)
            case ["key", str(key)] if key in KEYS or len(key) == 1:
                self.key(key)
            case ["text", str(text)] if len(text) <= 120:
                for key in text:
                    self.key(key)
            case _:
                raise ValueError
        self.display.sync()

    async def stop(self):
        if self.display:
            self.display.close()
        for process in reversed(self.processes):
            if process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        await asyncio.gather(*(p.communicate() for p in self.processes))
