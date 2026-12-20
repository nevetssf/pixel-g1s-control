"""HSV wheel with saturation increasing toward the rim."""
import math

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QConicalGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget


class Wheel(QWidget):
    changed = Signal(int, int)

    def __init__(self):
        super().__init__()
        self.setFixedSize(154, 154)
        self.hue = self.saturation = 0
        self.setAccessibleName("Color wheel")
        self.setCursor(Qt.CrossCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        center = QPointF(77, 77)
        spectrum = QConicalGradient(center, 0)
        for i in range(7):
            spectrum.setColorAt(i/6, QColor.fromHsv(i*60 % 360, 255, 255))
        fade = QRadialGradient(center, 70)
        fade.setColorAt(0, QColor("white"))
        fade.setColorAt(1, QColor(255, 255, 255, 0))
        painter.setPen(Qt.NoPen)
        for gradient in (spectrum, fade):
            painter.setBrush(gradient)
            painter.drawEllipse(center, 70, 70)
        a = math.radians(self.hue)
        point = center + QPointF(math.cos(a), -math.sin(a)) * (self.saturation * .7)
        painter.setBrush(Qt.NoBrush)
        for color, width in [("black", 4), ("white", 2)]:
            painter.setPen(QPen(QColor(color), width))
            painter.drawEllipse(point, 5, 5)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            dx, dy = event.position().x()-77, 77-event.position().y()
            self.changed.emit(round(math.degrees(math.atan2(dy, dx))) % 360,
                              min(100, round(math.hypot(dx, dy)/.7)))

    mousePressEvent = mouseMoveEvent
