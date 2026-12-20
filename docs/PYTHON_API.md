# Pixel G1s Python API

The [desktop panel](../pixel_g1s/panel.py) and CLI share the same [controller](../pixel_g1s/controller.py) and [status decoder](../pixel_g1s/device_info.py). The library requires Python 3.11+ and Bleak. Qt is optional.

## First script

[Install the package](../README.md#install) in your Python environment. From a source checkout, run `python -m pip install .`. You can then import `pixel_g1s` from any directory. Disconnect the desktop panel and any phone controller before connecting.

This example sets steady white at 4500 K and 15%, then disconnects. The light keeps its setting.

```python
import asyncio
import pixel_g1s as g1s

async def main():
    client = await g1s.connect()
    try:
        await g1s.send(client, g1s.command("white", 4500, 15))
    finally:
        await client.disconnect()

asyncio.run(main())
```

In an existing async application, use `await main()` on its event loop. Keep the same connection and event loop for a series of changes. Await each send before starting another. Concurrent writes can interleave fragments. If several tasks share a light, use one asyncio.Lock for both commands and status reads.

## Find a light and read its status

This example leaves the lighting settings unchanged. It lists nearby devices and queries one only if the scan found exactly one.

```python
import asyncio
import pixel_g1s as g1s
from pixel_g1s import StatusReader

async def main():
    devices = await g1s.discover()
    for device in devices:
        print(device.name, device.address)
    if len(devices) != 1:
        return
    client = await g1s.connect(devices[0].address)
    try:
        reader = StatusReader(client)
        info = await reader.read()
        print(info.get("power", "unknown"), info.get("modes", []))
    finally:
        await client.disconnect()

asyncio.run(main())
```

- `await g1s.discover(address=None)` returns a list of matching Bleak devices after a three-second scan. Use the address returned on this computer. macOS uses a local UUID.
- `await g1s.connect(address=None)` scans and returns a connected BleakClient. It raises RuntimeError for no match, multiple matches or a missing control service. With several lights, pass the selected address explicitly.
- `await reader.read()` returns a dictionary. Reuse one StatusReader per connection. Create another after reconnecting. The client releases notifications on disconnect.
- Replies can be partial. Possible keys include `power`, `power_control`, `modes`, `effects` (count), `kelvin_range`, `product_id`, `firmware_bytes` and raw hex strings `page_1` through `page_3`. Missing fields are unknown. There is no reliable readback of the current color, brightness or active effect.
- A failed status query can raise RuntimeError. Bluetooth operations can also raise bleak.exc.BleakError or OSError. Disconnect in a finally block and reconnect before retrying a lost connection.

## Send commands

`g1s.command(mode, *values)` builds a list of byte strings without touching Bluetooth. Pass the result to `await g1s.send(client, frames)`. Successful completion means the writes were submitted. The light does not acknowledge each setting.

| Example arguments to g1s.command | Meaning |
|---|---|
| `"on"` or `"off"` | Remote power. Keep the physical switch on. |
| `"brightness", 25` | Change the current mode's brightness to 25%. |
| `"white", 4500, 15` | Temperature in kelvin (2500–8500), brightness. |
| `"color", 240, 100, 15` | Hue in degrees (0–360), saturation, brightness. |
| `"direct-rgb", 0, 64, 0, 20` | Native red, green, blue channels (0–255 each), brightness. This is the panel's RGB tab. |
| `"rgb", 255, 80, 0, 20` | Convert RGB to hue and saturation. Scale brightness by the highest channel divided by 255. |
| `"effect", 9, 5` | Effect index (0–9), brightness. Index 9 selects Candlelight. |
| `"info", 3` | Build one information request for page 1, 2 or 3. Use StatusReader for decoded replies. |

All levels and saturation are integer percentages from 0 through 100. Use integers for every numeric argument. Out-of-range values raise ValueError. To inspect packets offline, run the following in Python.

```python
import pixel_g1s as g1s

for frame in g1s.command("white", 4500, 15):
    print(frame.hex(" "))
print(list(enumerate(g1s.EFFECTS)))
```

**Effects can flash and may continue after disconnecting.** Send a steady white, color or direct RGB command to stop an effect. The app remembers presets and previous settings in the panel. In scripts, save the desired steady command yourself. For example, inside the connected try block above you can use the following sequence for a temporary blackout.

```python
steady = g1s.command("white", 4500, 15)
await g1s.send(client, steady)
try:
    await g1s.send(client, g1s.command("brightness", 0))
    await asyncio.sleep(2)
finally:
    await g1s.send(client, steady)
```

For the packet format, effect list and observed device differences, see [PROTOCOL.md](PROTOCOL.md).
