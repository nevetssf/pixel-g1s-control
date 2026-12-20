"""Pixel G1s direct Bluetooth controller. Python 3.11+."""
import asyncio
import colorsys
import struct

from bleak import BleakClient, BleakScanner
from bleak.uuids import normalize_uuid_str

SERVICE, WRITE, NOTIFY = map(normalize_uuid_str, ("ffe0", "ffe1", "ffe2"))


EFFECTS = ("Lightning 1", "Lightning 2", "Cinema", "Police", "Ambulance",
           "Fire truck", "RGB 1", "RGB 2", "SOS", "Candlelight")


def crc16(data):
    """CRC-16/MODBUS, transmitted most significant byte first."""
    crc = 0xffff
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xa001 if crc & 1 else 0)
    return crc.to_bytes(2, "big")


def packets(command, payload):
    header = bytes(6) + command.to_bytes(2, "big")
    body = bytes([len(payload)]) + payload
    escapes = {4: b"\x34\x04", 11: b"\x34\x0b", 52: b"\x34\x00"}
    tail = b"".join(escapes.get(b, bytes([b])) for b in body + crc16(header + body))
    frame = b"\x04" + header + tail + b"\x0b"
    last = (len(frame) - 1) // 11
    result = []
    for i in range(last + 1):
        chunk = frame[i*11:i*11+11]
        result.append(bytes([0xf1, 0xdd, len(chunk)+5, 0, 0, 0, 0, last*16+i]) + chunk)
    return result


def checked(value, lo=0, hi=100):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"Expected an integer from {lo} to {hi}, got {value!r}")
    return value


def command(mode, *values):
    if mode == "info":
        page, = values or (1,)
        return packets(0x102, bytes([checked(page, 1, 3)]))
    if mode in ("on", "off"):
        return packets(0x100, bytes([int(mode == "on")]))
    if mode == "direct-rgb":
        red, green, blue, level = values
        channels = [checked(c, 0, 255) for c in (red, green, blue)]
        return packets(0x121, struct.pack(">4H", *channels, checked(level)))
    if mode == "effect":
        index, level = values
        checked(index, 0, len(EFFECTS)-1)
        checked(level)
        # Pixel LCS avoids specific mode/level combinations, then corrects level.
        initial = {37: 36, 100: 101}.get(level, level) if index in (1, 2, 4, 7) else level
        frames = packets(0x140, struct.pack(">3H", index, 0, initial))
        if initial != level:
            frames.extend(command("brightness", level))
        return frames
    if mode == "brightness":
        level, = values
        return packets(0x105, struct.pack(">H", checked(level)))
    if mode == "white":
        kelvin, level = values
        return packets(0x111, struct.pack(">HH", checked(kelvin, 2500, 8500), checked(level)))
    if mode == "color":
        hue, saturation, level = values
        return packets(0x143, struct.pack(">HHH", checked(hue, 0, 360),
                                          checked(saturation), checked(level)))
    if mode == "rgb":
        red, green, blue, level = values
        h, s, v = colorsys.rgb_to_hsv(*(checked(x, 0, 255)/255 for x in (red, green, blue)))
        return command("color", round(h*360), round(s*100), round(v*checked(level)))
    raise ValueError("Unknown mode")


async def discover(address=None):
    found = await BleakScanner.discover(timeout=3, return_adv=True)
    return [d for d, adv in found.values()
            if (adv.local_name or d.name or "").lower() in ("pixel-g1s", "g1s")
            and (not address or d.address.lower() == address.lower())]


async def connect(address=None):
    devices = await discover(address)
    if not devices:
        raise RuntimeError("No G1s found. Power it on and disconnect Pixel LCS.")
    if len(devices) > 1:
        raise RuntimeError("Multiple lights found. Run scan and select one with --address.")
    client = BleakClient(devices[0])
    await client.connect()
    try:
        service = client.services.get_service(SERVICE)
        if not service or not service.get_characteristic(WRITE):
            raise RuntimeError("Missing Pixel Bluetooth service or write characteristic.")
    except BaseException:
        await client.disconnect()
        raise
    return client


async def send(client, frames):
    for data in frames:
        await client.write_gatt_char(WRITE, data, response=False)
        await asyncio.sleep(0.1)
