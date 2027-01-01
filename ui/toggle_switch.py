"""Painted capsule toggle switch matching the Anodized Spec control grammar."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen
from PyQt6.QtWidgets import QAbstractButton, QWidget

from ui.theme import THEME


class ToggleSwitch(QAbstractButton):
    """Right-aligned On/Off label with a 36x20 painted capsule toggle."""

    _TRACK_W = 36
    _TRACK_H = 20
    _KNOB_SIZE = 14
    _KNOB_PAD = 3

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(86, 28)
        self.setMaximumHeight(28)

    def sizeHint(self) -> QSize:
        return QSize(86, 28)

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        del a0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        checked = self.isChecked()
        enabled = self.isEnabled()
        hovered = self.underMouse() and enabled

        track_x = float(self.width() - self._TRACK_W - 2)
        track_y = float((self.height() - self._TRACK_H) / 2.0)
        track_rect = QRectF(track_x, track_y, float(self._TRACK_W), float(self._TRACK_H))

        # Status text left of the capsule
        label_text = "On" if checked else "Off"
        text_color = QColor(
            THEME["text"]
            if enabled and checked
            else THEME["text_muted"]
            if enabled
            else THEME["text_disabled"]
        )
        font = QFont(self.font())
        font.setPointSizeF(11.0)
        font.setWeight(QFont.Weight.Medium if checked else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(text_color)
        text_rect = QRectF(0.0, 0.0, track_x - 8.0, float(self.height()))
        painter.drawText(
            text_rect,
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            label_text,
        )

        # Track fill
        if checked:
            fill = QColor(
                THEME["accent_hover"]
                if hovered
                else THEME["accent"]
                if enabled
                else THEME["accent_soft_border"]
            )
        else:
            fill = QColor(
                "#3a424c" if hovered else THEME["switch_off"] if enabled else THEME["hairline"]
            )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawRoundedRect(track_rect, self._TRACK_H / 2.0, self._TRACK_H / 2.0)

        # Focus ring
        if self.hasFocus() and enabled:
            ring_pen = QPen(QColor(THEME["accent"] if not checked else THEME["text_bright"]), 1.5)
            painter.setPen(ring_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(
                track_rect.adjusted(-2.0, -2.0, 2.0, 2.0),
                (self._TRACK_H + 4.0) / 2.0,
                (self._TRACK_H + 4.0) / 2.0,
            )

        # Knob
        knob_x = (
            track_x + self._TRACK_W - self._KNOB_SIZE - self._KNOB_PAD
            if checked
            else track_x + self._KNOB_PAD
        )
        knob_y = track_y + self._KNOB_PAD
        knob_color = QColor(THEME["switch_knob"] if enabled else THEME["text_dim"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(knob_color)
        painter.drawEllipse(QRectF(knob_x, knob_y, float(self._KNOB_SIZE), float(self._KNOB_SIZE)))
        painter.end()


class StatusDot(QWidget):
    """6x6 painted status indicator for the sticky bottom action bar."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(8, 8)
        self._active = False

    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self.update()

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        del a0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(THEME["accent"] if self._active else THEME["switch_off"]))
        painter.drawEllipse(QRectF(1.0, 1.0, 6.0, 6.0))
        painter.end()
