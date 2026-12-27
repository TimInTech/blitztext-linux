"""Short "what can this tool do" pop-up opened from the question mark in the main window."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QFrame, QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from app import theme
from app.hotkey_service import hotkey_display_name
from app.i18n import t

# (i18n key suffix, shortcut text or "") in display order. Texts live in i18n.
_FEATURES = ("dictation", "ai", "edit", "prompt", "tts", "history", "collection", "agent", "tray", "settings")
_SHORTCUTS = (
    ("Ctrl+E", "edit"),
    ("Ctrl+P", "prompt"),
    ("Ctrl+Shift+K", "collection"),
    ("Ctrl+Shift+A", "agent"),
    ("Esc", "dismiss"),
)


def record_key_label(key: str) -> str:
    """Name of the global record hotkey as in the tray menu, plus the side where it matters."""
    label = hotkey_display_name(key)
    if key in ("KEY_LEFTALT", "KEY_LEFTCTRL"):
        return f"{label} ({t('help.key.left')})"
    if key == "KEY_RIGHTCTRL":
        return f"{label} ({t('help.key.right')})"
    return label


class HelpDialog(QDialog):
    """Read-only overview of the features and keyboard shortcuts."""

    def __init__(self, parent: QWidget | None = None, hotkey: str = "", hotkey_mode: str = "hold") -> None:
        super().__init__(parent)
        self.setObjectName("appDialog")
        self.setWindowTitle(t("help.title"))
        self.setMinimumWidth(460)
        self.resize(500, 560)
        outer = QVBoxLayout(self)

        body = QWidget()
        grid = QGridLayout(body)
        grid.setColumnStretch(1, 1)
        grid.setVerticalSpacing(10)
        grid.setHorizontalSpacing(14)
        row = 0
        if hotkey:
            mode_text = t("help.mode.hold" if hotkey_mode == "hold" else "help.mode.toggle")
            row = self._add_row(grid, row, record_key_label(hotkey),
                                t("help.hotkey").format(mode=mode_text))
        for key in _FEATURES:
            row = self._add_row(grid, row, t(f"help.feature.{key}.name"), t(f"help.feature.{key}.text"))
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        grid.addWidget(line, row, 0, 1, 2)
        heading = QLabel(t("help.shortcuts"))
        heading.setStyleSheet(f"font-weight: 600; color: {theme.BLITZ_300};")
        grid.addWidget(heading, row + 1, 0, 1, 2)
        row += 2
        for sequence, key in _SHORTCUTS:
            row = self._add_row(grid, row, sequence, t(f"help.shortcut.{key}"))
        grid.setRowStretch(row, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(t("help.close"))
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    @staticmethod
    def _add_row(grid: QGridLayout, row: int, name: str, text: str) -> int:
        label = QLabel(name)
        label.setStyleSheet(f"font-weight: 600; color: {theme.BLITZ_300};")
        label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        label.setWordWrap(True)
        description = QLabel(text)
        description.setWordWrap(True)
        description.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(label, row, 0)
        grid.addWidget(description, row, 1)
        return row + 1
