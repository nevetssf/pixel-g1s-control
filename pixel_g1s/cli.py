"""Control a Pixel G1s video light over Bluetooth LE."""
import argparse
import asyncio
import json
import sys

from bleak.exc import BleakError

from . import EFFECTS, __version__, command, connect, discover, read_info, send


async def run(args):
    if args.mode == "scan":
        devices = await discover()
        for device in devices:
            print(device.address, device.name)
        if not devices:
            raise RuntimeError("No G1s found.")
        return
    frames = ([f for page in (3, 2, 1) for f in command("info", page)]
              if args.mode == "info" else command(args.mode, *args.values))
    if args.dry_run:
        for frame in frames:
            print(frame.hex(" "))
        return
    client = await connect(args.address)
    try:
        if args.mode == "info":
            print(json.dumps(await read_info(client), indent=2))
            return
        await send(client, frames)
        print("Sent", args.mode, *args.values)

    finally:
        await client.disconnect()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="g1s", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--address", help="device address from g1s scan")
    parser.add_argument("--dry-run", action="store_true", help="Show packets without sending")
    sub = parser.add_subparsers(dest="mode", required=True)
    for name, params in {"scan": "", "info": "", "on": "", "off": "",
                         "effect": "INDEX LEVEL", "direct-rgb": "RED GREEN BLUE LEVEL", "brightness": "LEVEL",
                         "white": "KELVIN LEVEL", "color": "HUE SATURATION LEVEL",
                         "rgb": "RED GREEN BLUE LEVEL"}.items():
        p = sub.add_parser(name, description=("May flash. " + ", ".join(
            f"{i} {effect}" for i, effect in enumerate(EFFECTS))) if name == "effect" else None)
        p.set_defaults(values=[])
        if params:
            names = tuple(params.split())
            p.add_argument("values", nargs=len(names), type=int, metavar=names)
    try:
        asyncio.run(run(parser.parse_args(argv)))
    except (ValueError, RuntimeError, BleakError, OSError) as exc:
        sys.exit(str(exc) or type(exc).__name__)
