"""Interactive G1s controller. Run with python panel.py [device-address]."""
import asyncio
import sys
import json

from PySide6.QtCore import Qt, QSettings
from PySide6.QtGui import QColor, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QInputDialog, QGridLayout, QApplication, QHBoxLayout, QLabel, QPushButton, QSlider,
    QStackedWidget, QTabBar, QVBoxLayout, QWidget,
)

from . import controller as g1s
from .wheel import Wheel
from .device_info import StatusReader


class Panel(QWidget):
    def __init__(self, address=None):
        super().__init__()
        self.pending = None
        self.loading = False
        self.effect = None
        self.last_steady = ("white", 5600, 15)
        self.settings = QSettings("PixelG1s", "Controller")
        self.client = None
        self.task = None
        self.setWindowTitle("Pixel G1s")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(QLabel("<h2>Pixel G1s</h2>"))
        self.link = QPushButton("Connect")
        self.link.clicked.connect(lambda: self.start(self.toggle()))
        top.addWidget(self.link)
        layout.addLayout(top)
        devices = QHBoxLayout()
        self.devices = QComboBox()
        self.devices.addItem(address or "Auto-select one G1s", address)
        self.scan = QPushButton("Scan")
        self.scan.clicked.connect(lambda: self.start(self.search()))
        devices.addWidget(self.devices, 1)
        devices.addWidget(self.scan)
        layout.addLayout(devices)
        actions = QHBoxLayout()
        self.actions = []
        for title, key in [("On", "on"), ("Off", "off"), ("Blackout", "blackout"),
                           ("Restore", "restore"), ("Info", "info")]:
            button = QPushButton(title)
            button.clicked.connect(lambda _, k=key: self.action(k))
            self.actions.append(button)
            actions.addWidget(button)
        layout.addLayout(actions)
        self.preview = QLabel()
        self.preview.setFixedHeight(44)
        layout.addWidget(self.preview)
        self.tabs = QTabBar()
        self.tabs.addTab("White")
        self.tabs.addTab("Color")
        self.tabs.addTab("RGB")
        self.tabs.addTab("Effects")
        layout.addWidget(self.tabs)
        self.pages = pages = QStackedWidget()
        layout.addWidget(pages)
        self.tabs.currentChanged.connect(pages.setCurrentIndex)
        white, color = QWidget(), QWidget()
        pages.addWidget(white)
        pages.addWidget(color)
        wl, cl = QVBoxLayout(white), QVBoxLayout(color)
        self.temp = self.slider(wl, "Temperature", 25, 85, 56, "00 K")
        self.presets(wl, self.temp, [("Warm", 32), ("Neutral", 45), ("Daylight", 56)])
        self.wheel = Wheel()
        self.wheel.changed.connect(self.pick)
        cl.addWidget(self.wheel, alignment=Qt.AlignCenter)
        self.hue = self.slider(cl, "Hue", 0, 360, 240, "°")
        self.sat = self.slider(cl, "Saturation", 0, 100, 100, "%")
        self.presets(cl, self.hue, [("Red", 0), ("Green", 120), ("Blue", 240)])
        rgb, effects = QWidget(), QWidget()
        pages.addWidget(rgb)
        pages.addWidget(effects)
        rl = QVBoxLayout(rgb)
        self.rgb = [self.slider(rl, name, 0, 255, value, "") for name, value
                    in zip(("Red", "Green", "Blue"), (0, 0, 255))]
        el = QGridLayout(effects)
        el.addWidget(QLabel("Effects may flash. Click a name to start."), 0, 0, 1, 2)
        for i, name in enumerate(g1s.EFFECTS):
            button = QPushButton(name)
            button.clicked.connect(lambda _, index=i: self.choose_effect(index))
            el.addWidget(button, 1+i//2, i%2)
        self.stop_effect = QPushButton("Stop effect (Esc)")
        self.escape = QShortcut("Esc", self)
        self.escape.activated.connect(self.stop_effect.click)
        self.stop_effect.clicked.connect(lambda: self.apply_steady(self.last_steady))
        el.addWidget(self.stop_effect, 6, 0)
        stop = QPushButton("Return to steady white")
        stop.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
        el.addWidget(stop, 6, 1)
        self.level = self.slider(layout, "Brightness", 0, 100, 15, "%")
        saved = QHBoxLayout()
        self.saved = QComboBox()
        self.saved.addItems(sorted(self.presets_data()))
        saved.addWidget(self.saved, 1)
        self.save = QPushButton("Save preset")
        self.save.clicked.connect(self.save_preset)
        self.load = QPushButton("Recall")
        self.load.clicked.connect(self.recall)
        saved.addWidget(self.save)
        saved.addWidget(self.load)
        layout.addLayout(saved)
        self.status = QLabel("Connect to control your light.")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        layout.addWidget(self.status)
        self.tabs.currentChanged.connect(self.change_tab)
        self.preview_color()
        self.refresh()

    def slider(self, layout, name, low, high, initial, suffix):
        label = QLabel()
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(initial)
        label.setText(f"{name}   {initial}{suffix}")
        slider.valueChanged.connect(lambda v: label.setText(f"{name}   {v}{suffix}"))
        slider.valueChanged.connect(self.preview_color)
        slider.valueChanged.connect(self.commit)
        layout.addWidget(label)
        layout.addWidget(slider)
        return slider

    def presets(self, layout, slider, choices):
        row = QHBoxLayout()
        for name, value in choices:
            button = QPushButton(name)
            button.clicked.connect(lambda _, v=value: self.select(slider, v))
            row.addWidget(button)
        layout.addLayout(row)

    def select(self, slider, value):
        slider.setValue(value)
        if slider is self.hue:
            self.sat.setValue(100)
        self.commit()

    def change_tab(self, index):
        self.effect = None
        self.preview_color()
        self.refresh()
        if index != 3:
            self.commit()

    def choose_effect(self, index):
        self.effect = index
        self.stop_effect.setEnabled(True)
        self.preview_color()
        self.commit()

    def pick(self, hue, saturation):
        self.hue.setValue(hue)
        self.sat.setValue(saturation)

    def presets_data(self):
        return json.loads(self.settings.value("presets", "{}"))

    def save_preset(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Name (existing names are replaced)")
        name = name.strip()
        if ok and name:
            presets = self.presets_data()
            presets[name] = self.selection()
            self.settings.setValue("presets", json.dumps(presets))
            self.settings.sync()
            self.saved.clear()
            self.saved.addItems(sorted(presets))
            self.saved.setCurrentText(name)
            self.refresh()

    def recall(self):
        self.apply_steady(self.presets_data()[self.saved.currentText()])

    def apply_steady(self, selection):
        mode, *values = selection
        self.loading = True
        try:
            self.tabs.setCurrentIndex(("white", "color", "direct-rgb").index(mode))
            self.level.setValue(values.pop())
            if mode == "white":
                self.temp.setValue(values[0]//100)
            elif mode == "color":
                self.pick(*values)
            else:
                for slider, value in zip(self.rgb, values):
                    slider.setValue(value)
        finally:
            self.loading = False
        self.commit()

    async def search(self):
        self.status.setText("Scanning…")
        found = await g1s.discover()
        self.devices.clear()
        for device in found:
            self.devices.addItem(device.address, device.address)
        if not found:
            self.devices.addItem("Auto-select one G1s", None)
        self.status.setText(f"Found {len(found)} lights. Select one and connect.")

    def action(self, key):
        if key == "restore":
            self.commit()
        else:
            self.start(self.control(key))

    async def control(self, key):
        if key == "info":
            self.status.setText("Reading light information…")
            info = await self.reader.read()
            fields = [f"{k.replace('_',' ')} = {v}" for k, v in info.items()
                      if not k.startswith("page_")]
            self.status.setText(" · ".join(fields) or str(info))
            return
        frames = g1s.command("brightness", 0) if key == "blackout" else g1s.command(key)
        await g1s.send(self.client, frames)
        self.status.setText(f"Sent {key}.")

    def preview_color(self):
        index = self.tabs.currentIndex()
        self.wheel.hue, self.wheel.saturation = self.hue.value(), self.sat.value()
        self.wheel.update()
        self.preview.clear()
        if index == 3:
            self.preview.setStyleSheet("")
            self.preview.setText("Choose an effect" if self.effect is None else g1s.EFFECTS[self.effect])
            return
        if index == 2:
            color = QColor(*(slider.value() for slider in self.rgb))
        elif index == 1:
            color = QColor.fromHsvF(self.hue.value()/360, self.sat.value()/100, 1)
        else:
            # Approximate warm-to-cool swatch, not a calibrated display.
            t = (self.temp.value()-25)/60
            color = QColor(round(255-48*t), round(181+49*t), round(105+150*t))
        self.preview.setStyleSheet(f"background: {color.name()}; border-radius: 12px")

    def refresh(self):
        connected = self.client is not None and self.client.is_connected
        self.link.setText("Disconnect" if connected else "Connect")
        self.link.setEnabled(self.task is None)
        enabled = connected and (self.task is None or self.pending is not None)
        self.scan.setEnabled(not connected and self.task is None)
        self.devices.setEnabled(self.scan.isEnabled())
        for button in self.actions:
            button.setEnabled(connected and self.task is None)
        self.stop_effect.setEnabled(enabled and self.effect is not None)
        self.save.setEnabled(enabled and self.tabs.currentIndex() != 3)
        self.load.setEnabled(enabled and self.saved.count() > 0)
        self.tabs.setEnabled(enabled)
        self.level.setEnabled(enabled)
        self.pages.setEnabled(enabled)

    def start(self, action):
        self.task = asyncio.create_task(self.perform(action))
        self.refresh()

    async def perform(self, action):
        try:
            await action
        except Exception as error:
            self.status.setText(str(error) or type(error).__name__)
        finally:
            self.task = None
            self.refresh()

    async def toggle(self):
        if self.client and self.client.is_connected:
            await self.client.disconnect()
            self.client = self.reader = None
            self.status.setText("Disconnected")
        else:
            self.status.setText("Searching for your G1s…")
            self.client = await g1s.connect(self.devices.currentData())
            self.reader = StatusReader(self.client)
            self.effect = None
            self.preview_color()
            self.status.setText("Connected. Sliders update the light as you drag.")

    def selection(self):
        level = self.level.value()
        index = self.tabs.currentIndex()
        if index == 0:
            return ("white", self.temp.value()*100, level)
        if index == 1:
            return ("color", self.hue.value(), self.sat.value(), level)
        if index == 2:
            return ("direct-rgb", *(s.value() for s in self.rgb), level)
        if self.effect is not None:
            return ("effect", self.effect, level)
        return (*self.last_steady[:-1], level)

    def commit(self):
        if self.loading or not self.client or not self.client.is_connected:
            return
        mode, *values = self.selection()
        if mode != "effect":
            self.last_steady = (mode, *values)
        frames = g1s.command(mode, *values)
        summary = g1s.EFFECTS[values[0]] if mode == "effect" else mode
        self.pending = (frames, f"Sent {summary} at {values[-1]}% brightness.")
        if self.task is None:
            self.start(self.write())

    async def write(self):
        try:
            while self.pending is not None:
                current = self.pending
                frames, summary = current
                self.status.setText("Sending…")
                await g1s.send(self.client, frames)
                self.status.setText(summary)
                if self.pending == current:
                    break
        finally:
            self.pending = None


async def main(address=None):
    app = QApplication(sys.argv[:1])
    panel = Panel(address)
    panel.show()
    try:
        while panel.isVisible():
            app.processEvents()
            if panel.client and not panel.task and not panel.client.is_connected:
                panel.client = panel.reader = None
                panel.refresh()
                panel.status.setText("Connection lost. Click Connect to retry.")
            await asyncio.sleep(0.016)
    finally:
        if panel.task:
            await panel.task
        if panel.client:
            await panel.client.disconnect()
