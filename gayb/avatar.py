from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


class AvatarWidget(QWidget):
    def __init__(self, parent=None, size: int = 220, mode: str = "3d"):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.mode = mode
        self.speaking = False
        self.gesture = "idle"
        self._text = ""
        self._mouth_open = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(80)

    def set_speaking(self, speaking: bool) -> None:
        self.speaking = bool(speaking)
        if not self.speaking:
            self._mouth_open = 0.0
            self.update()

    def set_mode(self, mode: str) -> None:
        if mode not in {"2d", "3d"}:
            raise ValueError("Le mode avatar doit être '2d' ou '3d'.")
        self.mode = mode
        self.update()

    def set_gesture(self, gesture: str) -> None:
        if gesture not in {"idle", "talk", "wave", "listen"}:
            raise ValueError("Geste/avatar inconnu.")
        self.gesture = gesture
        self.update()

    def speak_text(self, text: str) -> None:
        self._text = text
        self.set_gesture("talk")
        self.set_speaking(True)
        duration = max(1500, min(15000, len(text) * 70))
        QTimer.singleShot(duration, lambda: self.set_speaking(False))

    def _animate(self) -> None:
        if self.speaking:
            self._mouth_open = 0.5 + 0.5 * ((self._mouth_open + 0.35 + len(self._text) % 3 * 0.1) % 1.0)
            self.update()

    def paintEvent(self, event) -> None:  # noqa: ARG002
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        painter.translate((self.width() - side) / 2, (self.height() - side) / 2)
        if self.mode == "3d":
            gradient = QLinearGradient(0, 0, side, side)
            gradient.setColorAt(0, QColor("#35d6ff"))
            gradient.setColorAt(0.55, QColor("#176b87"))
            gradient.setColorAt(1, QColor("#071018"))
            painter.setBrush(gradient)
        else:
            painter.setBrush(QColor("#176b87"))
        painter.setPen(QPen(QColor("#35d6ff"), 3))
        painter.drawEllipse(10, 10, side - 20, side - 20)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#d9f7ff"))
        painter.drawEllipse(side * 0.28, side * 0.30, side * 0.12, side * 0.12)
        painter.drawEllipse(side * 0.60, side * 0.30, side * 0.12, side * 0.12)
        path = QPainterPath()
        path.moveTo(side * 0.30, side * 0.62)
        path.quadTo(side * 0.50, side * (0.62 + 0.18 * self._mouth_open), side * 0.70, side * 0.62)
        path.quadTo(side * 0.50, side * (0.70 + 0.12 * self._mouth_open), side * 0.30, side * 0.62)
        painter.setBrush(QColor("#071018"))
        painter.drawPath(path)
        if self.gesture == "wave":
            painter.setBrush(QColor("#d9f7ff"))
            painter.drawEllipse(side * 0.78, side * 0.48, side * 0.14, side * 0.20)
        elif self.gesture == "listen":
            painter.setBrush(QColor("#35d6ff"))
            painter.drawEllipse(side * 0.18, side * 0.42, side * 0.08, side * 0.16)
