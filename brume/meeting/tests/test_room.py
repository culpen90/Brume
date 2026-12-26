import asyncio
import json
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import gateway
import room
from aiohttp import WSServerHandshakeError, web
from aiohttp.test_utils import TestClient, TestServer
from desktop import Desktop

HOST = "b" * 56 + ".onion"
ORIGIN = "http://" + HOST
CODE = "abc-defg-hij"


class NetworkTests(unittest.IsolatedAsyncioTestCase):
    def test_destinations(self):
        for dest in (
            "meet.google.com",
            "meetings.clients6.google.com",
            "meet.turns.goog",
            "workspace.turns.goog",
            "74.125.250.4",
            "[2001:4860:4864:6::1]",
        ):
            header = f"CONNECT {dest}:443 HTTP/1.1\r\n\r\n".encode()
            self.assertEqual(gateway.target(header), dest.strip("[]"))
        for dest in (
            "meet.google.com:80",
            "meet.google.com:3478",
            "meet.google.com:5349",
            "meet.google.com.evil.example:443",
            "meet.google.com@127.0.0.1:443",
            "meet.google.com%2F:443",
            "accounts.google.com:443",
            "example.org:443",
            "127.0.0.1:443",
            "10.0.0.1:443",
            "[::1]:443",
            "[::ffff:7f00:1]:443",
            "169.254.169.254:443",
            "74.125.251.1:443",
            "localhost:443",
        ):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                gateway.target(f"CONNECT {dest} HTTP/1.1\r\n\r\n".encode())
        with self.assertRaises(ValueError):
            gateway.target(b"GET https://meet.google.com/ HTTP/1.1\r\n\r\n")

    def test_sandbox(self):
        gateway.require_isolation()
        with (
            patch.object(gateway, "active_interfaces", return_value={"lo", "eth0"}),
            self.assertRaises(RuntimeError),
        ):
            gateway.require_isolation()

    def test_locked_preferences(self):
        policy = json.loads(Path("/usr/share/firefox-esr/distribution/policies.json").read_text())[
            "policies"
        ]
        self.assertEqual(policy["WebsiteFilter"]["Exceptions"], ["https://meet.google.com/*"])
        for feature in ("ScreenShare", "Camera", "Microphone", "Location", "Notifications"):
            self.assertTrue(policy["Permissions"][feature]["BlockNewRequests"])
            self.assertTrue(policy["Permissions"][feature]["Locked"])
        self.assertEqual(policy["Permissions"]["Microphone"]["Allow"], ["https://meet.google.com"])
        prefs = policy["Preferences"]
        for name in ("proxy_only", "relay_only", "no_host"):
            self.assertTrue(prefs["media.peerconnection.ice." + name])
        for name in (
            "network.proxy.failover_direct",
            "network.proxy.allow_bypass",
            "network.http.http3.enable",
            "media.getusermedia.screensharing.enabled",
        ):
            self.assertFalse(prefs[name])

    async def asyncSetUp(self):
        self.proxy = gateway.Gateway()
        self.server = await asyncio.start_server(self.proxy.handle, "127.0.0.1", 0, limit=8192)
        self.addCleanup(self.server.close)
        self.addCleanup(self.proxy.stop)

    async def connect(self):
        reader, writer = await asyncio.open_connection(
            "127.0.0.1", self.server.sockets[0].getsockname()[1]
        )
        self.addCleanup(writer.close)
        writer.write(b"CONNECT meet.google.com:443 HTTP/1.1\r\n\r\n")
        return reader, writer

    async def test_missing_tor_fails_closed(self):
        with patch.object(gateway, "SOCKS", Path("/tmp/missing-socket")):
            reader, _ = await self.connect()
            self.assertIn(b"403 Forbidden", await asyncio.wait_for(reader.read(), 3))

    async def test_reject_plaintext(self):
        received = asyncio.get_running_loop().create_future()

        async def collect(reader, writer):
            received.set_result(await reader.read())
            writer.close()

        listener = await asyncio.start_server(collect, "127.0.0.1", 0)
        self.addCleanup(listener.close)
        remote = await asyncio.open_connection("127.0.0.1", listener.sockets[0].getsockname()[1])
        with patch.object(gateway, "open_tunnel", return_value=remote) as tunnel:
            reader, writer = await self.connect()
            self.assertIn(b"200", await reader.readuntil(b"\r\n\r\n"))
            writer.write(b"plaintext")
            self.assertEqual(await asyncio.wait_for(received, 3), b"")
            tunnel.assert_awaited_once_with("meet.google.com", self.proxy.isolation)


class ViewerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.room = room.Room(HOST)
        self.auth = {"key": self.room.token, "code": CODE}
        app = web.Application()
        app.router.add_route("*", "/{path:.*}", self.room.serve)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)

    async def test_private_viewer(self):
        headers = {"Host": HOST}
        async with self.client.get("/", headers=headers) as r:
            self.assertEqual(r.status, 200)
            self.assertEqual(r.headers["Cache-Control"], "no-store")
            self.assertEqual(r.headers["Referrer-Policy"], "no-referrer")
            self.assertIn("camera=()", r.headers["Permissions-Policy"])
            self.assertIn("microphone=()", r.headers["Permissions-Policy"])
            self.assertIn("frame-ancestors 'none'", r.headers["Content-Security-Policy"])
            self.assertIn("script-src 'sha256-", r.headers["Content-Security-Policy"])
            self.assertNotIn(self.room.token, await r.text())
        for path, host in (("/", "wrong.onion"), ("/?code=test", HOST), ("/tmp/pair", HOST)):
            async with self.client.get(path, headers={"Host": host}) as r:
                self.assertEqual(r.status, 403)

    async def test_origin_and_key(self):
        for origin in (None, "null", ORIGIN + ".example", "https://meet.google.com"):
            with self.assertRaises(WSServerHandshakeError):
                await self.client.ws_connect("/session", headers={"Host": HOST}, origin=origin)
        for auth in (
            None,
            [],
            {**self.auth, "code": "https://meet.google.com/"},
            {**self.auth, "key": "bad"},
        ):
            async with self.client.ws_connect(
                "/session", headers={"Host": HOST}, origin=ORIGIN
            ) as ws:
                await ws.send_str(json.dumps(auth))
                await ws.receive()
                self.assertEqual(ws.close_code, 1008)
            self.assertFalse(self.room.finished.is_set())
        self.assertTrue(self.room.claim(self.auth))
        self.assertFalse(self.room.claim(self.auth))
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/session", headers={"Host": HOST}, origin=ORIGIN)

    def test_expiration_and_code(self):
        for payload in ("ABC-DEFG-HIJ", CODE + "?extra", CODE + "/..", CODE + "\n", "", "a" * 12):
            self.assertFalse(self.room.claim({**self.auth, "code": payload}))
        self.room.expires = time.monotonic() - 1
        self.assertFalse(self.room.claim(self.auth))
        self.assertNotEqual(room.Room(HOST).token, self.auth["key"])

    def test_cannot_drive_the_host(self):
        desktop = Desktop()
        for command in (
            ["click", -1, 0],
            ["click", 1024, 640],
            ["key", "F12"],
            ["text", "a" * 121],
            ["url", "https://example.org/"],
            ["paste"],
            ["camera"],
            ["microphone"],
            {},
        ):
            with self.assertRaises(ValueError):
                desktop.input(command)

    async def test_tor_loss(self):
        with (
            patch.object(room, "SOCKS", Path("/tmp")),
            patch.object(room, "check_tor", AsyncMock(side_effect=ConnectionError)),
            self.assertRaises(ConnectionError),
        ):
            await self.room.watch()
        self.assertTrue(self.room.gateway.closed)
        self.assertTrue(self.room.finished.is_set())
        self.assertFalse(self.room.claim(self.auth))
