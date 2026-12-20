# Pixel G1s Bluetooth controller

Control a [Pixel G1s video light](https://store.pixelhk.com/products/pixel-g1s-portable-rgb-pocket-light) from a Python script, the command line or a desktop panel. Set white temperature, brightness, hue, saturation, RGB channels and effects over Bluetooth Low Energy. The panel also provides a color wheel and saved presets.

This is an independent project. It works locally without a Pixel account or phone app. USB can stay connected for charging.

## Install

Use Python 3.11 or newer. From a clone or extracted source archive, create a virtual environment in the directory containing `pyproject.toml`.

**macOS and Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the library and command-line tool with `python -m pip install .`. For the desktop app, install the GUI extra instead.

```sh
python -m pip install ".[gui]"
g1s-panel
```

On macOS, you can also open `Pixel G1s.command` after installing the GUI in the local `.venv`. Allow Bluetooth access when prompted. On Linux, enable BlueZ.

## Connect your light

1. Turn on the physical power switch and enable Bluetooth on your computer.
2. Disconnect Pixel LCS and any other controller using the light.
3. Click **Connect** in the desktop panel. With multiple lights, click **Scan**, select an address and connect. Use **Info** to check power and capabilities.

Sliders update the light as you drag. Connecting alone leaves the light unchanged. The panel starts with suggested settings because the G1s does not report its current color or brightness.

**Some effects flash rapidly.** Opening the Effects tab leaves the light unchanged. Select an effect to start it. Press **Esc** to return to the last steady setting in the panel. Disconnecting can leave an effect running.

Blackout sets brightness to zero. Restore reapplies the panel selection, including a selected effect. Save preset stores a steady setting locally. Recall applies it immediately.

## Command line

Disconnect the panel before using the CLI. Run `g1s --help` or `python -m pixel_g1s --help` for the full command list.

```sh
g1s scan
g1s info
g1s white 4500 15
g1s brightness 25
g1s color 240 100 15
g1s direct-rgb 0 64 0 20
g1s off
g1s on
```

White takes kelvin (2500–8500) and brightness. Color takes hue (0–360), saturation and brightness. Brightness and saturation are percentages. Direct RGB takes three channels (0–255) and brightness. The separate `rgb` command converts RGB to hue and saturation and scales brightness by the strongest channel.

Use `g1s --address ADDRESS white 4500 15` to select one device from a scan. To inspect packets without connecting, run `g1s --dry-run white 4500 15`.

## Python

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

See the [Python API guide](docs/PYTHON_API.md) for device selection, status reads and command parameters. The [Bluetooth protocol notes](docs/PROTOCOL.md) describe packet framing and effect IDs. The original `import g1s`, `python g1s.py` and `python panel.py` entry points still work from the source directory.

## Compatibility and development

The controller uses Bleak and optional PySide6. Hardware tests on Apple silicon with Python 3.12 confirmed power, brightness, white temperature, HSI and direct RGB. The device advertised ten effects. Each command was sent, but the individual effect mappings still need visual confirmation. Windows and Linux hardware testing is welcome.

See [Contributing](CONTRIBUTING.md) for offline tests, builds and hardware reports.

## License

[MIT](LICENSE)
