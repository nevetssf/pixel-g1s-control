"""Compatibility entry point for scripts using import g1s or python g1s.py."""
from pixel_g1s import *  # noqa: F403
from pixel_g1s.cli import main, run

if __name__ == "__main__":
    main()
