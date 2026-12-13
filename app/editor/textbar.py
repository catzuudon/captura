"""Small floating bar for text: one of four generic fonts, and a size stepper.

Appears next to the main toolbar while the text tool is active or a text
object is selected, and edits that text (or the defaults for the next one).
"""
from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPen
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QWidget

from app import theme
from app.editor.toolbar import _STYLE, _AnimButton
from app.editor.tools import TEXT_FONTS, TEXT_SIZES, make_font


class _TextButton(_AnimButton):
    """Animated button that draws a text label instead of an icon. When
    ``checked`` it gets the same blue tint and outline as an active tool."""

    def __init__(self, parent: QWidget, label: str, width: int, font: QFont | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(QSize(width, 32))
        self._label = label
        self._font = font or QFont()

    def set_label(self, label: str) -> None:
        self._label = label
        self.update()

    def _paint_content(self, p) -> None:
        w, h = self.width(), self.height()
        if self.isChecked():
            p.setPen(QPen(QColor(theme.ACCENT), 1))
            p.setBrush(QColor(theme.ACCENT_RGB[0], theme.ACCENT_RGB[1], theme.ACCENT_RGB[2], 56))
            p.drawRoundedRect(QRectF(-w / 2 + 0.5, -h / 2 + 0.5, w - 1, h - 1), 9, 9)
        p.setOpacity(1.0 if self.isChecked() else 0.8 + 0.2 * self._hover)
        p.setPen(QColor("#ffffff"))
        p.setFont(self._font)
        p.drawText(QRectF(-w / 2, -h / 2, w, h), Qt.AlignmentFlag.AlignCenter, self._label)


class TextBar(QWidget):
    font_chosen = pyqtSignal(str)   # a key of TEXT_FONTS
    size_chosen = pyqtSignal(int)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toolbar")  # same look as the main toolbar
        self.setStyleSheet(_STYLE)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._size = 16
        self._font_buttons: dict[str, _TextButton] = {}

        row = QHBoxLayout(self)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(3)
        for key, (name, _families) in TEXT_FONTS.items():
            btn = _TextButton(self, "Aa", 38, make_font(key, 12))
            btn.setCheckable(True)
            btn.setToolTip(name)
            btn.clicked.connect(lambda _=False, k=key: self._pick_font(k))
            self._font_buttons[key] = btn
            row.addWidget(btn)
        sep = QFrame(self)
        sep.setFrameShape(QFrame.Shape.VLine)
        row.addWidget(sep)
        self._minus = _TextButton(self, "−", 30, QFont("Segoe UI", 13))
        self._minus.setToolTip("Smaller")
        self._minus.clicked.connect(lambda: self._step(-1))
        self._value = _TextButton(self, "16", 34, QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        self._value.setToolTip("Text size")
        self._value.setEnabled(False)
        self._plus = _TextButton(self, "+", 30, QFont("Segoe UI", 13))
        self._plus.setToolTip("Larger")
        self._plus.clicked.connect(lambda: self._step(1))
        for w in (self._minus, self._value, self._plus):
            row.addWidget(w)

        self._slide = QPropertyAnimation(self, b"geometry", self)
        self._slide.setDuration(200)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.set_state("sans", 16)
        self.hide()

    # -- state -------------------------------------------------------------------

    def set_state(self, key: str, size: int) -> None:
        """Show a font/size without emitting (it came from the object)."""
        for k, btn in self._font_buttons.items():
            btn.setChecked(k == key)
        self._size = size
        self._value.set_label(str(size))

    def _pick_font(self, key: str) -> None:
        self.set_state(key, self._size)
        self.font_chosen.emit(key)

    def _step(self, direction: int) -> None:
        if direction > 0:
            bigger = [s for s in TEXT_SIZES if s > self._size]
            size = bigger[0] if bigger else TEXT_SIZES[-1]
        else:
            smaller = [s for s in TEXT_SIZES if s < self._size]
            size = smaller[-1] if smaller else TEXT_SIZES[0]
        self._size = size
        self._value.set_label(str(size))
        self.size_chosen.emit(size)

    # -- placement -----------------------------------------------------------------

    def dock_to(self, toolbar: QWidget) -> None:
        """Sit just above the main toolbar (below it if there's no room),
        right-aligned with it, and always fully on screen."""
        editor = self.parentWidget()
        self.adjustSize()
        size = self.sizeHint()
        tb = toolbar.geometry()
        above = tb.top() - size.height() - 6
        y = above if above >= 4 else tb.bottom() + 6
        x = max(4, min(tb.right() - size.width(), editor.width() - size.width() - 4))
        self.setGeometry(QRect(x, y, size.width(), size.height()))

    def appear(self) -> None:
        if self.isVisible():
            return
        end = self.geometry()
        self.show()
        self.raise_()
        # Slides in from the toolbar's side rather than popping into place.
        self._slide.stop()
        self._slide.setStartValue(end.translated(0, 10))
        self._slide.setEndValue(end)
        self._slide.start()
