"""Neumorphic Blitztext desktop widget with transient secondary controls."""
from __future__ import annotations

import math
import time
from typing import Optional

from PyQt6.QtCore import (QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation,
                          QRectF, QSize, Qt, QTimer, pyqtProperty, pyqtSlot)
from PyQt6.QtGui import (QBrush, QCloseEvent, QColor, QConicalGradient,
                         QEnterEvent, QFontMetrics, QIcon, QKeySequence, QLinearGradient,
                         QMouseEvent, QPainter, QPainterPath, QPen, QShortcut,
                         QRadialGradient)
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFrame,
                             QHBoxLayout, QLabel,
                             QLayout, QListView, QPushButton, QSizePolicy, QStyle, QStyleOptionButton,
                             QVBoxLayout, QWidget)

from app import theme
from app.i18n import t
from app.llm_service import LLM_WORKFLOWS, WorkflowType
from app.writing_presets import WRITING_PRESET_KEYS

_WORKFLOW_ORDER = [
    WorkflowType.TRANSCRIPTION,
    WorkflowType.LOCAL,
    WorkflowType.TEXT_IMPROVER,
    WorkflowType.DAMPF_ABLASSEN,
    WorkflowType.EMOJI_TEXT,
]

# RecordButton geometry, relative to the widget center. Face and microphone
# artwork keep their design coordinates and are scaled to _FACE_DIAMETER.
_ART_DIAMETER = 98
_FACE_DIAMETER = 92
_ART_SCALE = _FACE_DIAMETER / _ART_DIAMETER
_RING_DIAMETER = 104
_RING_PEN = 4
_WAVE_BARS = 5
_WAVE_PITCH = 6
_WAVE_WIDTH = 3.0
_WAVE_CLEARANCE = 59  # first bar sits just outside the processing ring
_WAVE_MAX_HEIGHT = 28

# Microphone capsule in design coordinates. The official logo bolt is cut out
# of it, so the dark face shows through as part of the microphone.
_MIC_CAPSULE = QRectF(-11, -31, 22, 49)


def _mic_body_path() -> QPainterPath:
    body = QPainterPath()
    body.addRoundedRect(_MIC_CAPSULE, 11, 11)
    return body.subtracted(theme.brand_bolt_path(_MIC_CAPSULE))


_MIC_BODY = _mic_body_path()

# Main window: a single frameless surface holds header, microphone, status and
# tools. The window margins only reserve the measured reach of its shadow.
_SHADOW_MARGINS = (10, 6, 10, 14)  # left, top, right, bottom
# Quick choices only; the full list stays in the settings dialog.
_PROVIDER_ORDER = ("openai", "openrouter")  # "custom" is added while it is active
_MODEL_ORDER = ("tiny", "base", "small", "medium", "large-v3-turbo")
# Leave room for three touch targets, the count badge and the collection switch.
_PANEL_MIN_WIDTH = 240
_PANEL_PADDING = (10, 4, 10, 4)
_TOOL_GAP = 4


class RecordButton(QPushButton):
    """Gold microphone button with recording waves and a processing ring."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._mode = "IDLE"
        self._phase = 0.0
        self.level_source = None
        self._level = 0.0
        self._trail = [0.0] * _WAVE_BARS
        self._pressed = False
        self._lift = 0.0
        self._accent = 0.0
        self._motion_visible = True
        self._hover_animation = QPropertyAnimation(self, b"lift", self)
        self._status_animation = QPropertyAnimation(self, b"accent", self)
        # One slow breath on return to rest, no periodic work while idle.
        self._breath = QPropertyAnimation(self, b"accent", self)
        self._breath.setDuration(3000)
        self._breath.setKeyValues([(0.0, 0.0), (0.5, 1.0), (1.0, 0.0)])
        self._breath.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.setObjectName("recordButton")
        self.setFixedSize(theme.RECORD_BUTTON_WIDTH, theme.RECORD_BUTTON_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self._anim = QTimer(self)
        self._anim.setInterval(40)
        self._anim.timeout.connect(self._tick)

    @property
    def mode(self) -> str:
        return self._mode

    @pyqtProperty(float)
    def lift(self):
        return self._lift

    @lift.setter
    def lift(self, value):
        self._lift = value
        self.update()

    @pyqtProperty(float)
    def accent(self):
        return self._accent

    @accent.setter
    def accent(self, value):
        self._accent = value
        self.update()

    def _transition(self, animation, value, duration):
        animation.stop()
        if not self._motion_visible or not self.isVisible() or theme.reduced_motion():
            self.setProperty(bytes(animation.propertyName()).decode(), value)
            return
        animation.setStartValue(self.property(bytes(animation.propertyName()).decode()))
        animation.setEndValue(value)
        animation.setDuration(duration)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.start()

    def sync_motion(self, visible):
        self._motion_visible = visible
        if not visible or theme.reduced_motion():
            self._hover_animation.stop()
            self._status_animation.stop()
            self._breath.stop()
            self._lift = self._accent = 0.0
            self._anim.stop()
        elif self._mode != "IDLE" and self.isVisible():
            if not self._anim.isActive():
                self._anim.start()
        else:
            self._anim.stop()
        self.update()

    def set_mode(self, mode: str) -> None:
        previous = self._mode
        self._mode = mode if mode in ("IDLE", "RECORDING", "PROCESSING") else "IDLE"
        if previous != self._mode:
            self._phase = self._level = 0.0
            self._trail = [0.0] * _WAVE_BARS
            self._breath.stop()
            self._status_animation.stop()
            if mode == "IDLE":
                self.breathe()
            else:
                self.accent = 1.0
                self._transition(self._status_animation, 0.0, 240 if mode == "RECORDING" else 150)
        self.sync_motion(self._motion_visible)

    def breathe(self):
        if self._mode == "IDLE" and self._motion_visible and self.isVisible() and not theme.reduced_motion():
            self._breath.start()

    def _tick(self) -> None:
        if self._mode == "RECORDING":
            sample = self.level_source() if self.level_source else 0.0
            target = sample if isinstance(sample, (float, int)) else 0.0
            self._level += (target - self._level) * (0.62 if target > self._level else 0.20)
            self._trail = [self._level, *self._trail[:-1]]
            self._phase = (self._phase + 0.0125) % 1.0
        else:
            self._phase = (self._phase + 0.03) % 1.0
        self.update()

    def _center(self) -> QPointF:
        return QPointF(self.width() / 2, self.height() / 2)

    def hitButton(self, pos: QPoint) -> bool:  # noqa: N802
        """Only the round microphone toggles; the wave areas are decoration."""
        center = self._center()
        return math.hypot(pos.x() - center.x(), pos.y() - center.y()) <= _RING_DIAMETER / 2

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802
        self._transition(self._hover_animation, 1.0, 90)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._pressed = False
        self._transition(self._hover_animation, 0.0, 90)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._pressed = event.button() == Qt.MouseButton.LeftButton and self.hitButton(event.position().toPoint())
        if self._pressed:
            self._hover_animation.stop()
            self.lift = -1.0
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._pressed = False
        self._transition(self._hover_animation, float(self.underMouse()), 110)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.isAutoRepeat():
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # PyQt6 only accepts QPointF here; a TypeError in paintEvent aborts the app.
        center = self._center()
        # Keep the halo inside the available height and diffuse it into the sides.
        painter.save()
        painter.translate(center)
        painter.scale(1.58, 1)
        halo = QRadialGradient(QPointF(), self.height() / 2)
        intensity = 56 + round(30 * self.accent + 24 * self.lift + 28 * self._level)
        for stop, alpha in ((0, 0), (.54, intensity), (.72, intensity // 2), (.9, intensity // 10), (1, 0)):
            halo.setColorAt(stop, QColor(255, 190, 65, alpha))
        painter.setBrush(QBrush(halo))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(), self.height() / 2, self.height() / 2)
        painter.restore()
        if self._mode == "RECORDING":
            self._draw_waves(painter, center)

        radius = _FACE_DIAMETER / 2
        circle = QRectF(center.x() - radius, center.y() - radius, _FACE_DIAMETER, _FACE_DIAMETER)
        shadow_offset = 4 + min(0, self.lift) * 3
        painter.setPen(QPen(QColor(4, 5, 6, 140), 4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(circle.translated(2, shadow_offset))
        rim = QLinearGradient(circle.topLeft(), circle.bottomRight())
        for stop, color in ((0, "#ffefb6"), (.35, "#d0a45b"), (.65, "#705027"), (1, "#f9d782")):
            rim.setColorAt(stop, QColor(color))
        rim_width = 2 + self.accent if self._mode == "IDLE" else 2
        painter.setPen(QPen(QBrush(rim), rim_width))
        face = QRadialGradient(center.x() - 13 * _ART_SCALE, center.y() - 25 * _ART_SCALE,
                               83 * _ART_SCALE)
        light = round(14 * max(0, self.lift) + 10 * self.accent)
        for stop, color in ((0, "#434345"), (.35, "#313135"), (.72, "#1c1e22"), (1, "#121418")):
            face.setColorAt(stop, QColor(color).lighter(100 + light))
        painter.setBrush(QBrush(face))
        painter.drawEllipse(circle)
        edge = QLinearGradient(circle.topLeft(), circle.bottomLeft())
        edge.setColorAt(0, QColor(255, 239, 191, 114))
        edge.setColorAt(.55, QColor(252, 219, 148, 14))
        edge.setColorAt(1, QColor(0, 0, 0, 90))
        painter.setPen(QPen(QBrush(edge), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(circle.adjusted(3, 3, -3, -3))

        if self._mode == "RECORDING":
            breath = 0.5 + 0.5 * math.sin(self._phase * math.tau)
            glow = min(1.0, self._level + 0.12 * breath + 0.3 * self.accent)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(246, 202, 105, round(75 + 180 * glow)), 1.4 + 2.4 * glow))
            ring = _RING_DIAMETER / 2 - 1 + glow
            painter.drawEllipse(center, ring, ring)
        if self._mode == "PROCESSING":
            progress = QConicalGradient(center, -90 - self._phase * 360)
            progress.setColorAt(0, QColor("#ffe6a1"))
            progress.setColorAt(.70, QColor("#b28b43"))
            progress.setColorAt(.71, QColor(178, 139, 67, 20))
            progress.setColorAt(1, QColor(178, 139, 67, 20))
            painter.setPen(QPen(QBrush(progress), _RING_PEN, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ring_radius = _RING_DIAMETER / 2
            painter.drawArc(QRectF(center.x() - ring_radius, center.y() - ring_radius,
                                   _RING_DIAMETER, _RING_DIAMETER), 0, 360 * 16)
        self._draw_mic(painter, center)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.BLITZ_300), 2))
            painter.drawEllipse(circle.adjusted(-3, -3, 3, 3))

    def _draw_waves(self, painter: QPainter, center: QPointF) -> None:
        """Mirrored gold level bars rippling outward beside the microphone."""
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(_WAVE_BARS):
            offset = _WAVE_CLEARANCE + index * _WAVE_PITCH
            envelope = 1.0 - index / _WAVE_BARS
            swing = 0.5 + 0.5 * math.sin(self._phase * math.tau - index * 0.85)
            rest = 5 + 5 * swing * envelope
            height = rest + self._trail[index] * (_WAVE_MAX_HEIGHT - rest) * (0.45 + 0.55 * envelope)
            painter.setBrush(QColor(240, 199, 105, 235 - index * 18))
            for x in (center.x() - offset, center.x() + offset):
                painter.drawRoundedRect(
                    QRectF(x - _WAVE_WIDTH / 2, center.y() - height / 2, _WAVE_WIDTH, height),
                    _WAVE_WIDTH / 2, _WAVE_WIDTH / 2,
                )
        painter.restore()

    def _draw_mic(self, painter: QPainter, center: QPointF) -> None:
        painter.save()
        painter.translate(center)
        painter.scale(_ART_SCALE, _ART_SCALE)
        gold = QLinearGradient(-12, -30, 16, 41)
        for stop, color in ((0, "#fff1ba"), (.28, "#f2d68d"), (.53, "#a98240"),
                            (.76, "#f7dc91"), (1, "#8d6934")):
            gold.setColorAt(stop, QColor(color))
        brush = QBrush(gold)
        painter.setPen(QPen(QColor("#fce8ae"), 1.1))
        painter.setBrush(brush)
        painter.drawPath(_MIC_BODY)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(brush, 5.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(-20, -8, 40, 40), 180 * 16, 180 * 16)
        painter.drawLine(0, 31, 0, 41)
        painter.drawLine(-12, 41, 12, 41)
        painter.restore()


class PanelButton(QPushButton):
    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)


class HistoryButton(PanelButton):
    """Overlay the count without letting text metrics resize the toolbar."""

    count = 0

    def badge_geometry(self):
        font = self.font()
        font.setPixelSize(9)
        font.setBold(True)
        label = str(self.count) if self.count <= 999 else "999+"
        width = max(15, QFontMetrics(font).horizontalAdvance(label) + 4)
        return QRectF(self.width() - width - 3, 3, width, 15), font, label

    def paintEvent(self, event):  # noqa: N802
        if not self.count:
            return super().paintEvent(event)
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.icon = QIcon()
        painter = QPainter(self)
        self.style().drawControl(QStyle.ControlElement.CE_PushButton, option, painter, self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        badge, font, label = self.badge_geometry()
        size = min(theme.TOOL_ICON_SIZE, int(badge.left()) - 2)
        self.icon().paint(painter, 3, (self.height() - size) // 2 + 1, size, size)
        painter.setFont(font)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.BLITZ_400))
        painter.drawRoundedRect(badge, 7.5, 7.5)
        painter.setPen(QColor(theme.APP_SURFACE_SUNK))
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, label)


class ModeButton(PanelButton):
    """Single-line selection with room reserved for both icons."""

    def __init__(self, parent):
        super().__init__(parent)
        self.arrow = QIcon(str(theme.ASSETS_DIR / "chevron-down.svg"))

    def value_rect(self):
        return self.rect().adjusted(31, 0, -25, 0)

    def display_text(self):
        metrics = self.fontMetrics()
        width = self.value_rect().width()
        value = self.text()
        if metrics.horizontalAdvance(value) > width:
            # Keep the entire model identifier when the extra brand name will not fit.
            value = value.replace("Whisper ", "", 1)
        return metrics.elidedText(value, Qt.TextElideMode.ElideMiddle, width)

    def paintEvent(self, event):  # noqa: N802
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.text = ""
        option.icon = QIcon()
        painter = QPainter(self)
        self.style().drawControl(QStyle.ControlElement.CE_PushButton, option, painter, self)
        self.icon().paint(painter, 8, (self.height() - 17) // 2, 17, 17)
        painter.setPen(QColor(theme.APP_TEXT))
        painter.drawText(self.value_rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self.display_text())
        self.arrow.paint(painter, self.width() - 21, (self.height() - 14) // 2, 14, 14)


class DictationSwitch(QCheckBox):
    """Keep native checkbox semantics and show state by position and colour."""

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        on = self.isChecked()
        painter.setBrush(QColor(theme.APP_SURFACE_SUNK if on else theme.APP_TEXT))
        painter.drawEllipse(QPointF(20 if on else 10, self.height() / 2), 5, 5)


class DictationPopup(QFrame):
    def __init__(self, owner: "MainWindow") -> None:
        super().__init__(owner, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("dictationPopup")
        self.setFixedWidth(248)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            event.accept()
            return
        super().keyPressEvent(event)


class MainWindow(QWidget):
    """One frameless surface with header, microphone, status and tools.

    Secondary options stay in a transient popup and never enlarge the surface.
    """

    def __init__(self, controller, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self.setAcceptDrops(True)
        self._state = "IDLE"
        self._rec_start: Optional[float] = None
        self._last_ai_workflow = WorkflowType.TEXT_IMPROVER
        self._preferred_workflow = WorkflowType.LOCAL
        self.setWindowTitle(t("app.name"))
        # The panel draws its own title and window controls.
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("mainWidgetWindow")
        self.setStyleSheet(self._qss())
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._update_timer_label)
        self._setup_ui()
        self._inactive = False
        self._exposed = True
        self.update_state("IDLE", None, None)
        self._refresh_mode_summary()

    @staticmethod
    def _qss() -> str:
        return theme.MAIN_WINDOW_QSS

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(*_SHADOW_MARGINS)
        root.setSpacing(0)
        # Size the native window from its visible surface instead of a fixed guess.
        root.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self._main_panel = QFrame(self)
        self._main_panel.setObjectName("mainPanel")
        theme.soft_shadow(self._main_panel, 14, 4, 150)
        panel = QVBoxLayout(self._main_panel)
        panel.setContentsMargins(*_PANEL_PADDING)
        panel.setSpacing(0)
        self._main_panel.setMinimumWidth(_PANEL_MIN_WIDTH)

        header = QHBoxLayout()
        header.setSpacing(0)
        self._title_label = QLabel(self.windowTitle(), self._main_panel)
        self._title_label.setObjectName("panelTitle")
        self.windowTitleChanged.connect(self._title_label.setText)
        header.addWidget(self._title_label)
        header.addStretch(1)
        status = QHBoxLayout()
        status.setSpacing(4)
        status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._rec_indicator = QLabel("●")
        status.addWidget(self._rec_indicator)
        self._status_label = QLabel(t("mainwindow.status.ready"))
        self._status_label.setObjectName("statusLabel")
        status.addWidget(self._status_label)
        self._timer_label = QLabel("00:00")
        self._timer_label.setObjectName("timerLabel")
        status.addWidget(self._timer_label)
        header.addLayout(status)
        header.addStretch(1)
        # Rarely needed: a small header control instead of a full toolbar slot.
        self._btn_settings = self._window_button(
            "settings", t("mainwindow.tooltip.settings"),
            self._controller.show_settings_dialog,
        )
        header.addWidget(self._btn_settings)
        self._btn_minimize = self._window_button(
            "minimize", t("mainwindow.tooltip.minimize"), self.showMinimized
        )
        header.addWidget(self._btn_minimize)
        self._btn_close = self._window_button(
            "close", t("mainwindow.tooltip.close"), self.close
        )
        self._btn_close.setProperty("role", "close")
        header.addWidget(self._btn_close)
        panel.addLayout(header)

        self._btn_toggle = RecordButton(self._main_panel)
        self._btn_toggle.clicked.connect(self._on_toggle_clicked)
        recorder = getattr(self._controller, "audio_recorder", None)
        self._btn_toggle.level_source = getattr(recorder, "input_level", None)
        panel.addWidget(self._btn_toggle, 0, Qt.AlignmentFlag.AlignHCenter)
        panel.addSpacing(4)
        controls = QVBoxLayout()
        controls.setSpacing(4)
        panel.addLayout(controls)
        switch = QHBoxLayout()
        switch.setSpacing(0)
        self._seg_local = self._segment_button(t("mainwindow.mode.switch.local"), "left")
        self._seg_ai = self._segment_button(t("mainwindow.mode.switch.ai"), "right")
        self._seg_local.setToolTip(t("mainwindow.mode.switch.local.tip"))
        self._seg_ai.setToolTip(t("mainwindow.mode.switch.ai.tip"))
        # Each segment is a tab stop. The workflow owns the checked states.
        for button in (self._seg_local, self._seg_ai):
            switch.addWidget(button)
        self._seg_local.setChecked(True)
        self._seg_local.clicked.connect(lambda _c=False: self._set_ai_mode(False))
        self._seg_ai.clicked.connect(lambda _c=False: self._set_ai_mode(True))
        controls.addLayout(switch)
        # The state line is a button: it opens the details for the chosen side.
        self._mode_label = ModeButton(self._main_panel)
        self._mode_label.setObjectName("modeLabel")
        self._btn_options = self._mode_label
        self._mode_label.setFixedHeight(theme.TOOL_BUTTON_SIZE)
        self._mode_label.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._mode_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mode_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._mode_label.clicked.connect(self._show_options_popup)
        controls.addWidget(self._mode_label)
        self._action_combo = QComboBox(self._main_panel)
        self._action_combo.setObjectName("actionMenu")
        self._action_combo.setToolTip(t("mainwindow.tooltip.workflow"))
        self._action_combo.setAccessibleName(t("mainwindow.tooltip.workflow"))
        for workflow in _WORKFLOW_ORDER:
            if workflow in LLM_WORKFLOWS:
                name = t(f"mainwindow.mode.{workflow.value}")
                self._action_combo.addItem(name, userData=workflow)
        self._action_combo.currentIndexChanged.connect(self._on_action_changed)
        self._preset_combo = QComboBox(self._main_panel)
        self._preset_combo.setObjectName("actionMenu")
        self._preset_combo.setToolTip(t("mainwindow.tooltip.preset"))
        self._preset_combo.setAccessibleName(t("mainwindow.tooltip.preset"))
        for key in WRITING_PRESET_KEYS:
            name = t("preset.shorten.name") if key == "shorten" else t(f"mainwindow.style.{key}")
            self._preset_combo.addItem(name, userData=key)
            self._preset_combo.setItemData(self._preset_combo.count() - 1, t(f"preset.{key}.name"),
                                           Qt.ItemDataRole.ToolTipRole)
        # Editing the instruction is a command, distinct from applying the saved preset.
        self._preset_combo.addItem(t("compose.custom.edit"))
        self._preset_index = self._preset_combo.currentIndex()
        self._preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        menus = QHBoxLayout()
        menus.setSpacing(6)
        for menu in (self._action_combo, self._preset_combo):
            menu.setView(QListView(menu))
            menu.view().setMinimumHeight(menu.count() * 24 + 10)
            menu.view().setMinimumWidth(menu.view().sizeHintForColumn(0) + 32)
            menu.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            menus.addWidget(menu, 1)
        controls.addLayout(menus)
        self._btn_discard = PanelButton(t("mainwindow.button.discard"), self._main_panel)
        self._btn_discard.setObjectName("discardButton")
        self._btn_discard.setStyleSheet(
            f"""
            QPushButton#discardButton {{
                background: {theme.APP_SURFACE}; color: {theme.STATE_ERROR};
                border: 1px solid {theme.APP_LINE}; border-radius: 5px;
                padding: 0 3px; font-size: 11px; min-height: 30px; max-height: 30px;
            }}
            QPushButton#discardButton:hover {{
                background: {theme.APP_SURFACE_HOVER}; border-color: {theme.STATE_ERROR};
            }}
            QPushButton#discardButton:focus {{ border-color: {theme.BLITZ_300}; }}
            QPushButton#discardButton:pressed {{ background: {theme.APP_SURFACE_SUNK}; }}
            """
        )
        self._btn_discard.setMinimumWidth(78)
        self._btn_discard.setEnabled(False)
        self._btn_discard.hide()
        self._btn_discard.clicked.connect(self._on_discard_clicked)
        discard_container = QWidget(self._main_panel)
        discard_container.setObjectName("discardContainer")
        discard_container.setFixedWidth(86)
        discard_row = QHBoxLayout(discard_container)
        discard_row.setContentsMargins(0, 0, 0, 0)
        self._btn_dictation = DictationSwitch(t("mainwindow.button.dictation"), discard_container)
        self._btn_dictation.setObjectName("dictationToggle")
        self._btn_dictation.setToolTip(t("mainwindow.tooltip.dictation"))
        self._btn_dictation.setAccessibleName(self._btn_dictation.toolTip())
        self._btn_dictation.clicked.connect(self._on_dictation_clicked)
        discard_row.addWidget(self._btn_dictation)
        discard_row.addWidget(self._btn_discard)
        tools = QHBoxLayout()
        tools.setSpacing(_TOOL_GAP)
        self._btn_edit_text = self._toolbar_button(
            "edit", t("mainwindow.tooltip.edit_text"), self._controller.show_compose_window,
        )
        self._btn_edit_text.setAccessibleName(t("mainwindow.button.edit_text"))
        self._btn_edit_text.setShortcut(QKeySequence("Ctrl+E"))
        self._btn_history = self._toolbar_button(
            "history", t("mainwindow.button.history").format(count=0), self._controller.show_history_panel,
            button_type=HistoryButton,
        )
        self._btn_tts = self._toolbar_button(
            "speaker", t("mainwindow.tooltip.tts"), self._controller.show_tts_window
        )
        tools.addWidget(self._btn_edit_text, 3)
        tools.addWidget(self._btn_history, 4)
        tools.addWidget(self._btn_tts, 3)
        tools.addWidget(discard_container)
        controls.addLayout(tools)
        self._hint = QFrame(self._main_panel)
        self._hint.setObjectName("hintCard")
        hint_layout = QHBoxLayout(self._hint)
        hint_layout.setContentsMargins(6, 2, 6, 2)
        hint_layout.setSpacing(4)
        hint = QLabel(t("mainwindow.hint"))
        hint_layout.addWidget(hint, 1)
        self._understood = PanelButton(t("mainwindow.understood"))
        self._understood.setObjectName("promptButton")
        self._understood.clicked.connect(self._hint.hide)
        hint_layout.addWidget(self._understood)
        controls.addWidget(self._hint)
        self._hint.hide()
        root.addWidget(self._main_panel)
        self._setup_options_popup()
        self._setup_result(discard_container)
        order = (self._btn_toggle, self._seg_local, self._seg_ai, self._mode_label,
                 self._action_combo, self._preset_combo, self._btn_edit_text, self._btn_history,
                 self._btn_tts, self._btn_dictation, self._btn_discard,
                 self._btn_settings, self._btn_minimize, self._btn_close)
        for first, second in zip(order, order[1:]):
            self.setTabOrder(first, second)
        self._btn_toggle.setFocus()

    def show_upgrade_hint(self, config):
        if (not config.ui_upgrade_hint_seen and self.isVisible() and self._state == "IDLE"
                and not self._seg_ai.isChecked()):
            self._hint.show()
            config.mark_ui_upgrade_hint_seen()

    def _setup_result(self, discard_container):
        self._result_entry = None
        self._result_controls = (self._seg_local, self._seg_ai, self._mode_label, self._action_combo,
                                 self._preset_combo, discard_container,
                                 self._btn_edit_text, self._btn_history, self._btn_tts)
        self._result_card = QFrame(self._main_panel)
        self._result_card.setObjectName("resultCard")
        self._result_card.hide()
        layout = QVBoxLayout(self._result_card)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(3)
        head = QHBoxLayout()
        self._copy_result = PanelButton(t("result.copied"))
        self._copy_result.setObjectName("copyResult")
        self._copy_result.setIcon(theme.create_ui_icon("check", theme.STATE_IDLE, 14))
        self._copy_result.setToolTip(t("result.copy_again"))
        self._copy_result.clicked.connect(self._recopy_result)
        head.addWidget(self._copy_result)
        head.addStretch()
        close = self._window_button("close", t("button.dismiss"), self.dismiss_result)
        head.addWidget(close)
        layout.addLayout(head)
        self._preview = QLabel()
        self._preview.setTextFormat(Qt.TextFormat.PlainText)
        self._preview.setWordWrap(False)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        layout.addWidget(self._preview, 1)
        actions = QHBoxLayout()
        actions.setSpacing(6)
        self._result_history = PanelButton(t("result.history"))
        self._result_history.clicked.connect(self._open_result_history)
        self._result_rewrite = PanelButton(t("history.rewrite"))
        self._result_rewrite.clicked.connect(self._rewrite_result)
        actions.addWidget(self._result_history)
        actions.addWidget(self._result_rewrite)
        layout.addLayout(actions)
        self._result_timer = QTimer(self)
        self._result_timer.setSingleShot(True)
        self._result_timer.timeout.connect(self.dismiss_result)
        shortcut = QShortcut(QKeySequence("Ctrl+E"), self._result_card)
        shortcut.activated.connect(self._controller.show_compose_window)

    def show_result(self, entry, can_rewrite, in_editor=False):
        if not self.isVisible() or self.isMinimized() or self._state != "IDLE":
            return
        self.dismiss_result()
        self.hide_options_popup()
        self._result_entry = entry
        self._copy_result.setText(t("result.editor" if in_editor else "result.copied"))
        self.refresh_result(can_rewrite)
        # Keep the microphone and the window geometry stable. Hidden controls
        # reserve their space but cannot receive keyboard or pointer input.
        self.layout().activate()
        self._main_panel.layout().activate()
        rect = self._seg_local.geometry().united(self._btn_tts.geometry())
        rect.setRight(self._mode_label.geometry().right())
        self._result_card.setGeometry(rect)
        self._replaced = [w for w in self._result_controls if not w.isHidden()]
        for widget in self._replaced:
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            widget.setSizePolicy(policy)
            widget.hide()
        self._result_card.show()
        self._result_card.raise_()
        self._result_card.layout().activate()
        words = entry.text.strip()[:256].split() or [""]
        metrics = self._preview.fontMetrics()
        width = self._preview.width() - 3
        lines = []
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if metrics.horizontalAdvance(candidate) <= width:
                line = candidate
            elif not lines and line:
                lines.append(line)
                line = word
            else:
                break
        else:
            if len(entry.text) <= 256:
                lines.append(line)
                line = ""
        if line or not lines:
            lines.append(metrics.elidedText((line or words[0]) + "…", Qt.TextElideMode.ElideRight, width))
        self._preview.setText("\n".join(lines))
        self._result_timer.start(2700)

    def refresh_result(self, enabled):
        self._result_rewrite.setEnabled(enabled)
        self._result_rewrite.setToolTip("" if enabled else t("result.unavailable"))

    @property
    def result_entry(self):
        return self._result_entry

    def dismiss_result(self):
        if self._result_entry is None:
            return
        self._result_timer.stop()
        self._result_entry = None
        self._preview.clear()
        if self.focusWidget() and self._result_card.isAncestorOf(self.focusWidget()):
            self._btn_toggle.setFocus()
        self._result_card.hide()
        for widget in self._replaced:
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(False)
            widget.setSizePolicy(policy)
            widget.show()

    def _recopy_result(self):
        if self._result_entry is not None:
            QApplication.clipboard().setText(self._result_entry.text)
            self._copy_result.setText(t("result.copied"))

    def _open_result_history(self):
        self.dismiss_result()
        self._controller.show_history_panel()

    def _rewrite_result(self):
        entry = self._result_entry
        self.dismiss_result()
        if entry is not None:
            self._controller.rewrite_result(entry)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Escape and self._result_entry is not None:
            self.dismiss_result()
            return
        super().keyPressEvent(event)

    def _toolbar_button(self, icon_name, tooltip, callback, button_type=PanelButton) -> QPushButton:
        button = button_type(self._main_panel)
        button.setObjectName("toolbarButton")
        button.setIcon(theme.create_ui_icon(icon_name, theme.BLITZ_300, theme.TOOL_ICON_SIZE))
        button.setIconSize(QSize(theme.TOOL_ICON_SIZE, theme.TOOL_ICON_SIZE))
        button.setFixedHeight(theme.TOOL_BUTTON_SIZE)
        button.setMinimumWidth(theme.TOOL_BUTTON_SIZE)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.clicked.connect(callback)
        return button

    def _window_button(self, icon_name: str, tooltip: str, callback) -> QPushButton:
        button = PanelButton(self._main_panel)
        button.setObjectName("windowControl")
        button.setIcon(theme.create_ui_icon(icon_name, theme.APP_TEXT_DIM, 14))
        button.setIconSize(QSize(14, 14))
        button.setFixedSize(theme.WINDOW_BUTTON_SIZE, theme.WINDOW_BUTTON_SIZE)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.clicked.connect(lambda _checked=False: callback())
        return button

    def _setup_options_popup(self) -> None:
        self._options_popup = DictationPopup(self)
        outer = QVBoxLayout(self._options_popup)
        outer.setContentsMargins(16, 16, 16, 20)
        self._popup_surface = QFrame(self._options_popup)
        self._popup_surface.setObjectName("popupSurface")
        theme.soft_shadow(self._popup_surface, 30, 8, 185)
        outer.addWidget(self._popup_surface)
        popup = QVBoxLayout(self._popup_surface)
        popup.setContentsMargins(12, 12, 12, 12)
        popup.setSpacing(8)
        self._popup_title = QLabel("", self._popup_surface)
        self._popup_title.setObjectName("popupTitle")
        popup.addWidget(self._popup_title)
        # The master list keeps every workflow; the user only sees the two sides of the
        # switch and, on the AI side, the action list below.
        self._workflow_combo = QComboBox(self._popup_surface)
        self._workflow_combo.setObjectName("popupCombo")
        self._workflow_combo.setAccessibleName(t("mainwindow.tooltip.workflow"))
        for workflow in _WORKFLOW_ORDER:
            self._workflow_combo.addItem(t(f"workflow.{workflow.value}.name"), userData=workflow)
        self._workflow_combo.setCurrentIndex(self._workflow_combo.findData(WorkflowType.LOCAL))
        self._workflow_combo.currentIndexChanged.connect(self._on_workflow_changed)
        self._workflow_combo.hide()
        self._provider_combo = QComboBox(self._popup_surface)
        self._provider_combo.setObjectName("popupCombo")
        self._provider_combo.setToolTip(t("mainwindow.tooltip.provider"))
        self._provider_combo.setAccessibleName(t("mainwindow.tooltip.provider"))
        for provider in _PROVIDER_ORDER:
            self._provider_combo.addItem(t(f"mainwindow.provider.{provider}"), userData=provider)
        self._provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        self._caption_provider = self._caption("provider")
        popup.addWidget(self._caption_provider)
        # Keep the selection model for controller updates; expose direct choices.
        self._provider_combo.hide()
        self._providers = QButtonGroup(self)
        choices = QHBoxLayout()
        choices.setSpacing(0)
        for index, side in enumerate(("left", "right")):
            button = self._segment_button(self._provider_combo.itemText(index), side)
            self._providers.addButton(button, index)
            choices.addWidget(button)
        self._providers.idClicked.connect(self._provider_combo.setCurrentIndex)
        popup.addLayout(choices)
        self._model_combo = QComboBox(self._popup_surface)
        self._model_combo.setObjectName("popupCombo")
        self._model_combo.setToolTip(t("mainwindow.tooltip.model"))
        self._model_combo.setAccessibleName(t("mainwindow.tooltip.model"))
        for model in _MODEL_ORDER:
            self._add_model_item(model)
        self._model_combo.currentIndexChanged.connect(self._on_model_changed)
        self._caption_model = self._caption("model")
        self._caption_model.setToolTip(self._model_combo.toolTip())
        popup.addWidget(self._caption_model)
        popup.addWidget(self._model_combo)
        self._btn_done = PanelButton(t("mainwindow.button.done"), self._popup_surface)
        self._btn_done.setObjectName("doneButton")
        self._btn_done.clicked.connect(self._options_popup.hide)
        popup.addWidget(self._btn_done)
        self._sync_mode_widgets()
        self._options_popup.adjustSize()
        self._options_popup.hide()

    def _place_options_popup(self) -> None:
        """Open adjacent to the selection, keeping the popup on its screen."""
        button = self._mode_label
        anchor = button.mapToGlobal(QPoint(button.width() // 2, button.height()))
        self._options_popup.adjustSize()
        width, height = self._options_popup.width(), self._options_popup.height()
        position = QPoint(anchor.x() - width // 2, anchor.y() + 2)
        screen = QApplication.screenAt(anchor) or QApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry().adjusted(4, 4, -4, -4)
            if anchor.y() - button.height() - height - 2 >= area.top() or position.y() + height > area.bottom():
                position.setY(anchor.y() - button.height() - height - 2)
            position.setX(max(area.left(), min(position.x(), area.right() - width)))
            position.setY(max(area.top(), min(position.y(), area.bottom() - height)))
        self._options_popup.move(position)

    def _show_options_popup(self) -> None:
        self._place_options_popup()
        self._options_popup.show()
        self._options_popup.raise_()
        target = self._providers.checkedButton()
        if not target or not target.isVisible():
            target = self._model_combo
        (target if target.isEnabled() else self._btn_done).setFocus(Qt.FocusReason.PopupFocusReason)

    def _selected_workflow(self) -> WorkflowType:
        workflow = self._workflow_combo.currentData()
        return workflow if isinstance(workflow, WorkflowType) else WorkflowType.LOCAL

    @pyqtSlot()
    def _on_workflow_changed(self) -> None:
        self._preferred_workflow = self._selected_workflow()
        self._sync_mode_widgets()

    def _segment_button(self, text: str, side: str) -> QPushButton:
        button = PanelButton(text, self._main_panel)
        button.setObjectName("segButton")
        button.setProperty("side", side)
        button.setCheckable(True)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        return button

    def _set_ai_mode(self, ai: bool) -> None:
        """The switch picks a workflow; AI remembers the last AI action."""
        if ai and self._selected_workflow() in LLM_WORKFLOWS:
            self._sync_mode_widgets()
            return  # Keep the exact active AI action (e.g. EMOJI_TEXT).
        workflow = self._last_ai_workflow if ai else WorkflowType.LOCAL
        index = self._workflow_combo.findData(workflow)
        if index >= 0:
            self._workflow_combo.setCurrentIndex(index)
        self._sync_mode_widgets()

    @pyqtSlot()
    def _on_action_changed(self) -> None:
        workflow = self._action_combo.currentData()
        index = self._workflow_combo.findData(workflow)
        if index >= 0 and workflow != self._selected_workflow():
            self._workflow_combo.setCurrentIndex(index)

    def _sync_mode_widgets(self) -> None:
        """Make the switch, the popup fields and the state line agree with the workflow."""
        if not hasattr(self, "_btn_done") or not hasattr(self, "_seg_ai"):
            return
        workflow = self._selected_workflow()
        ai = workflow in LLM_WORKFLOWS
        improver = workflow == WorkflowType.TEXT_IMPROVER
        if ai:
            self._last_ai_workflow = workflow
        self._seg_ai.setChecked(ai)
        self._seg_local.setChecked(not ai and not self._cloud_audio())
        self._action_combo.blockSignals(True)
        index = self._action_combo.findData(workflow)
        if index >= 0:
            self._action_combo.setCurrentIndex(index)
        self._action_combo.blockSignals(False)
        # Fields that do not apply disappear instead of being greyed out.
        for widget in (self._action_combo, self._caption_provider, *self._providers.buttons()):
            widget.setVisible(ai)
        self._preset_combo.setVisible(improver)
        if ai:
            self._hint.hide()
        self._refresh_mode_summary()
        if self._options_popup.isVisible():
            self._place_options_popup()  # grew or shrank: keep the bottom edge anchored
        else:
            self._options_popup.adjustSize()

    def _cloud_audio(self) -> str:
        workflow = self._selected_workflow()
        if workflow == WorkflowType.LOCAL or (workflow == WorkflowType.TRANSCRIPTION and self._state == "IDLE"):
            return ""
        config = getattr(self._controller, "config", None)
        return {"openrouter": "OpenRouter", "openai-cloud": "OpenAI"}.get(getattr(config, "backend", ""), "")

    def _refresh_mode_summary(self) -> None:
        """One line under the status: what the next recording will do."""
        if not hasattr(self, "_mode_label") or not hasattr(self, "_model_combo"):
            return
        workflow = self._selected_workflow()
        model = self._model_combo.currentData() or ""
        if workflow in LLM_WORKFLOWS:
            parts = [t("mainwindow.mode.cloud"), self._provider_combo.currentText()]
            self._providers.setExclusive(False)
            for button in self._providers.buttons():
                button.setChecked(self._providers.id(button) == self._provider_combo.currentIndex())
            self._providers.setExclusive(True)
        else:
            parts = [t("mainwindow.mode.switch.local"), f"Whisper {model}".strip()]
        ai = workflow in LLM_WORKFLOWS
        caption = t("mainwindow.pick_both" if ai else "mainwindow.pick_model")
        cloud = self._cloud_audio()
        if cloud:
            audio = t("mainwindow.cloud_audio").format(provider=cloud)
            caption = f"{caption} · {audio}" if ai else caption
            parts = [t("mainwindow.cloud_text").format(provider=self._provider_combo.currentText()) if ai else audio]
        self._caption_model.setText(t("mainwindow.local_model" if cloud else "mainwindow.caption.model"))
        self._popup_title.setText(audio if cloud else t("mainwindow.mode.switch.ai" if ai else "mainwindow.mode.switch.local"))
        self._mode_label.setText(" · ".join(p for p in parts if p))
        route = "cloud" if ai or cloud else "local"
        self._mode_label.setIcon(theme.create_ui_icon(route, theme.BLITZ_300, 17))
        tip = t("mainwindow.tooltip.more" if ai else "mainwindow.local_tip")
        description = f"{caption} · {self._mode_label.text()} · {tip}"
        self._mode_label.setToolTip(f"{caption} · {self._mode_label.text()}\n{tip}")
        self._mode_label.setAccessibleName(description)

    def _caption(self, key: str) -> QLabel:
        label = QLabel(t(f"mainwindow.caption.{key}"), self._popup_surface)
        label.setObjectName("popupCaption")
        return label

    def _add_model_item(self, model: str) -> None:
        self._model_combo.addItem(t("mainwindow.model.item").format(model=model), userData=model)

    @pyqtSlot()
    def _on_provider_changed(self) -> None:
        self._refresh_mode_summary()
        provider = self._provider_combo.currentData()
        if provider:
            self._controller.main_window_provider_changed(provider)

    @pyqtSlot()
    def _on_model_changed(self) -> None:
        self._refresh_mode_summary()
        model = self._model_combo.currentData()
        if model:
            self._controller.main_window_model_changed(model)

    def hide_options_popup(self) -> None:
        self._options_popup.hide()

    def set_llm_provider(self, provider: str) -> None:
        """Show the active provider without notifying the controller."""
        self._provider_combo.blockSignals(True)
        # A listed entry outside the quick choices (custom) is only valid while active.
        for index in reversed(range(self._provider_combo.count())):
            data = self._provider_combo.itemData(index)
            if data not in _PROVIDER_ORDER and data != provider:
                self._provider_combo.removeItem(index)
        if self._provider_combo.findData(provider) < 0:
            self._provider_combo.addItem(t(f"mainwindow.provider.{provider}"), userData=provider)
        self._provider_combo.blockSignals(False)
        self._select_silently(self._provider_combo, provider)

    def set_model(self, model: str) -> None:
        """Show the active Whisper model, adding it if it is not a quick choice."""
        if self._model_combo.findData(model) < 0:
            self._model_combo.blockSignals(True)
            self._add_model_item(model)
            self._model_combo.blockSignals(False)
        self._select_silently(self._model_combo, model)

    def _select_silently(self, combo: QComboBox, data: str) -> None:
        index = combo.findData(data)
        if index >= 0:
            combo.blockSignals(True)
            combo.setCurrentIndex(index)
            combo.blockSignals(False)
            self._refresh_mode_summary()

    @pyqtSlot()
    def _on_preset_changed(self) -> None:
        key = self._preset_combo.currentData()
        if self._preset_combo.currentIndex() < 0:
            return
        if key is None:
            self._preset_combo.blockSignals(True)
            self._preset_combo.setCurrentIndex(self._preset_index)
            self._preset_combo.blockSignals(False)
            self._controller.show_custom_prompt()
            return
        self._preset_index = self._preset_combo.currentIndex()
        self._controller.main_window_preset_changed(key)

    @pyqtSlot()
    def _on_toggle_clicked(self) -> None:
        self._controller.gui_toggle_recording(self._selected_workflow())

    @pyqtSlot()
    def _on_discard_clicked(self) -> None:
        self._options_popup.hide()
        self._controller.gui_discard()

    @pyqtSlot()
    def _on_dictation_clicked(self) -> None:
        self._controller.set_dictation_mode(self._btn_dictation.isChecked())
        self._options_popup.hide()

    def update_state(self, state: str, workflow: Optional[WorkflowType], error: Optional[str]) -> None:
        self.dismiss_result()
        self._state = state
        if state != "IDLE":
            self._hint.hide()
        recording = state == "RECORDING"
        busy = state in ("TRANSCRIBING", "LLM_REWRITING")
        self._btn_toggle.setText(t("mainwindow.stop" if recording else "mainwindow.start"))
        self._btn_toggle.setEnabled(state in ("IDLE", "RECORDING"))
        self._btn_toggle.set_mode("RECORDING" if recording else "PROCESSING" if busy else "IDLE")
        self._btn_discard.setEnabled(recording)
        # Hide first: showing both even briefly widens the fixed-size layout.
        if recording:
            self._btn_dictation.hide()
            self._btn_discard.show()
        else:
            self._btn_discard.hide()
            self._btn_dictation.show()
        for control in (
            self._workflow_combo, self._action_combo,
            self._provider_combo, self._model_combo, self._preset_combo,
            self._seg_local, self._seg_ai, *self._providers.buttons(),
        ):
            control.setEnabled(state == "IDLE")
        if error:
            self._set_status(t("mainwindow.status.recording" if recording else "mainwindow.retry"), theme.STATE_ERROR)
        elif recording:
            self._set_status(t("mainwindow.status.recording"), theme.STATE_RECORDING)
        elif state == "TRANSCRIBING":
            self._set_status(t("mainwindow.status.transcribing"), theme.STATE_PROCESSING)
        elif state == "LLM_REWRITING":
            self._set_status(t("mainwindow.status.processing"), theme.STATE_PROCESSING)
        else:
            self._set_status(t("mainwindow.status.ready"), theme.STATE_IDLE)
        self._btn_toggle.setAccessibleName(self._status_label.text() if busy else self._btn_toggle.text())
        self._title_label.setVisible(state == "IDLE" and not error)
        self._timer_label.setVisible(not busy and (not error or recording))
        if recording:
            if self._rec_start is None:
                self._rec_start = time.monotonic()
                self._sync_visibility()
        else:
            self._timer.stop()
            self._rec_start = None
            self._timer_label.setText("00:00")
        if state == "IDLE" and workflow is None:
            self._select_workflow(self._preferred_workflow)
        elif workflow is not None:
            self._select_workflow(workflow)

    def _select_workflow(self, workflow: WorkflowType) -> None:
        for index in range(self._workflow_combo.count()):
            if self._workflow_combo.itemData(index) == workflow:
                self._workflow_combo.blockSignals(True)
                self._workflow_combo.setCurrentIndex(index)
                self._workflow_combo.blockSignals(False)
                self._sync_mode_widgets()
                return

    def _set_status(self, text: str, color: str) -> None:
        self._status_label.setText(text)
        self._rec_indicator.setText("!" if color == theme.STATE_ERROR else "●")
        self._rec_indicator.setStyleSheet(f"color: {color}; font-size: 11px;")

    def set_history_count(self, count: int) -> None:
        label = t("mainwindow.button.history").format(count=count)
        self._btn_history.count = count
        self._btn_history.update()
        self._btn_history.setToolTip(label)
        self._btn_history.setAccessibleName(label)

    def set_dictation_checked(self, checked: bool) -> None:
        self._btn_dictation.blockSignals(True)
        self._btn_dictation.setChecked(checked)
        self._btn_dictation.blockSignals(False)

    def set_preset(self, key: str) -> None:
        self._preset_combo.blockSignals(True)
        for index in range(self._preset_combo.count()):
            if self._preset_combo.itemData(index) == key:
                self._preset_combo.setCurrentIndex(index)
                self._preset_index = index
                break
        self._preset_combo.blockSignals(False)

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        handle = self.windowHandle()
        if handle:
            handle.installEventFilter(self)
        self._sync_visibility()
        self._btn_toggle.breathe()

    def hideEvent(self, event):  # noqa: N802
        self.dismiss_result()
        self._hint.hide()
        self._btn_toggle.sync_motion(False)
        self._timer.stop()
        super().hideEvent(event)

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == QEvent.Type.Expose:
            self._exposed = obj.isExposed()
            self._sync_visibility()
        return super().eventFilter(obj, event)

    def changeEvent(self, event):  # noqa: N802
        super().changeEvent(event)
        if hasattr(self, "_inactive") and event.type() == QEvent.Type.ActivationChange:
            self._inactive = not self.isActiveWindow()
            self._sync_visibility()

    def _sync_visibility(self):
        # Some compositors do not signal occlusion. Pause background decoration too.
        visible = self.isVisible() and not self.isMinimized() and self._exposed and not self._inactive
        self._btn_toggle.sync_motion(visible)
        if visible and self._rec_start is not None:
            self._update_timer_label()
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def _update_timer_label(self) -> None:
        if self._rec_start is not None:
            elapsed = int(time.monotonic() - self._rec_start)
            self._timer_label.setText(f"{elapsed // 60:02d}:{elapsed % 60:02d}")

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        """Move the frameless window from any non-interactive part of the panel."""
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.windowHandle()
            # The compositor performs the move; required on Wayland.
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
        super().mousePressEvent(event)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()

    def dropEvent(self, event) -> None:  # noqa: N802
        from app.import_dialog import ImportDialog

        urls = event.mimeData().urls()
        if any(url.isLocalFile() for url in urls):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self._hint.hide()
            self.dismiss_result()
            self.hide_options_popup()
            ImportDialog(urls, self._controller, self).show()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self._options_popup.hide()
        event.ignore()
        self.hide()
