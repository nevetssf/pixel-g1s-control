import unittest
from unittest.mock import AsyncMock, call

import pixel_g1s as g1s


class Protocol(unittest.TestCase):
    def test_crc(self):
        self.assertEqual(g1s.crc16(b"123456789"), bytes.fromhex("4b37"))

    def test_confirmed_blue(self):
        self.assertEqual(g1s.command("color", 240, 100, 15), [
            bytes.fromhex("f1dd1000000000100400000000000001430600"),
            bytes.fromhex("f1dd0d0000000011f00064000fc42e0b"),
        ])

    def test_white(self):
        self.assertEqual(g1s.command("white", 5600, 20), [
            bytes.fromhex("f1dd1000000000100400000000000001113404"),
            bytes.fromhex("f1dd0c000000001115e000145fe40b"),
        ])

    def test_escaping(self):
        self.assertEqual(g1s.command("color", 4, 11, 52)[1][8:],
                         bytes.fromhex("340400340b003400dfee0b"))

    def test_rgb(self):
        self.assertEqual(g1s.command("rgb", 0, 0, 255, 15),
                         g1s.command("color", 240, 100, 15))
        self.assertEqual(g1s.command("rgb", 128, 0, 0, 100),
                         g1s.command("color", 0, 100, 50))

    def test_ranges(self):
        for args in [("color", 361, 0, 50), ("white", 2400, 10),
                     ("brightness", -1), ("color", 10, 101, 5),
                     ("rgb", 0, 256, 10, 30), ("white", 8500, 101)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                g1s.command(*args)


class Bluetooth(unittest.IsolatedAsyncioTestCase):
    async def test_writes(self):
        client = AsyncMock()
        frames = g1s.command("brightness", 10)
        await g1s.send(client, frames)
        self.assertEqual(client.write_gatt_char.await_args_list,
                         [call(g1s.WRITE, data, response=False) for data in frames])


class Extended(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(g1s.command("on"), g1s.packets(0x100, b"\x01"))
        self.assertEqual(g1s.command("off"), g1s.packets(0x100, b"\x00"))
        self.assertEqual(g1s.command("direct-rgb", 255, 128, 0, 50),
                         g1s.packets(0x121, bytes.fromhex("00ff008000000032")))
        for n in range(10):
            self.assertEqual(g1s.command("effect", n, 10),
                             g1s.packets(0x140, bytes([0,n,0,0,0,10])))
        self.assertEqual(g1s.command("effect", 1, 37),
                         g1s.command("effect", 1, 36) + g1s.command("brightness", 37))
        with self.assertRaises(ValueError):
            g1s.command("effect", 10, 15)

    def test_replies(self):
        from pixel_g1s.device_info import Receiver, describe
        receiver = Receiver()
        for part in ("200400000000112201b2090c", "210101ac800003083404fc03", "220b"):
            receiver(None, b"AT+MESH\0\0\0" + bytes.fromhex(part) + b"\r\n")
        self.assertEqual(describe(receiver.pages)["firmware_bytes"], "0101ac8000030804")
        reply = describe({3: bytes.fromhex("ac800009c42134006400ff00ff00ff0168006400640064000a")})
        self.assertEqual(reply["effects"], 10)
        self.assertEqual(reply["kelvin_range"], (2500, 8500))
        self.assertTrue(reply["power_control"])
        self.assertEqual(reply["modes"], ["white", "rgb", "color", "effect"])

    def test_corrupt(self):
        from pixel_g1s.device_info import decode_frame
        with self.assertRaises(ValueError):
            decode_frame(bytes.fromhex("0400000000112201b10a0000000c000c0001b4006fb00b"))


class StatusChannels(unittest.IsolatedAsyncioTestCase):
    async def test_fallback_and_cleanup(self):
        from unittest.mock import patch
        from pixel_g1s.device_info import read_info
        from bleak.exc import BleakError
        client = AsyncMock()
        client.start_notify.side_effect = [BleakError("setup failed"), None]
        client.stop_notify.side_effect = [ValueError("not subscribed"), None]

        async def reply(_, receiver):
            receiver.pages[2] = bytes.fromhex("0c0101ac8000030804")

        with patch("pixel_g1s.device_info.request_pages", side_effect=reply):
            self.assertEqual((await read_info(client))["product_id"], "0c")
        self.assertEqual(client.stop_notify.await_args_list, [call(g1s.WRITE)])

    async def test_repeat_read_uses_fresh_pages_and_one_subscription(self):
        from unittest.mock import patch
        from pixel_g1s.device_info import StatusReader
        client = AsyncMock()
        reader = StatusReader(client)
        states = iter([0, 1])

        async def reply(_, receiver):
            self.assertFalse(receiver.pages)
            receiver.pages[1] = bytes(7) + bytes([next(states)])
            receiver.pages[3] = bytes.fromhex("ac800009c42134006400ff00ff00ff0168006400640064000a")

        with patch("pixel_g1s.device_info.request_pages", side_effect=reply):
            self.assertFalse((await reader.read())["power"])
            self.assertTrue((await reader.read())["power"])
        client.start_notify.assert_awaited_once()
        client.stop_notify.assert_not_awaited()
