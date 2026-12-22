"""Central dark-neumorphic design system for the native Blitztext UI."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

# --- Token-Konstanten (aus dem Design-System) -----------------------------
BLITZ_500 = "#d6b260"
BLITZ_400 = "#e6c878"
BLITZ_300 = "#f4dda0"

APP_WINDOW = "#1b1d20"
APP_SURFACE = "#24272b"
APP_SURFACE_RAISED = "#2c3035"
APP_SURFACE_HOVER = "#353a40"
APP_SURFACE_SUNK = "#17191c"
APP_SURFACE_DISABLED = "#202327"
APP_LINE = "#3b4047"
APP_LINE_SOFT = "rgba(255, 255, 255, 0.07)"
APP_LINE_STRONG = "rgba(255, 255, 255, 0.14)"

APP_TEXT = "#f2f1ed"
APP_TEXT_DIM = "#bab8b1"
APP_TEXT_FAINT = "#adb0b3"

STATE_IDLE = "#86c99a"
STATE_RECORDING = BLITZ_400
STATE_PROCESSING = BLITZ_300
STATE_ERROR = "#ff9b9b"
STATE_WARNING = "#e7bd70"

# Record button: round microphone plus room for the recording waves beside it.
RECORD_BUTTON_WIDTH = 200
RECORD_BUTTON_HEIGHT = 110
TOOL_BUTTON_SIZE = 36
TOOL_ICON_SIZE = 24
WINDOW_BUTTON_SIZE = 22

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

# Official Blitztext mark, also used by the project website.
BRAND_MARK_SVG = ASSETS_DIR / "logo-mark-dark.svg"
_BRAND_BOLT_FILL = "#e0a90f"
# Same geometry as the asset; only used if the asset cannot be read.
_BRAND_CAPSULE_FALLBACK = (16.0, 6.0, 16.0, 26.0)
_BRAND_BOLT_FALLBACK = "M26 11l-6 9h4l-2 7 6-9.5h-4z"


CARD_FACE = f"""qlineargradient(x1:0, y1:0, x2:0.25, y2:1,
    stop:0 {APP_SURFACE_RAISED}, stop:0.65 {APP_SURFACE}, stop:1 #212429)"""
CARD_EDGE = "rgba(255, 255, 255, 0.18)"


def soft_shadow(widget, blur=12, y=3, alpha=95):
    from PyQt6.QtWidgets import QGraphicsDropShadowEffect

    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, y)
    effect.setColor(QColor(5, 6, 8, alpha))
    widget.setGraphicsEffect(effect)


APP_QSS = f"""
* {{
    color: {APP_TEXT};
    font-size: 12px;
    placeholder-text-color: {APP_TEXT_FAINT};
    selection-background-color: {BLITZ_500};
    selection-color: #19150d;
}}

QWidget, QDialog {{
    background-color: {APP_WINDOW};
}}

QLabel {{
    background: transparent;
}}
QDialog#appDialog, QWidget#appWindow {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #22252a, stop:1 {APP_WINDOW});
}}
QLabel[role="group"] {{ font-size: 13px; font-weight: 600; }}
QLabel[role="secondary"] {{ color: {APP_TEXT_DIM}; }}
QLabel[role="muted"] {{ color: {APP_TEXT_FAINT}; }}
QLabel[role="title"] {{ font-size: 16px; font-weight: 650; }}
QLabel[status="success"] {{ color: {STATE_IDLE}; }}
QLabel[status="warning"] {{ color: {STATE_WARNING}; }}
QLabel[status="error"] {{ color: {STATE_ERROR}; }}

QFrame#dialogSurface, QFrame#sectionSurface, QFrame#historyEntry {{
    background: {CARD_FACE};
    border: 1px solid {APP_LINE_SOFT};
    border-top-color: {CARD_EDGE};
    border-radius: 14px;
}}
QFrame#historyEntry {{
    border-radius: 11px;
    margin: 2px;
}}
QFrame#historyEntry[highlighted="true"] {{
    background: #373123;
    border-color: rgba(214, 178, 96, 0.50);
}}

QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {APP_SURFACE_RAISED}, stop:1 {APP_SURFACE});
    border: 1px solid {APP_LINE_SOFT};
    border-radius: 9px;
    padding: 7px 12px;
    color: {APP_TEXT};
    min-height: 18px;
}}
QPushButton:hover {{
    background: {APP_SURFACE_HOVER};
    border-color: {APP_LINE_STRONG};
}}
QPushButton#primaryAction {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {BLITZ_300}, stop:0.48 {BLITZ_500}, stop:1 #a57c35);
    color: #1b160c;
    font-weight: 700;
    border-color: rgba(255, 236, 177, 0.64);
}}
QPushButton#primaryAction:disabled {{
    background: {APP_SURFACE_DISABLED};
    color: {APP_TEXT_FAINT};
    border-color: {APP_LINE_SOFT};
}}
QPushButton:pressed {{
    background: {APP_SURFACE_SUNK};
    border-color: rgba(214, 178, 96, 0.28);
}}
QPushButton:focus {{
    border-color: rgba(230, 200, 120, 0.78);
    outline: none;
}}
QPushButton:disabled {{
    color: {APP_TEXT_FAINT};
    background: {APP_SURFACE_DISABLED};
    border-color: rgba(255, 255, 255, 0.04);
}}
QPushButton:checked {{
    background: #3b3424;
    border-color: rgba(214, 178, 96, 0.48);
    color: {BLITZ_300};
}}
QPushButton#whisperModel {{ padding: 2px 4px; min-height: 24px; }}
QPushButton#whisperModel:checked {{ background: {BLITZ_400}; color: #1b1608; }}
QPushButton#whisperModel:focus {{ border: 2px solid {BLITZ_300}; }}
QPushButton#whisperModel:checked:focus {{ border-color: #1b1608; }}
QPushButton#iconButton, QPushButton#toolbarButton {{ padding: 0; min-height: 0; }}
QPushButton#recordButton {{
    background: transparent;
    border: none;
    padding: 0;
    min-width: {RECORD_BUTTON_WIDTH}px;
    max-width: {RECORD_BUTTON_WIDTH}px;
    min-height: {RECORD_BUTTON_HEIGHT}px;
    max-height: {RECORD_BUTTON_HEIGHT}px;
}}
QPushButton#iconButton {{ border-radius: 8px; min-height: 26px; }}
QPushButton[danger="true"] {{ color: {STATE_ERROR}; }}
QPushButton[success="true"] {{ color: {STATE_IDLE}; }}

QComboBox, QLineEdit, QSpinBox, QPlainTextEdit, QTextEdit, QListWidget {{
    background: {APP_SURFACE_SUNK};
    border: 1px solid {APP_LINE_SOFT};
    border-radius: 9px;
    padding: 7px 9px;
}}
QComboBox:hover, QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover,
QListWidget:hover {{
    border-color: {APP_LINE_STRONG};
}}
QComboBox:focus, QLineEdit:focus, QSpinBox:focus,
QPlainTextEdit:focus, QTextEdit:focus, QListWidget:focus {{
    border-color: rgba(230, 200, 120, 0.70);
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox::down-arrow {{
    image: url({(ASSETS_DIR / "chevron-down.svg").as_posix()});
    width: 12px;
    height: 12px;
}}
QComboBox QAbstractItemView {{
    background: {APP_SURFACE};
    border: 1px solid {APP_LINE_STRONG};
    border-radius: 10px;
    padding: 4px;
    selection-background-color: #453b27;
    selection-color: {BLITZ_300};
    outline: none;
}}

QTabWidget::pane {{
    background: {APP_SURFACE};
    border: 1px solid {APP_LINE_SOFT};
    border-radius: 12px;
    top: -1px;
}}
QTabBar::tab {{
    background: {APP_SURFACE_SUNK};
    color: {APP_TEXT_DIM};
    padding: 8px 14px;
    border: 1px solid {APP_LINE_SOFT};
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    background: {APP_SURFACE};
    color: {BLITZ_300};
    border-bottom: 2px solid {BLITZ_500};
}}
QTabBar::tab:hover:!selected {{
    color: {APP_TEXT};
    background: {APP_SURFACE_RAISED};
}}

QCheckBox {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 2px;
    spacing: 8px;
}}
QCheckBox:focus {{
    border-color: rgba(230, 200, 120, 0.70);
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    background: {APP_SURFACE_SUNK};
    border: 1px solid {APP_LINE_STRONG};
    border-radius: 5px;
}}
QCheckBox::indicator:checked {{
    background: {BLITZ_500};
    border-color: {BLITZ_300};
}}

QToolTip {{
    background: {APP_SURFACE_RAISED};
    color: {APP_TEXT};
    border: 1px solid {APP_LINE_STRONG};
    border-radius: 7px;
    padding: 5px 8px;
}}

QMenu {{
    background: {APP_SURFACE};
    border: 1px solid {APP_LINE_STRONG};
    border-radius: 11px;
    padding: 7px;
}}
QMenu::item {{
    background: transparent;
    border-radius: 7px;
    padding: 7px 26px 7px 12px;
}}
QMenu::item:selected {{
    background: {APP_SURFACE_HOVER};
    color: {BLITZ_300};
}}
QMenu::item:disabled {{ color: {APP_TEXT_FAINT}; }}
QMenu::separator {{
    height: 1px;
    background: {APP_LINE_SOFT};
    margin: 6px 9px;
}}
QMenu::indicator:checked {{
    background: {BLITZ_500};
    border-radius: 4px;
}}

QAbstractScrollArea, QAbstractScrollArea::viewport {{
    background: {APP_SURFACE_SUNK};
    border: none;
}}
QScrollArea {{
    border: 1px solid {APP_LINE_SOFT};
    border-radius: 10px;
}}
QScrollBar:vertical, QScrollBar:horizontal {{
    background: transparent;
    width: 8px;
    height: 8px;
    margin: 0;
}}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: #555b62;
    border-radius: 4px;
    min-height: 28px;
    min-width: 28px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0;
    height: 0;
}}
QSplitter::handle {{
    background: {APP_LINE_SOFT};
    width: 2px;
    margin: 8px 5px;
}}
QListWidget::item {{
    border-radius: 6px;
    padding: 5px;
}}
QListWidget::item:selected {{
    background: #453b27;
    color: {BLITZ_300};
}}
QDialogButtonBox {{
    background: transparent;
}}
QWidget#transparentBox {{ background: transparent; }}
QTextEdit#readerText {{
    font-size: 15px;
    padding: 10px 12px;
}}
QLabel#timeLabel {{ color: {APP_TEXT_DIM}; font-family: monospace; }}
QPushButton#menuButton {{ padding-right: 26px; }}
QPushButton#menuButton::menu-indicator {{
    image: url({(ASSETS_DIR / "chevron-down.svg").as_posix()});
    subcontrol-origin: padding;
    subcontrol-position: right center;
    right: 9px;
    width: 10px;
    height: 10px;
}}
QSlider {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    min-height: 24px;
}}
QSlider:focus {{ border-color: rgba(230, 200, 120, 0.78); }}
QSlider::groove:horizontal {{
    height: 6px;
    background: {APP_SURFACE_SUNK};
    border: 1px solid {APP_LINE};
    border-radius: 3px;
    margin: 0 8px;
}}
QSlider::sub-page:horizontal {{
    background: {BLITZ_500};
    border-radius: 3px;
    margin: 0 0 0 8px;
}}
QSlider::handle:horizontal {{
    background: {BLITZ_300};
    border: 1px solid rgba(255, 236, 177, 0.70);
    width: 14px;
    height: 14px;
    margin: -5px -7px;
    border-radius: 7px;
}}
QSlider::sub-page:horizontal:disabled {{ background: {APP_LINE}; }}
QSlider::handle:horizontal:disabled {{
    background: {APP_TEXT_FAINT};
    border-color: {APP_LINE};
}}
QProgressBar {{
    background: {APP_SURFACE_SUNK};
    border: none;
    border-radius: 2px;
    min-height: 4px;
    max-height: 4px;
}}
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QSpinBox:focus, QListWidget:focus, QCheckBox:focus, QSlider:focus, QTabBar:focus::tab:selected {{
    border-color: {BLITZ_300};
}}
QPushButton#primaryAction:focus {{ border: 2px solid #fff3cf; background: #e6c878; }}
QPushButton#primaryAction:hover:enabled {{ background: {BLITZ_300}; }}
QPushButton#primaryAction:pressed:enabled {{ background: {BLITZ_500}; }}
QProgressBar::chunk {{
    background: {BLITZ_500};
    border-radius: 2px;
}}
"""


MAIN_WINDOW_QSS = f"""
QWidget#mainWidgetWindow {{ background: transparent; }}
QWidget#discardContainer {{ background: transparent; }}
QFrame#mainPanel {{
    background: qradialgradient(cx:0.46, cy:0.20, radius:0.83,
        stop:0 #383b40, stop:0.42 #292c31, stop:0.78 #202327, stop:1 #1c1e22);
    border: 1px solid rgba(255,255,255,0.12);
    border-top-color: rgba(255,242,207,0.32);
    border-radius: 18px;
}}
QLabel#audioRoute {{ color: {BLITZ_300}; font-size: 12px; }}
QLabel#panelTitle {{ color: {APP_TEXT_DIM}; font-size: 11px; font-weight: 500; }}
QComboBox#actionMenu {{
    combobox-popup: 0; background: {APP_SURFACE_RAISED}; border: 1px solid #646970;
    border-radius: 7px; color: {APP_TEXT}; font-size: 11px;
    padding: 0 4px; min-height: 22px; max-height: 22px;
}}
QPushButton#promptButton {{
    color: {BLITZ_300}; background: transparent; padding: 0; min-height: 21px;
}}
QPushButton#promptButton:hover {{ background: {APP_SURFACE_HOVER}; }}
QComboBox#actionMenu::drop-down {{ width: 15px; }}
QComboBox#actionMenu QListView::item {{ min-height: 24px; padding: 0 4px; }}
QComboBox#actionMenu:hover {{
    background: {APP_SURFACE_HOVER}; border-color: {APP_TEXT_DIM};
}}
QPushButton#segButton {{
    background: transparent; border: 1px solid {APP_LINE_SOFT}; color: {APP_TEXT_DIM};
    font-size: 12px; font-weight: 600; padding: 0; min-height: 31px; max-height: 31px; min-width: 76px;
}}
QPushButton#segButton[side="left"] {{ border-top-left-radius: 9px; border-bottom-left-radius: 9px; }}
QPushButton#segButton[side="right"] {{ border-top-right-radius: 9px; border-bottom-right-radius: 9px; }}
QPushButton#segButton:hover {{ background: {APP_SURFACE_HOVER}; }}
QPushButton#segButton:checked {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {BLITZ_300}, stop:0.55 {BLITZ_500}, stop:1 #a57c35);
    border-color: rgba(255, 236, 177, 0.62); color: #1b1608;
}}
QLabel#statusLabel {{ color: {APP_TEXT}; font-size: 11px; font-weight: 500; }}
QLabel#timerLabel {{ color: {APP_TEXT_DIM}; font-family: monospace; font-size: 10px; }}
QPushButton#windowControl {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 0;
    min-width: {WINDOW_BUTTON_SIZE - 2}px;
    min-height: {WINDOW_BUTTON_SIZE - 2}px;
    max-height: {WINDOW_BUTTON_SIZE - 2}px;
}}
QPushButton#windowControl:hover {{ background: {APP_SURFACE_HOVER}; border-color: {APP_LINE_SOFT}; }}
QPushButton#windowControl[role="close"]:hover {{
    background: rgba(232, 135, 135, 0.22);
    border-color: rgba(232, 135, 135, 0.36);
}}
QPushButton#toolbarButton {{
    background: {CARD_FACE}; border: 1px solid {APP_LINE_SOFT};
    border-top-color: {CARD_EDGE}; border-radius: 10px; padding: 0;
    min-height: {TOOL_BUTTON_SIZE - 2}px; max-height: {TOOL_BUTTON_SIZE - 2}px;
}}
QPushButton#toolbarButton:hover {{ background: #433922; border-color: {BLITZ_500}; }}
QPushButton#toolbarButton:focus {{ border: 2px solid {BLITZ_300}; min-height: 32px; max-height: 32px; }}
QCheckBox#dictationToggle {{
    color: {APP_TEXT}; font-size: 10px; padding: 0; spacing: 2px;
    border: 1px solid transparent; min-height: 22px;
}}
QCheckBox#dictationToggle:focus {{ border-color: {BLITZ_300}; }}
QCheckBox#dictationToggle::indicator {{
    width: 20px; height: 16px; border-radius: 9px;
    border: 1px solid #838991; background: {APP_SURFACE_HOVER};
}}
QCheckBox#dictationToggle::indicator:checked {{ background: {BLITZ_300}; }}
QPushButton#collectionMenuButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    color: {APP_TEXT_DIM};
    font-size: 11px;
    padding: 0;
    min-width: 8px;
    max-width: 8px;
    min-height: 22px;
    max-height: 22px;
}}
QPushButton#collectionMenuButton:hover {{
    background: {APP_SURFACE_HOVER};
    border-color: {APP_LINE_STRONG};
    color: {APP_TEXT};
}}
QPushButton#collectionMenuButton[activeCollection="true"] {{
    background: #3b3424;
    border-color: rgba(214, 178, 96, 0.55);
    color: {BLITZ_300};
}}
QPushButton#collectionMenuButton:focus {{ border-color: {BLITZ_300}; }}
QPushButton#discardButton {{ color: {STATE_ERROR}; }}
QFrame#resultCard, QFrame#hintCard {{
    background: {CARD_FACE}; border: 1px solid #62563d; border-top-color: #b89a5c; border-radius: 12px;
}}
QFrame#resultCard QPushButton {{
    padding: 0 4px; min-height: 20px; border-radius: 7px; font-size: 11px;
}}
QFrame#resultCard QPushButton#windowControl {{ padding: 0; min-width: 20px; min-height: 20px; }}
QFrame#resultCard QPushButton#copyResult {{ color: {STATE_IDLE}; background: #20352c; }}
QFrame#resultCard QPushButton:focus {{ border-color: {BLITZ_300}; }}
QFrame#hintCard QLabel, QFrame#resultCard QLabel {{ font-size: 11px; }}
QFrame#hintCard QPushButton#promptButton {{
    padding: 0 5px; font-size: 11px; min-height: 24px; background: #433922; border-color: #867149;
}}
QFrame#hintCard QPushButton#promptButton:hover {{ background: #524327; }}
QFrame#hintCard QPushButton#promptButton:focus {{ border-color: {BLITZ_300}; }}
QPushButton#toolbarButton:pressed, QPushButton#promptButton:pressed,
QPushButton#windowControl:pressed {{ background: {APP_SURFACE_SUNK}; }}
QPushButton#segButton:disabled, QComboBox#actionMenu:disabled, QPushButton#promptButton:disabled {{
    color: {APP_TEXT_FAINT}; background: {APP_SURFACE_DISABLED}; border-color: {APP_LINE};
}}
QPushButton#segButton:checked:disabled {{ color: {BLITZ_300}; background: #433922; }}
QPushButton#windowControl:focus, QPushButton#toolbarButton:focus, QPushButton#promptButton:focus,
QPushButton#segButton:focus, QComboBox#actionMenu:focus,
QCheckBox#dictationToggle:focus {{ border-color: {BLITZ_300}; }}
QPushButton#segButton:checked:focus {{ background: #433922; color: {BLITZ_300}; }}
"""


def reduced_motion() -> bool:
    from PyQt6.QtWidgets import QApplication, QStyle

    app = QApplication.instance()
    return (bool(app.property("reduceMotion"))
            or not app.style().styleHint(QStyle.StyleHint.SH_Widget_Animation_Duration))


def apply_theme(app) -> None:
    """Apply the shared dark-neumorphic theme to the QApplication."""
    app.setStyleSheet(APP_QSS)
    if app.platformName() == "offscreen" or app.property("motionChecked"):
        return
    app.setProperty("motionChecked", True)
    # Respect the desktop preference without blocking startup or polling.
    import os
    from PyQt6.QtCore import QProcess, QSettings

    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if "kde" in desktop:
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        settings = QSettings(str(config / "kdeglobals"), QSettings.Format.IniFormat)
        try:
            factor = float(settings.value("KDE/AnimationDurationFactor", 1.0))
        except (ValueError, TypeError):
            return
        app.setProperty("reduceMotion", factor == 0)
    elif "gnome" in desktop:
        probe = QProcess(app)

        def finish():
            if bytes(probe.readAllStandardOutput()).strip() == b"false":
                app.setProperty("reduceMotion", True)
                for widget in app.topLevelWidgets():
                    if widget.objectName() == "mainWidgetWindow":
                        widget._sync_visibility()
            probe.deleteLater()

        probe.finished.connect(finish)
        probe.start("gsettings", ["get", "org.gnome.desktop.interface", "enable-animations"])


def repolish(widget) -> None:
    """Re-evaluate QSS after a dynamic property changes."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_status_role(label, role: str | None) -> None:
    """Apply a semantic status role without embedding colors in feature code."""
    label.setProperty("status", role or "")
    repolish(label)


def create_ui_icon(name: str, color: str = APP_TEXT_DIM, size: int = 22) -> QIcon:
    """Draw a consistent, dependency-free line icon for native controls."""
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(scale, scale)
    pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine,
               Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    # All paths use the same 22-unit artboard, including small toolbar icons.
    painter.scale(size / 22, size / 22)
    center = 11

    if name == "local":
        painter.drawRoundedRect(QRectF(2, 4, 18, 12), 2, 2)
        painter.drawLine(11, 16, 11, 19)
        painter.drawLine(7, 19, 15, 19)
    elif name == "cloud":
        path = QPainterPath(QPointF(6, 17))
        path.cubicTo(0, 17, 0, 9, 5, 9)
        path.cubicTo(6, 2, 16, 2, 17, 10)
        path.cubicTo(22, 10, 22, 17, 17, 17)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "edit":
        path = QPainterPath(QPointF(4, 18))
        path.lineTo(5, 13.5)
        path.lineTo(15.5, 3)
        path.lineTo(19, 6.5)
        path.lineTo(8.5, 17)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(13, 5.5), QPointF(16.5, 9))
    elif name == "history":
        painter.drawArc(QRectF(3, 3, 16, 16), 191 * 16, 327 * 16)
        painter.drawLine(QPointF(3, 4), QPointF(3, 8))
        painter.drawLine(QPointF(3, 8), QPointF(7, 8))
        painter.drawLine(QPointF(center, 7), QPointF(center, center + .5))
        painter.drawLine(QPointF(center, center + .5), QPointF(14.5, 13.5))
    elif name == "prompt":
        # Speech bubble with a command-line chevron: "create a prompt".
        path = QPainterPath(QPointF(5, 3.5))
        path.lineTo(17, 3.5)
        path.quadTo(19.5, 3.5, 19.5, 6)
        path.lineTo(19.5, 12)
        path.quadTo(19.5, 14.5, 17, 14.5)
        path.lineTo(10, 14.5)
        path.lineTo(6, 18.5)
        path.lineTo(6, 14.5)
        path.lineTo(5, 14.5)
        path.quadTo(2.5, 14.5, 2.5, 12)
        path.lineTo(2.5, 6)
        path.quadTo(2.5, 3.5, 5, 3.5)
        painter.drawPath(path)
        painter.drawLine(QPointF(7, 6.8), QPointF(10, 9))
        painter.drawLine(QPointF(10, 9), QPointF(7, 11.2))
        painter.drawLine(QPointF(12, 11.2), QPointF(15, 11.2))
    elif name == "speaker":
        path = QPainterPath(QPointF(4, 9))
        path.lineTo(8, 9)
        path.lineTo(12, 5.5)
        path.lineTo(12, 16.5)
        path.lineTo(8, 13)
        path.lineTo(4, 13)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawArc(QRectF(11, 7, 7, 8), -55 * 16, 110 * 16)
        painter.drawArc(QRectF(10, 4.5, 10.5, 13), -52 * 16, 104 * 16)
    elif name == "settings":
        painter.drawEllipse(QRectF(center - 2.4, center - 2.4, 4.8, 4.8))
        painter.drawEllipse(QRectF(center - 6, center - 6, 12, 12))
        for dx, dy in ((0, -8), (0, 8), (-8, 0), (8, 0),
                       (-5.7, -5.7), (5.7, 5.7), (-5.7, 5.7), (5.7, -5.7)):
            start = QPointF(center + dx * .73, center + dy * .73)
            end = QPointF(center + dx, center + dy)
            painter.drawLine(start, end)
    elif name == "help":
        painter.drawEllipse(QRectF(3, 3, 16, 16))
        path = QPainterPath(QPointF(8.6, 9))
        path.cubicTo(8.6, 5.6, 13.4, 5.6, 13.4, 8.8)
        path.cubicTo(13.4, 10.8, 11, 10.8, 11, 12.8)
        painter.drawPath(path)
        painter.drawPoint(QPointF(11, 15.6))
    elif name == "minimize":
        painter.drawLine(QPointF(22 * .28, center), QPointF(22 * .72, center))
    elif name == "close":
        near, far = 22 * .3, 22 * .7
        painter.drawLine(QPointF(near, near), QPointF(far, far))
        painter.drawLine(QPointF(near, far), QPointF(far, near))
    elif name == "copy":
        painter.drawRoundedRect(QRectF(7, 5, 10, 12), 2, 2)
        painter.drawRoundedRect(QRectF(4, 8, 10, 11), 2, 2)
    elif name == "delete":
        painter.drawLine(QPointF(6, 7), QPointF(16, 7))
        painter.drawLine(QPointF(9, 4.5), QPointF(13, 4.5))
        painter.drawRoundedRect(QRectF(7, 7, 8, 11), 1.5, 1.5)
        painter.drawLine(QPointF(10, 10), QPointF(10, 15))
        painter.drawLine(QPointF(12.5, 10), QPointF(12.5, 15))
    elif name == "check":
        painter.drawLine(QPointF(5, 11), QPointF(9, 15))
        painter.drawLine(QPointF(9, 15), QPointF(17, 7))
    elif name in {"previous", "next"}:
        direction = 1 if name == "previous" else -1
        painter.drawLine(
            QPointF(center + direction * 3, 6),
            QPointF(center - direction * 3, center),
        )
        painter.drawLine(
            QPointF(center - direction * 3, center),
            QPointF(center + direction * 3, size - 6),
        )

    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


def _svg_path_points(d: str) -> list[tuple[float, float]]:
    """Parse a single straight-line SVG subpath (M/L/H/V/Z, absolute or relative)."""
    tokens = re.findall(r"[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)", d)
    points: list[tuple[float, float]] = []
    x = y = 0.0
    command = ""
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.isalpha():
            command = token
            index += 1
            if command in "Zz":
                break
            continue
        relative = command.islower()
        kind = command.upper()
        if kind in ("M", "L"):
            dx, dy = float(tokens[index]), float(tokens[index + 1])
            index += 2
            x, y = (x + dx, y + dy) if relative else (dx, dy)
            if kind == "M":
                # Further coordinate pairs after a moveto are implicit linetos.
                command = "l" if relative else "L"
        elif kind in ("H", "V"):
            value = float(tokens[index])
            index += 1
            if kind == "H":
                x = x + value if relative else value
            else:
                y = y + value if relative else value
        else:
            raise ValueError(f"unsupported SVG path command: {command!r}")
        points.append((x, y))
    return points


@lru_cache(maxsize=1)
def _brand_bolt_geometry() -> tuple[tuple[float, ...], tuple[tuple[float, float], ...]]:
    """Capsule rect and bolt polygon of the official mark, in SVG units."""
    try:
        ns = "{http://www.w3.org/2000/svg}"
        root = ET.parse(BRAND_MARK_SVG).getroot()
        rect = root.find(f"{ns}rect")
        bolt = next(path for path in root.iter(f"{ns}path")
                    if path.get("fill", "").lower() == _BRAND_BOLT_FILL)
        capsule = tuple(float(rect.get(key)) for key in ("x", "y", "width", "height"))
        points = _svg_path_points(bolt.get("d"))
    except (OSError, ET.ParseError, StopIteration, AttributeError,
            TypeError, ValueError, IndexError):
        capsule, points = _BRAND_CAPSULE_FALLBACK, _svg_path_points(_BRAND_BOLT_FALLBACK)
    return capsule, tuple(points)


def brand_bolt_path(capsule: QRectF) -> QPainterPath:
    """Official Blitztext bolt placed in ``capsule`` like in the logo's microphone.

    One uniform scale (capsule width to logo capsule width) keeps the original
    angles and the bolt-to-capsule proportion; the bolt stays centered.
    """
    (logo_x, logo_y, logo_w, logo_h), points = _brand_bolt_geometry()
    scale = capsule.width() / logo_w
    origin_x, origin_y = logo_x + logo_w / 2, logo_y + logo_h / 2
    center = capsule.center()
    path = QPainterPath()
    path.addPolygon(QPolygonF([
        QPointF(center.x() + (x - origin_x) * scale, center.y() + (y - origin_y) * scale)
        for x, y in points
    ]))
    path.closeSubpath()
    return path


def create_app_icon() -> QIcon:
    """Marken-App-Icon: Mikrofon (hell) + Blitz (amber) auf dunklem Grund.

    Bevorzugt das gelieferte SVG aus dem Design-System; faellt auf eine
    programmatische Variante zurueck, falls der SVG-Loader fehlt.
    """
    svg_path = ASSETS_DIR / "logo-mark-dark.svg"
    if svg_path.exists():
        icon = QIcon(str(svg_path))
        if not icon.isNull() and icon.availableSizes():
            return icon
    return _painted_app_icon()


def _painted_app_icon() -> QIcon:
    """Fallback icon drawn in the shared dark-neumorphic palette."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # dunkler abgerundeter Hintergrund
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(APP_WINDOW)))
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)

    # Mikrofon (hell)
    mic = QColor("#fcfcfc")
    painter.setPen(QPen(mic, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(QBrush(mic))
    painter.drawRoundedRect(23, 14, 14, 22, 7, 7)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawArc(17, 28, 30, 22, 200 * 16, 140 * 16)
    painter.drawLine(32, 47, 32, 54)
    painter.drawLine(25, 54, 39, 54)

    # Blitz (amber)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(BLITZ_500)))
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QPolygonF
    bolt = QPolygonF([
        QPointF(34, 13), QPointF(26, 25), QPointF(31, 25),
        QPointF(28, 34), QPointF(38, 22), QPointF(33, 22),
    ])
    painter.drawPolygon(bolt)
    painter.end()
    return QIcon(pixmap)
