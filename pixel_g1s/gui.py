"""Launch the optional Qt panel."""
import argparse
import asyncio


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address", nargs="?", help="device address from g1s scan")
    args = parser.parse_args(argv)
    try:
        from .panel import main as run_panel
    except ModuleNotFoundError as exc:
        if exc.name != "PySide6":
            raise
        parser.error("Install the GUI extra with python -m pip install '.[gui]' from the project folder.")
    asyncio.run(run_panel(args.address))


if __name__ == "__main__":
    main()
