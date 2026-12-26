"""TLS-only HTTP CONNECT to a private Tor socket in a networkless namespace."""

import asyncio
import ipaddress
import os
import re
import secrets
import socket
from pathlib import Path

LINK = Path("/run/brume")
SOCKS = LINK / "socks"
MEDIA = tuple(
    map(
        ipaddress.ip_network,
        (
            "74.125.250.0/24",
            "74.125.247.128/32",
            "142.250.82.0/24",
            "2001:4860:4864:5::/64",
            "2001:4860:4864:4:8000::/128",
            "2001:4860:4864:6::/64",
        ),
    )
)
SERVICES = frozenset(
    [
        "meet.google.com",
        "meetings.googleapis.com",
        "hangouts.googleapis.com",
        "clients2.google.com",
        "clients4.google.com",
        "clients6.google.com",
        "apis.google.com",
        "www.gstatic.com",
        "fonts.gstatic.com",
        "fonts.googleapis.com",
        "lh3.googleusercontent.com",
        "meet.turns.goog",
        "workspace.turns.goog",
    ]
)


def active_interfaces():
    return {
        name
        for _, name in socket.if_nameindex()
        if int((Path("/sys/class/net") / name / "flags").read_text(), 16) & 1
    }


def require_isolation():
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines())
    if (
        os.getuid() == 0
        or int(status["NoNewPrivs"]) != 1
        or int(status["CapBnd"], 16)
        or active_interfaces() != {"lo"}
        or not os.statvfs("/").f_flag & os.ST_RDONLY
        or any(Path("/dev").glob("video*"))
        or Path("/dev/snd").exists()
    ):
        raise RuntimeError("Meeting sandbox not isolated")
    mounts = {
        m[1]: m[2] for m in (s.split() for s in Path("/proc/mounts").read_text().splitlines())
    }
    if any(mounts.get(d) != "tmpfs" for d in ("/tmp", str(LINK))):
        raise RuntimeError("Meeting storage must be temporary")


def target(header):
    line = header.split(b"\r\n", 1)[0]
    match = re.fullmatch(rb"CONNECT (\[[0-9a-fA-F:]+\]|[a-zA-Z0-9.-]+):443 HTTP/1\.[01]", line)
    if not match:
        raise ValueError
    host = match[1].decode("ascii").lower()
    if host in SERVICES or re.fullmatch(r"[a-z0-9-]+\.clients6\.google\.com", host):
        return host
    address = ipaddress.ip_address(host.removeprefix("[").removesuffix("]"))
    if any(address in network for network in MEDIA):
        return str(address)
    raise ValueError


async def response(reader, expected):
    if await reader.readexactly(len(expected)) != expected:
        raise ConnectionError


async def open_tunnel(host, isolation):
    reader, writer = await asyncio.open_unix_connection(SOCKS)
    try:
        writer.write(b"\x05\x01\x02")
        await response(reader, b"\x05\x02")
        writer.write(b"\x01\x05brume" + bytes([len(isolation)]) + isolation)
        await response(reader, b"\x01\x00")
        name = host.encode("ascii")
        writer.write(b"\x05\x01\x00\x03" + bytes([len(name)]) + name + b"\x01\xbb")
        await response(reader, b"\x05\x00\x00")
        kind = (await reader.readexactly(1))[0]
        size = {1: 4, 4: 16}.get(kind)
        if not size:
            raise ConnectionError
        await reader.readexactly(size + 2)
        return reader, writer
    except BaseException:
        writer.close()
        raise


async def copy(reader, writer):
    while chunk := await reader.read(65536):
        writer.write(chunk)
        await writer.drain()


class Gateway:
    def __init__(self):
        self.isolation = secrets.token_hex(24).encode("ascii")
        self.active = set()
        self.closed = False

    async def handle(self, reader, writer):
        if self.closed or len(self.active) >= 96:
            writer.close()
            return
        self.active.add(writer)
        upstream = None
        tasks = []
        try:
            async with asyncio.timeout(35):
                header = await reader.readuntil(b"\r\n\r\n")
                host = target(header)
                remote, upstream = await open_tunnel(host, self.isolation)
                writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                await writer.drain()
                hello = await reader.readexactly(6)
                if not re.fullmatch(rb"\x16\x03[\x01-\x03]..\x01", hello, re.DOTALL):
                    return
                upstream.write(hello)
            tasks = [
                asyncio.create_task(copy(reader, upstream)),
                asyncio.create_task(copy(remote, writer)),
            ]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except (ValueError, OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            if upstream is None:
                writer.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
        finally:
            writer.close()
            self.active.discard(writer)
            if upstream:
                upstream.close()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    def stop(self):
        self.closed = True
        for writer in self.active:
            writer.transport.abort()
