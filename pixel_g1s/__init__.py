"""Control Pixel G1s lights over Bluetooth LE without loading Qt."""

__version__ = "0.1.0"

from .controller import (
    EFFECTS, NOTIFY, SERVICE, WRITE, checked, command, connect, crc16, discover,
    packets, send,
)
from .device_info import StatusReader, read_info

__all__ = [
    "EFFECTS", "NOTIFY", "SERVICE", "WRITE", "StatusReader", "checked", "command",
    "connect", "crc16", "discover", "packets", "read_info", "send", "__version__",
]
