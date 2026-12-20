import asyncio
import os
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from pixel_g1s.panel import QApplication, Panel, Qt, QPushButton
    from PySide6.QtTest import QTest
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    raise unittest.SkipTest(str(exc))

import pixel_g1s as g1s


class Desktop(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    async def test_controls(self):
        window = Panel()
        client = AsyncMock()
        client.is_connected = True
        with patch("pixel_g1s.controller.connect", return_value=client):
            window.link.click()
            await window.task
        self.assertTrue(window.level.isEnabled())
        window.show()
        self.app.processEvents()
        slider = window.level
        client.write_gatt_char.assert_not_awaited()
        slider.setSliderDown(True)
        slider.setSliderPosition(18)
        await asyncio.sleep(0)
        self.assertTrue(slider.isSliderDown())
        client.write_gatt_char.assert_awaited()
        slider.setSliderPosition(19)
        slider.setSliderPosition(20)
        await window.task
        self.assertEqual([c.args[1] for c in client.write_gatt_char.await_args_list],
                         g1s.command("white", 5600, 18) + g1s.command("white", 5600, 20))
        slider.setSliderDown(False)
        self.assertIsNone(window.task)
        client.reset_mock()
        window.tabs.setCurrentIndex(1)
        await window.task
        self.assertEqual([c.args[1] for c in client.write_gatt_char.await_args_list],
                         g1s.command("color", 240, 100, 20))
        client.reset_mock()
        window.sat.setValue(50)
        red = next(b for b in window.findChildren(QPushButton) if b.text() == "Red")
        red.click()
        await window.task
        self.assertEqual([c.args[1] for c in client.write_gatt_char.await_args_list],
                         g1s.command("color", 0, 100, 20))
        client.reset_mock()
        QTest.keyClick(slider, Qt.Key_Right)
        await asyncio.sleep(0)
        QTest.keyClick(slider, Qt.Key_Right)
        QTest.keyClick(slider, Qt.Key_Right)
        slider.setValue(70)
        await window.task
        self.assertEqual([c.args[1] for c in client.write_gatt_char.await_args_list],
                         g1s.command("color", 0, 100, 21) + g1s.command("color", 0, 100, 70))
        window.link.click()
        await window.task
        client.disconnect.assert_awaited_once()
        window.close()

    async def test_extended_controls(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from pixel_g1s.panel import QSettings
        with TemporaryDirectory() as directory:
            w = Panel()
            w.settings = QSettings(directory + "/test.ini", QSettings.IniFormat)
            devices = [SimpleNamespace(address=name) for name in ("A", "B")]
            with patch("pixel_g1s.controller.discover", return_value=devices):
                await w.search()
            w.devices.setCurrentIndex(1)
            client = AsyncMock()
            client.is_connected = True
            with patch("pixel_g1s.controller.connect", return_value=client) as connect:
                w.link.click()
                await w.task
                connect.assert_awaited_once_with("B")
            with patch("pixel_g1s.controller.send", new_callable=AsyncMock) as send:
                w.tabs.setCurrentIndex(3)
                send.assert_not_awaited()
                self.assertIsNone(w.task)
                w.choose_effect(9)
                await w.task
                send.assert_awaited_with(w.client, g1s.command("effect", 9, 15))
                w.tabs.setCurrentIndex(2)
                w.rgb[0].setValue(100)
                await w.task
                send.assert_awaited_with(w.client, g1s.command("direct-rgb", 100, 0, 255, 15))
                with patch("pixel_g1s.panel.QInputDialog.getText", return_value=("violet", True)):
                    w.save_preset()
                w.tabs.setCurrentIndex(1)
                w.wheel.changed.emit(80, 70)
                await w.task
                send.assert_awaited_with(w.client, g1s.command("color", 80, 70, 15))
                send.reset_mock()
                w.recall()
                await w.task
                send.assert_awaited_once_with(w.client, g1s.command("direct-rgb", 100, 0, 255, 15))
                for key in ("off", "on"):
                    w.action(key)
                    await w.task
                    send.assert_awaited_with(w.client, g1s.command(key))
            w.close()

    async def test_effect_stop_and_blackout(self):
        w = Panel()
        w.client = AsyncMock()
        w.client.is_connected = True
        w.refresh()
        with patch("pixel_g1s.controller.send", new_callable=AsyncMock) as send:
            w.apply_steady(("color", 272, 80, 27))
            await w.task
            w.action("blackout")
            await w.task
            send.assert_awaited_with(w.client, g1s.command("brightness", 0))
            w.action("restore")
            await w.task
            send.assert_awaited_with(w.client, g1s.command("color", 272, 80, 27))
            w.tabs.setCurrentIndex(3)
            self.assertFalse(w.stop_effect.isEnabled())
            for i in range(10):
                w.choose_effect(i)
                await w.task
                send.assert_awaited_with(w.client, g1s.command("effect", i, 27))
            w.level.setValue(5)
            await w.task
            send.reset_mock()
            w.show()
            w.activateWindow()
            self.app.processEvents()
            QTest.keyClick(w, Qt.Key_Escape)
            await w.task
            send.assert_awaited_once_with(w.client, g1s.command("color", 272, 80, 27))
            self.assertEqual(w.tabs.currentIndex(), 1)
            self.assertEqual(w.level.value(), 27)
            self.assertIsNone(w.effect)
        w.close()
