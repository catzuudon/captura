"""Compact floating toolbar: icon-only tools, inline color swatches.

Styled to match the Captura site — dark glass surface, blue accent, rounded
controls, and a quick-color row. Every control animates: icons lift on hover
and spring back after a press, the active-tool highlight slides between tools,
and the size control opens a wedge slider that grows thin to thick.
"""
from __future__ import annotations

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QConicalGradient,
    QIcon,
    QPainter,
    QPen,
    QPolygonF,
    QScreen,
)
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QColorDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app import theme
from app.paths import ASSETS_DIR as _ASSETS

_STROKE_MIN, _STROKE_MAX, _STROKE_DEFAULT = 1, 16, 4
_SWATCH_COLORS = theme.QUICK_COLORS
_ACCENT_TINT = f"rgba({theme.ACCENT_RGB[0]}, {theme.ACCENT_RGB[1]}, {theme.ACCENT_RGB[2]}, 0.22)"

_STYLE = f"""
QWidget#toolbar {{
    background: {theme.SURFACE_RAISED};
    border: 1px solid {theme.BORDER};
    border-radius: 13px;
}}
QToolButton {{ border: none; background: transparent; }}
QWidget#pill {{
    background: {_ACCENT_TINT};
    border: 1px solid {theme.ACCENT};
    border-radius: 9px;
}}
QFrame[frameShape="5"] {{ color: rgba(255, 255, 255, 0.10); margin: 4px 2px; }}
QToolTip {{
    background: {theme.SURFACE}; color: {theme.TEXT};
    border: 1px solid {theme.BORDER}; padding: 4px 7px; border-radius: 6px;
}}
"""

_POPOVER_STYLE = f"""
QWidget#sizePopover {{
    background: {theme.SURFACE_RAISED};
    border: 1px solid {theme.BORDER};
    border-radius: 12px;
}}
QLabel {{ color: {theme.TEXT_MUTED}; font-weight: 600; background: transparent; }}
"""

_TOOLS = ["select", "pen", "line", "arrow", "rect", "ellipse", "text", "highlighter"]


def _animation(parent: QObject, ms: int, curve: QEasingCurve.Type, slot) -> QVariantAnimation:
    anim = QVariantAnimation(parent)
    anim.setDuration(ms)
    anim.setEasingCurve(curve)
    anim.valueChanged.connect(slot)
    return anim


def _run(anim: QVariantAnimation, start: float, end: float) -> None:
    anim.stop()
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.start()


class _AnimButton(QToolButton):
    """Tool button with motion: lifts and grows a touch on hover, squeezes on
    press and springs back on release. The checked highlight is the toolbar's
    sliding pill, so the button itself never paints a checked background."""

    _HOVER_BG = True

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(QSize(32, 32))
        self.setIconSize(QSize(18, 18))
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._hover = 0.0
        self._scale = 1.0
        self._hover_anim = _animation(self, 140, QEasingCurve.Type.OutCubic, self._set_hover)
        self._press_anim = _animation(self, 80, QEasingCurve.Type.OutCubic, self._set_scale)

    def _set_hover(self, v) -> None:
        self._hover = float(v)
        self.update()

    def _set_scale(self, v) -> None:
        self._scale = float(v)
        self.update()

    def enterEvent(self, event) -> None:
        _run(self._hover_anim, self._hover, 1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        _run(self._hover_anim, self._hover, 0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        self._press_anim.setDuration(80)
        self._press_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        _run(self._press_anim, self._scale, 0.86)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._press_anim.setDuration(320)
        self._press_anim.setEasingCurve(QEasingCurve.Type.OutBack)
        _run(self._press_anim, self._scale, 1.0)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self._HOVER_BG and self._hover > 0.01 and not self.isChecked():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, round(18 * self._hover)))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
        c = QPointF(self.rect().center()) + QPointF(0.5, 0.5 - 1.0 * self._hover)
        s = self._scale * (1.0 + 0.08 * self._hover)
        p.translate(c)
        p.scale(s, s)
        self._paint_content(p)
        p.end()

    def _paint_content(self, p: QPainter) -> None:
        """Paint centred on (0, 0)."""
        on = self.isChecked()
        state = QIcon.State.On if on else QIcon.State.Off
        pm = self.icon().pixmap(self.iconSize(), self.devicePixelRatioF(), QIcon.Mode.Normal, state)
        p.setOpacity(1.0 if on else 0.8 + 0.2 * self._hover)
        w, h = self.iconSize().width(), self.iconSize().height()
        p.drawPixmap(QRectF(-w / 2, -h / 2, w, h), pm, QRectF(pm.rect()))


class _Swatch(_AnimButton):
    """Round colour chip. Selecting it grows an outer ring in with a short ease."""

    _HOVER_BG = False

    def __init__(self, parent: QWidget, color: QColor | None, custom: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("swatch")
        self.setFixedSize(QSize(28, 28))
        self._color = color
        self._custom = custom
        self._t = 0.0  # 0 = idle, 1 = selected
        self._anim = _animation(self, 180, QEasingCurve.Type.OutBack, self._on_anim)

    def _on_anim(self, value) -> None:
        self._t = float(value)
        self.update()

    def set_selected(self, selected: bool, animate: bool = True) -> None:
        target = 1.0 if selected else 0.0
        if target == self._t and self._anim.state() != QVariantAnimation.State.Running:
            return
        if not animate:
            self._anim.stop()
            self._t = target
            self.update()
            return
        _run(self._anim, self._t, target)

    def set_color(self, color: QColor) -> None:
        self._color = color
        self.update()

    def _paint_content(self, p: QPainter) -> None:
        # The chip shrinks slightly while selected so the ring has room.
        r = 8.0 - 1.0 * min(self._t, 1.0)
        p.setPen(Qt.PenStyle.NoPen)
        if self._custom:
            wheel = QConicalGradient(0, 0, 90)
            for i, hue in enumerate((0, 60, 120, 180, 240, 300, 360)):
                wheel.setColorAt(i / 6, QColor.fromHsv(hue % 360, 200, 255))
            p.setBrush(wheel)
            p.drawEllipse(QPointF(0, 0), r, r)
            # Hollow centre = "pick any colour", clearly not a preset chip.
            p.setBrush(QColor(theme.SURFACE_RAISED))
            p.drawEllipse(QPointF(0, 0), 3, 3)
        else:
            p.setBrush(self._color)
            p.drawEllipse(QPointF(0, 0), r, r)
        ring = self._color
        if self._t > 0.01 and ring is not None:
            # White ring on a dark gap reads on every swatch; dark on white.
            rr = r + 2.0 + 2.5 * self._t
            pen = QPen(QColor("#ffffff") if ring.lightnessF() < 0.85 else QColor("#3a3a3e"))
            pen.setWidthF(1.8)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setOpacity(min(1.0, self._t))
            p.drawEllipse(QPointF(0, 0), rr, rr)


class _SizeButton(_AnimButton):
    """Live size indicator: the dot is drawn at the current stroke size inside
    a dashed ring that hints it can be adjusted."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.value = _STROKE_DEFAULT

    def _paint_content(self, p: QPainter) -> None:
        t = (self.value - _STROKE_MIN) / (_STROKE_MAX - _STROKE_MIN)
        k = 18 / 24  # the icon is drawn on a 24-unit grid, shown at 18 px
        p.setOpacity(1.0 if self.isChecked() else 0.8 + 0.2 * self._hover)
        ring = QPen(QColor(255, 255, 255, 150))
        ring.setWidthF(1.3)
        ring.setDashPattern([1.7, 2.0])
        p.setPen(ring)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(0, 0), 9.2 * k, 9.2 * k)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255))
        r = (2.0 + 5.5 * t) * k
        p.drawEllipse(QPointF(0, 0), r, r)


class _WedgeSlider(QWidget):
    """Vertical slider shaped like a wedge: thin at the bottom, thick at the
    top. The knob grows with the value, so the size you get is the size you see."""

    valueChanged = pyqtSignal(int)
    _PAD = 12  # room for the biggest knob at either end

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(QSize(30, 136))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._value = _STROKE_DEFAULT

    def value(self) -> int:
        return self._value

    def setValue(self, value: int) -> None:
        value = max(_STROKE_MIN, min(_STROKE_MAX, int(value)))
        if value != self._value:
            self._value = value
            self.update()
            self.valueChanged.emit(value)

    def _t(self) -> float:
        return (self._value - _STROKE_MIN) / (_STROKE_MAX - _STROKE_MIN)

    def _y_for(self, t: float) -> float:
        top, bottom = self._PAD, self.height() - self._PAD
        return bottom - t * (bottom - top)

    def _wedge(self, t_end: float) -> QPolygonF:
        cx = self.width() / 2
        half = lambda t: 0.8 + 5.2 * t  # noqa: E731 - half width along the wedge
        y0, y1 = self._y_for(0.0), self._y_for(t_end)
        return QPolygonF([
            QPointF(cx - half(0), y0), QPointF(cx - half(t_end), y1),
            QPointF(cx + half(t_end), y1), QPointF(cx + half(0), y0),
        ])

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawPolygon(self._wedge(1.0))
        t = self._t()
        p.setBrush(QColor(theme.ACCENT))
        p.drawPolygon(self._wedge(t))
        knob = QPointF(self.width() / 2, self._y_for(t))
        r = (8 + 14 * t) / 2
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawEllipse(knob + QPointF(0, 1), r + 0.5, r + 0.5)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(knob, r, r)
        p.end()

    def _set_from_y(self, y: float) -> None:
        top, bottom = self._PAD, self.height() - self._PAD
        t = (bottom - y) / max(1, bottom - top)
        t = max(0.0, min(1.0, t))
        self.setValue(round(_STROKE_MIN + t * (_STROKE_MAX - _STROKE_MIN)))

    def mousePressEvent(self, event) -> None:
        self._set_from_y(event.position().y())

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._set_from_y(event.position().y())

    def wheelEvent(self, event) -> None:
        self.setValue(self._value + (1 if event.angleDelta().y() > 0 else -1))
        event.accept()


class _SizePopover(QWidget):
    """Floating panel with the current size and the wedge slider. A child of
    the editor (like the toolbar) so it can never be buried behind it."""

    def __init__(self, editor: QWidget, anchor: QWidget) -> None:
        super().__init__(editor)
        self.setObjectName("sizePopover")
        self.setStyleSheet(_POPOVER_STYLE)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._anchor = anchor
        col = QVBoxLayout(self)
        col.setContentsMargins(8, 8, 8, 10)
        col.setSpacing(4)
        self.label = QLabel(str(_STROKE_DEFAULT), self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.slider = _WedgeSlider(self)
        self.slider.valueChanged.connect(lambda v: self.label.setText(str(v)))
        col.addWidget(self.label)
        col.addWidget(self.slider, 0, Qt.AlignmentFlag.AlignHCenter)
        self._fade = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._fade)
        self._grow = QPropertyAnimation(self, b"geometry", self)
        self._grow.setDuration(220)
        self._grow.setEasingCurve(QEasingCurve.Type.OutBack)
        self._fade_anim = QPropertyAnimation(self._fade, b"opacity", self)
        self._fade_anim.setDuration(140)
        self.hide()

    def toggle(self, toolbar: QWidget) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.open(toolbar)

    def open(self, toolbar: QWidget) -> None:
        editor = self.parentWidget()
        self.adjustSize()
        size = self.sizeHint()
        center = self._anchor.mapTo(editor, self._anchor.rect().center())
        x = center.x() - size.width() // 2
        x = max(4, min(x, editor.width() - size.width() - 4))
        above = toolbar.geometry().top() - size.height() - 8
        below = above < 4
        y = toolbar.geometry().bottom() + 8 if below else above
        end = QRect(x, y, size.width(), size.height())
        # Grow out of the toolbar: start small and squashed toward the button.
        start = QRect(end)
        start.setHeight(max(1, size.height() // 3))
        if not below:
            start.moveBottom(end.bottom())
        self.setGeometry(start)
        self.show()
        self.raise_()
        self._grow.stop()
        self._grow.setStartValue(start)
        self._grow.setEndValue(end)
        self._grow.start()
        self._fade_anim.stop()
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.start()
        QApplication.instance().installEventFilter(self)

    def hideEvent(self, event) -> None:
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        super().hideEvent(event)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress:
            pos = event.globalPosition().toPoint()
            inside = self.rect().contains(self.mapFromGlobal(pos))
            on_anchor = self._anchor.rect().contains(self._anchor.mapFromGlobal(pos))
            if not inside and not on_anchor:
                self.hide()  # click elsewhere closes it (and still goes through)
        elif kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self.hide()
            return True  # first Esc closes the popover, not the editor
        return False


class Toolbar(QWidget):
    """Single horizontal row: tools · colors · size · undo/redo · actions."""

    tool_selected = pyqtSignal(str)  # one of _TOOLS
    color_changed = pyqtSignal(QColor)
    width_changed = pyqtSignal(int)
    undo_requested = pyqtSignal()
    redo_requested = pyqtSignal()
    ocr_requested = pyqtSignal()
    copy_requested = pyqtSignal()
    save_requested = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, parent: QWidget) -> None:
        # Plain child widget INSIDE the fullscreen editor — not a separate
        # window. Separate windows kept getting buried whenever macOS raised
        # the fullscreen editor (Qt's window parenting is only transient on
        # macOS, no real z-order pinning). A child widget paints above the
        # viewport unconditionally and shares the editor's keyboard focus.
        super().__init__(parent)
        self.setObjectName("toolbar")
        self.setStyleSheet(_STYLE)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._color = QColor(theme.DEFAULT_COLOR)
        self._swatches: list[_Swatch] = []

        # The active-tool highlight: one pill that slides under the buttons.
        self._pill = QWidget(self)
        self._pill.setObjectName("pill")
        self._pill.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._pill.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._pill_anim = QPropertyAnimation(self._pill, b"geometry", self)
        self._pill_anim.setDuration(280)
        self._pill_anim.setEasingCurve(QEasingCurve.Type.OutBack)

        row = QHBoxLayout(self)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(3)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for name in _TOOLS:
            btn = self._button(f"tool-{name}.svg", name.capitalize(), checkable=True)
            active = _ASSETS / f"tool-{name}-active.svg"
            if active.exists():
                icon = btn.icon()
                icon.addFile(str(active), QSize(), QIcon.Mode.Normal, QIcon.State.On)
                btn.setIcon(icon)
            btn.toggled.connect(lambda on, n=name, b=btn: on and self._on_tool(n, b))
            self._group.addButton(btn)
            row.addWidget(btn)
            if name == "select":
                btn.setChecked(True)

        row.addWidget(self._separator())
        for hexcolor in _SWATCH_COLORS:
            color = QColor(hexcolor)
            sw = _Swatch(self, color)
            sw.setToolTip(hexcolor)
            sw.clicked.connect(lambda _, c=color: self._set_color(c))
            self._swatches.append(sw)
            row.addWidget(sw)
        self._custom_btn = _Swatch(self, None, custom=True)
        self._custom_btn.setToolTip("Custom color…")
        self._custom_btn.clicked.connect(self._pick_custom)
        row.addWidget(self._custom_btn)

        row.addWidget(self._separator())
        self._size_btn = _SizeButton(self)
        self._size_btn.setToolTip(f"Size: {_STROKE_DEFAULT}")
        row.addWidget(self._size_btn)
        self._size_popover = _SizePopover(parent, self._size_btn)
        self._size_popover.slider.valueChanged.connect(self._on_width)
        self._size_btn.clicked.connect(lambda: self._size_popover.toggle(self))

        row.addWidget(self._separator())
        for icon, tip, signal in (
            ("tool-undo.svg", "Undo (Ctrl+Z)", self.undo_requested),
            ("tool-redo.svg", "Redo (Ctrl+Y)", self.redo_requested),
        ):
            btn = self._button(icon, tip)
            btn.clicked.connect(signal.emit)
            row.addWidget(btn)

        row.addWidget(self._separator())
        for icon, tip, signal in (
            ("tool-ocr.svg", "Extract text", self.ocr_requested),
            ("tool-copy.svg", "Copy (Enter)", self.copy_requested),
            ("tool-save.svg", "Save", self.save_requested),
            ("tool-close.svg", "Close (Esc)", self.close_requested),
        ):
            btn = self._button(icon, tip)
            btn.clicked.connect(signal.emit)
            row.addWidget(btn)

        self._pill.lower()
        self._refresh_swatches()

    def _button(self, icon: str | None, tooltip: str, checkable: bool = False) -> _AnimButton:
        btn = _AnimButton(self)
        if icon:
            btn.setIcon(QIcon(str(_ASSETS / icon)))
        btn.setToolTip(tooltip)
        btn.setCheckable(checkable)
        return btn

    def _separator(self) -> QFrame:
        line = QFrame(self)
        line.setFrameShape(QFrame.Shape.VLine)
        return line

    # -- active-tool pill ------------------------------------------------------

    def _on_tool(self, name: str, btn: QToolButton) -> None:
        self._move_pill(btn, animate=self.isVisible())
        self.tool_selected.emit(name)

    def _move_pill(self, btn: QToolButton | None = None, animate: bool = True) -> None:
        btn = btn or self._group.checkedButton()
        if btn is None:
            return
        target = btn.geometry()
        if not animate or self._pill.geometry().isEmpty():
            self._pill_anim.stop()
            self._pill.setGeometry(target)
            return
        self._pill_anim.stop()
        self._pill_anim.setStartValue(self._pill.geometry())
        self._pill_anim.setEndValue(target)
        self._pill_anim.start()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._move_pill(animate=False)  # layout settled: snap under the tool

    def hideEvent(self, event) -> None:
        self._size_popover.hide()
        super().hideEvent(event)

    # -- colors and size -------------------------------------------------------

    def _refresh_swatches(self, animate: bool = False) -> None:
        matched = False
        for sw in self._swatches:
            on = sw._color.rgb() == self._color.rgb()
            matched = matched or on
            sw.set_selected(on, animate)
        # A colour from the picker that isn't a preset lights the custom chip.
        self._custom_btn.set_color(self._color)
        self._custom_btn.set_selected(not matched, animate)

    def _pick_custom(self) -> None:
        self._size_popover.hide()
        color = QColorDialog.getColor(self._color, self.parentWidget())
        if color.isValid():
            self._set_color(color)

    def _set_color(self, color: QColor) -> None:
        self._color = color
        self._refresh_swatches(animate=True)
        self.color_changed.emit(color)

    def sync_style(self, color: QColor | None, width: int | None) -> None:
        """Show the colour / size of the selected object without emitting
        changes (they came from the object, not from the user)."""
        if color is not None and color.rgb() != self._color.rgb():
            self._color = QColor(color)
            self._refresh_swatches(animate=True)
        if width is not None and width != self._size_btn.value:
            slider = self._size_popover.slider
            slider.blockSignals(True)
            slider.setValue(width)
            slider.blockSignals(False)
            self._size_popover.label.setText(str(width))
            self._size_btn.value = width
            self._size_btn.setToolTip(f"Size: {width}")
            self._size_btn.update()

    def _on_width(self, value: int) -> None:
        self._size_btn.value = value
        self._size_btn.setToolTip(f"Size: {value}")
        self._size_btn.update()
        self.width_changed.emit(value)

    def dock_to(self, selection: QRect, screen: QScreen) -> None:
        """Place the toolbar near the selection, always fully visible.

        ``selection`` is in editor-local (== screen-local) coordinates. Prefer
        just below the selection, then just above; otherwise (a full-screen
        capture leaves no room) tuck it inside near the bottom. The final
        position is clamped to the screen's *available* area, so it can never
        land off-screen or behind the menu bar / Dock."""
        self._size_popover.hide()
        self.adjustSize()
        size = self.sizeHint()
        avail = screen.availableGeometry().translated(-screen.geometry().topLeft())
        gap = 10
        below = selection.bottom() + gap
        above = selection.top() - gap - size.height()
        if below + size.height() <= avail.bottom():
            y = below
        elif above >= avail.top():
            y = above
        else:
            y = avail.bottom() - size.height() - gap  # inside, above the Dock
        x = selection.right() - size.width()
        x = max(avail.left() + 4, min(x, avail.right() - size.width() - 4))
        y = max(avail.top() + 4, min(y, avail.bottom() - size.height() - 4))
        self.move(x, y)
        self.resize(size)
        self.raise_()
