"""One viewer, one disposable Meet browser, one private onion address."""

import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import signal
import time
from pathlib import Path

from aiohttp import WSMsgType, web
from desktop import CODE, Desktop
from gateway import LINK, SOCKS, Gateway, active_interfaces, require_isolation, response

CLIENT = Path(__file__).parent / "client"
PAIR = Path("/tmp/pair")
HOST = re.compile(r"[a-z2-7]{56}\.onion")
IDLE_LIMIT = 20


def viewer():
    page = (CLIENT / "index.html").read_text()
    sources = []
    for tag, name in (("style", "viewer.css"), ("script", "viewer.js")):
        data = (CLIENT / name).read_text()
        digest = base64.b64encode(hashlib.sha256(data.encode()).digest()).decode()
        sources.append(f"{tag}-src 'sha256-{digest}'")
        page = page.replace(f"<{tag}></{tag}>", f"<{tag}>{data}</{tag}>")
    return page.encode(), "; ".join(sources)


PAGE, SOURCES = viewer()
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        f"default-src 'none'; {SOURCES}; img-src blob:; "
        "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
        "form-action 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), display-capture=(), geolocation=()",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


async def check_tor():
    async with asyncio.timeout(4):
        reader, writer = await asyncio.open_unix_connection(SOCKS)
        try:
            writer.write(b"\x05\x01\x00")
            await response(reader, b"\x05\x00")
        finally:
            writer.close()


class Room:
    def __init__(self, host):
        if not HOST.fullmatch(host):
            raise ValueError
        self.host = host
        self.token = secrets.token_urlsafe(32)
        self.expires = time.monotonic() + 600
        self.finished = asyncio.Event()
        self.gateway = Gateway()
        self.desktop = Desktop()
        self.pending = 0

    def claim(self, auth):
        if (
            not self.token
            or time.monotonic() >= self.expires
            or self.finished.is_set()
            or not isinstance(auth, dict)
            or auth.keys() != {"key", "code"}
        ):
            return False
        key, code = auth.get("key"), auth.get("code")
        if (
            not isinstance(key, str)
            or not key.isascii()
            or not secrets.compare_digest(self.token, key)
            or not isinstance(code, str)
            or not CODE.fullmatch(code)
        ):
            return False
        self.token = None
        return True

    async def read(self, ws):
        while True:
            message = await ws.receive(timeout=IDLE_LIMIT)
            if message.type != WSMsgType.TEXT:
                return
            command = json.loads(message.data)
            if command == ["end"]:
                return
            if command == ["ping"]:
                await ws.send_str("pong")
            else:
                self.desktop.input(command)

    async def session(self, ws, code):
        try:
            async with asyncio.timeout(18):
                await self.desktop.start(code)
        except TimeoutError as exc:
            raise RuntimeError("Guest browser failed to start") from exc
        await ws.send_str("ready")
        tasks = [
            asyncio.create_task(f(ws))
            for f in (self.read, self.desktop.send_audio, self.desktop.send_display)
        ]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def serve(self, request):
        if request.host != self.host or request.query_string or request.method != "GET":
            raise web.HTTPForbidden()
        path = request.path
        if path == "/":
            return web.Response(body=PAGE, content_type="text/html", headers=HEADERS)
        if (
            path != "/session"
            or self.token is None
            or self.pending >= 4
            or request.headers.get("Origin") != "http://" + self.host
        ):
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(compress=False, max_msg_size=1024, timeout=1)
        self.pending += 1
        try:
            await ws.prepare(request)
            try:
                auth = await ws.receive_json(timeout=IDLE_LIMIT)
                if not self.claim(auth):
                    await ws.close(code=1008)
                    return ws
            except (TimeoutError, ValueError, TypeError, ConnectionError):
                await ws.close(code=1008)
                return ws
        finally:
            self.pending -= 1
        try:
            PAIR.unlink(missing_ok=True)
            async with asyncio.timeout(4 * 60 * 60):
                await self.session(ws, auth["code"])
        except TimeoutError:
            await ws.close(code=4408)
        except (OSError, RuntimeError, ValueError, asyncio.IncompleteReadError):
            await ws.close(code=1011)
        finally:
            self.gateway.stop()
            self.finished.set()
        return ws

    async def watch(self):
        try:
            identity = SOCKS.stat().st_ino
            while True:
                if self.token and time.monotonic() >= self.expires:
                    return
                if SOCKS.stat().st_ino != identity or active_interfaces() != {"lo"}:
                    return
                await check_tor()
                await asyncio.sleep(1)
        finally:
            self.gateway.stop()
            self.finished.set()

    async def run(self):
        app = web.Application(client_max_size=1024)
        app.router.add_route("*", "/{path:.*}", self.serve)
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=1)
        await runner.setup()
        await web.UnixSite(runner, str(LINK / "viewer")).start()
        proxy = await asyncio.start_server(self.gateway.handle, "127.0.0.1", 8798, limit=8192)
        loop = asyncio.get_running_loop()
        for signum in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(signum, self.finished.set)
        watch = asyncio.create_task(self.watch())
        try:
            temp = PAIR.with_suffix(".new")
            temp.write_text(f"http://{self.host}/#brume1.{self.token}\n")
            temp.replace(PAIR)
            await self.finished.wait()
        finally:
            proxy.close()
            proxy.abort_clients()
            self.gateway.stop()
            watch.cancel()
            await asyncio.gather(watch, return_exceptions=True)
            PAIR.unlink(missing_ok=True)
            try:
                await runner.cleanup()
            finally:
                await self.desktop.stop()


async def main():
    os.umask(0o077)
    require_isolation()
    address = LINK / "address"
    async with asyncio.timeout(600):
        while not address.exists():
            await asyncio.sleep(0.5)
    await check_tor()
    await Room(address.read_text().strip()).run()


if __name__ == "__main__":
    asyncio.run(main())
