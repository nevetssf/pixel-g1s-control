# Contributing

Use Python 3.11 or newer. Follow the [environment setup](README.md#install), then install an editable checkout with the GUI and build tools.

```sh
python -m pip install -e ".[gui]" build
python -m unittest discover -s tests -v
python -m build
```

The tests use simulated Bluetooth devices. They run without a light and use Qt's offscreen platform. For library-only development, install with `python -m pip install -e .`. The desktop tests skip when PySide6 is absent.

The build produces a wheel and a source archive in `dist/`. Keep build products, virtual environments, local Bluetooth captures and device identifiers out of commits.

## Changes

- Include a regression test for fixes or new commands. Update the [API guide](docs/PYTHON_API.md) or [protocol notes](docs/PROTOCOL.md) when behavior changes.
- Keep Qt optional. Check the library and CLI without the GUI extra.
- Use `g1s --dry-run` to inspect a command before testing with hardware.
- For hardware reports, include the platform, Python version, light model, firmware if known, steps and observed output. Remove Bluetooth addresses, local file paths and other identifying details. Distinguish a successful write from a visible change on the light.
- Avoid running flashing effects around anyone who has not agreed to the test. Return the light to a steady mode afterward.
