"""Decode the Pixel AT+MESH notifications emitted by FFE2."""
import asyncio
import struct

from bleak.exc import BleakError

from .controller import WRITE, NOTIFY, command, crc16, send


def decode_frame(frame):
    if len(frame) < 13 or frame[0] != 4 or frame[-1] != 11:
        raise ValueError("Invalid frame")
    raw = bytearray(frame[1:9])
    tail = iter(frame[9:-1])
    for byte in tail:
        if byte == 52:
            byte = next(tail, None)
            if byte not in (0, 4, 11):
                raise ValueError("Invalid escape")
            byte = byte or 52
        raw.append(byte)
    if len(raw) < 11 or len(raw) != 11 + raw[8] or crc16(raw[:-2]) != raw[-2:]:
        raise ValueError("Bad length or checksum")
    return int.from_bytes(raw[6:8], "big"), bytes(raw[9:-2])


class Receiver:
    def __init__(self):
        self.parts = []
        self.last = None
        self.pages = {}
        self.event = asyncio.Event()

    def __call__(self, _, data):
        if not (data.startswith(b"AT+MESH") and data.endswith(b"\r\n") and len(data) >= 14):
            return
        last, index = divmod(data[10], 16)
        if index == 0:
            self.parts = []
            self.last = last
        if last != self.last or index != len(self.parts) or index > last:
            self.parts = []
            return
        self.parts.append(bytes(data[11:-2]))
        if index == last:
            try:
                code, payload = decode_frame(b"".join(self.parts))
            except ValueError:
                return
            if code in (0x1b1, 0x1b2, 0x1b3):
                self.pages[code - 0x1b0] = payload
                self.event.set()


def describe(pages):
    result = {}
    for number, payload in sorted(pages.items()):
        result[f"page_{number}"] = payload.hex()
    if len(p := pages.get(2, b"")) >= 9:
        result.update(product_id=p[:1].hex(), firmware_bytes=p[1:9].hex())
    if len(p := pages.get(3, b"")) >= 8:
        names = ("white", "tint", "rgb", "rgbw", "color", "effect")
        result.update(modes=[name for i, name in enumerate(names) if p[0] & (128 >> i)],
                      power_control=bool(p[1] & 128), effects=p[-1],
                      kelvin_range=struct.unpack_from(">HH", p, 3))
        if len(pages.get(1, b"")) >= 8:
            result["power"] = bool(pages[1][7])
    return result


async def request_pages(client, receiver):
    for page in (3, 2, 1) * 2:
        if page in receiver.pages:
            continue
        receiver.event.clear()
        await send(client, command("info", page))
        try:
            async with asyncio.timeout(1):
                while page not in receiver.pages:
                    await receiver.event.wait()
                    receiver.event.clear()
        except TimeoutError:
            pass
        await asyncio.sleep(0.3)


class StatusReader:
    """Keep one subscription until Bleak disconnects the client."""

    def __init__(self, client):
        self.client = client
        self.receiver = None
        self.channel = None

    async def read(self):
        failures = []
        # Pixel LCS subscribes on FFE1. FFE2 works on some connections too.
        channels = [WRITE, NOTIFY]
        if self.channel == NOTIFY:
            channels.reverse()
        for channel in channels:
            if self.receiver is None:
                receiver = Receiver()
                try:
                    await self.client.start_notify(channel, receiver)
                except (BleakError, OSError, ValueError) as error:
                    failures.append(str(error))
                    await self._release(channel)
                    continue
                self.receiver = receiver
                self.channel = channel
            self.receiver.pages.clear()
            self.receiver.parts.clear()
            await request_pages(self.client, self.receiver)
            if self.receiver.pages:
                return describe(self.receiver.pages)
            failures.append(f"No replies on {channel[:8]}")
            await self._release(channel)
        raise RuntimeError("Could not read light status. Reconnect and retry. " + " / ".join(failures))

    async def _release(self, channel):
        # CoreBluetooth can retain its callback even after setup fails.
        self.receiver = self.channel = None
        try:
            await self.client.stop_notify(channel)
        except (BleakError, OSError, ValueError):
            pass


async def read_info(client):
    """One-shot CLI read. The caller disconnects immediately afterward."""
    return await StatusReader(client).read()
