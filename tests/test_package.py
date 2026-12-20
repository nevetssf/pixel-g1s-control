"""Offline checks for the import and command-line interfaces."""
import subprocess
import sys
import unittest

import pixel_g1s


class PackageTests(unittest.TestCase):
    def test_compatibility(self):
        import g1s
        from device_info import StatusReader
        self.assertIs(g1s.command, pixel_g1s.command)
        self.assertIs(StatusReader, pixel_g1s.StatusReader)

    def test_module_command(self):
        result = subprocess.run(
            [sys.executable, "-m", "pixel_g1s", "--dry-run", "white", "4500", "15"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stdout.splitlines(),
                         [p.hex(" ") for p in pixel_g1s.command("white", 4500, 15)])

    def test_core_does_not_load_qt(self):
        subprocess.run([sys.executable, "-c",
                        "import pixel_g1s, sys; assert 'PySide6' not in sys.modules"],
                       check=True)
