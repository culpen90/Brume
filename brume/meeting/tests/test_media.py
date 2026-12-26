"""Exercise real Firefox, TURN/TLS and the viewer in an offline network namespace."""

import asyncio
import io
import os
import ssl
import subprocess
import unittest
from pathlib import Path

from aiohttp import ClientSession, UnixConnector, WSMsgType, web
from desktop import Desktop
from gateway import LINK, SOCKS, copy, require_isolation, response
from PIL import Image
from room import PAIR, Room

HOST = "a" * 56 + ".onion"
ORIGIN = "http://" + HOST


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def certificate():
    run(
        "openssl",
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        "/tmp/root.key",
        "-out",
        "/tmp/ca.pem",
        "-days",
        "1",
        "-subj",
        "/CN=LocalTest",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
    )
    run(
        "openssl",
        "req",
        "-new",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        "/tmp/test.key",
        "-out",
        "/tmp/csr",
        "-subj",
        "/CN=meet.google.com",
    )
    Path("/tmp/ext").write_text(
        "basicConstraints=critical,CA:FALSE\nsubjectAltName=DNS:meet.google.com,DNS:meet.turns.goog\n"
        "extendedKeyUsage=serverAuth\n"
    )
    run(
        "openssl",
        "x509",
        "-req",
        "-in",
        "/tmp/csr",
        "-CA",
        "/tmp/ca.pem",
        "-CAkey",
        "/tmp/root.key",
        "-CAcreateserial",
        "-days",
        "1",
        "-extfile",
        "/tmp/ext",
        "-out",
        "/tmp/test.crt",
    )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain("/tmp/test.crt", "/tmp/test.key")
    return ctx


class LocalDesktop(Desktop):
    async def start_display(self):
        run("certutil", "-N", "-d", "sql:/tmp/profile", "--empty-password")
        run(
            "certutil",
            "-A",
            "-d",
            "sql:/tmp/profile",
            "-i",
            "/tmp/ca.pem",
            "-n",
            "local",
            "-t",
            "CT,,",
        )
        await super().start_display()


class MediaTests(unittest.IsolatedAsyncioTestCase):
    async def socks(self, reader, writer):
        upstream = None
        tasks = []
        try:
            auth = await reader.readexactly(3)
            if auth == b"\x05\x01\x00":
                writer.write(b"\x05\x00")
                return
            self.assertEqual(auth, b"\x05\x01\x02")
            writer.write(b"\x05\x02")
            await response(reader, b"\x01\x05brume")
            await reader.readexactly((await reader.readexactly(1))[0])
            writer.write(b"\x01\x00")
            await response(reader, b"\x05\x01\x00\x03")
            destination = (await reader.readexactly((await reader.readexactly(1))[0])).decode()
            await response(reader, b"\x01\xbb")
            port = {"meet.google.com": self.port, "meet.turns.goog": 5349}.get(destination)
            self.destinations.add(destination)
            if port is None:
                return
            remote, upstream = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"\x05\x00\x00\x01\x7f\x00\x00\x01\x00\x00")
            tasks = [
                asyncio.create_task(copy(reader, upstream)),
                asyncio.create_task(copy(remote, writer)),
            ]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            if upstream:
                upstream.close()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def fixture(self, request):
        if request.path == "/loaded":
            self.loaded.set()
        elif request.path == "/report":
            self.report.set_result(await request.json())
        elif request.path == "/zzz-zzzz-zzz":
            return web.Response(
                text=Path(__file__).with_name("media.html").read_text(), content_type="text/html"
            )
        return web.Response()

    async def viewer(self, ws):
        sent = received = 0
        while True:
            msg = await ws.receive(timeout=16)
            if msg.type == WSMsgType.TEXT and msg.data in ("ready", "pong"):
                continue
            self.assertEqual(msg.type, WSMsgType.BINARY)
            if msg.data[:1] == b"V":
                sent += 1
                await ws.send_json(["ack"])
                frame = Image.open(io.BytesIO(msg.data[1:]))
                self.assertEqual(frame.size, (1024, 640))
                self.color = frame.getpixel((996, 587))
            else:
                self.assertEqual(msg.data[:1], b"A")
                self.assertEqual(len(msg.data), 1281)
                received += 1
            self.frames, self.blocks = sent, received

    async def exercise(self, ws):
        view = asyncio.create_task(self.viewer(ws))
        try:
            for _ in range(30):
                if view.done():
                    view.result()
                await ws.send_json(["ping"])
                if self.loaded.is_set():
                    break
                await asyncio.sleep(1)
            self.assertTrue(self.loaded.is_set(), self.destinations)
            self.assertFalse(PAIR.exists())
            await ws.send_json(["click", 75, 25])
            await ws.send_json(["text", "Test 123!"])
            while not self.report.done():
                if view.done():
                    view.result()
                await ws.send_json(["ping"])
                await asyncio.sleep(1)
            report = self.report.result()
            self.assertNotIn("error", report)
            self.assertEqual(self.destinations, {"meet.turns.goog", "meet.google.com"})
            self.assertTrue(report["candidates"])
            self.assertTrue(all(" typ relay " in c for c in report["candidates"]))
            self.assertEqual(report["messages"], ["through the relay"])
            self.assertEqual(report["input"], "Test 123!")
            self.assertEqual(report["camera"], "blocked")
            self.assertEqual(report["screen"], "blocked")
            self.assertTrue(report["silent"])
            self.assertGreater(report["audio"], 0)
            self.assertGreater(report["video"], 0)
            self.assertGreater(self.blocks, 0)
            self.assertGreater(self.frames, 0)
            self.assertGreater(self.color[2], 130, self.color)
            await ws.send_json(["end"])
        finally:
            view.cancel()
            await asyncio.gather(view, return_exceptions=True)

    async def test_relay(self):
        os.umask(0o077)
        require_isolation()
        ctx = await asyncio.to_thread(certificate)
        self.destinations = set()
        self.loaded = asyncio.Event()
        self.report = asyncio.get_running_loop().create_future()
        self.frames = self.blocks = 0
        app = web.Application()
        app.router.add_route("*", "/{path:.*}", self.fixture)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        self.addAsyncCleanup(runner.cleanup)
        await web.TCPSite(runner, "127.0.0.1", 0, ssl_context=ctx).start()
        self.port = runner.addresses[0][1]
        socks = await asyncio.start_unix_server(self.socks, SOCKS)
        self.addCleanup(socks.close)
        turn = await asyncio.create_subprocess_exec(
            "turnserver",
            "-n",
            "--no-cli",
            "--log-file=stdout",
            "--lt-cred-mech",
            "--user=test:offline",
            "--realm=test",
            "--listening-ip=127.0.0.1",
            "--relay-ip=127.0.0.1",
            "--allow-loopback-peers",
            "--cert=/tmp/test.crt",
            "--pkey=/tmp/test.key",
            "--pidfile=/tmp/turn.pid",
            "--no-multicast-peers",
            "--no-udp",
            "--no-tcp",
            "--no-dtls",
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.addAsyncCleanup(turn.wait)
        self.addCleanup(turn.kill)
        room = Room(HOST)
        room.desktop = LocalDesktop()
        task = asyncio.create_task(room.run())
        async with asyncio.timeout(64):
            try:
                while not PAIR.exists():
                    if task.done():
                        task.result()
                    await asyncio.sleep(0.05)
                link = PAIR.read_text().strip()
                self.assertTrue(link.startswith(ORIGIN + "/#brume1."))
                connector = UnixConnector(path=str(LINK / "viewer"))
                async with (
                    ClientSession(connector=connector) as client,
                    client.ws_connect(ORIGIN + "/session", origin=ORIGIN) as ws,
                ):
                    await ws.send_json({"key": link.split(".")[-1], "code": "zzz-zzzz-zzz"})
                    await self.exercise(ws)
                    await asyncio.wait_for(room.finished.wait(), 5)
            finally:
                room.finished.set()
                await asyncio.wait_for(task, 8)
        self.assertTrue(all(p.returncode is not None for p in room.desktop.processes))
        self.assertFalse(PAIR.exists())
