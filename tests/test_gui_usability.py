"""Hard usability gates for the main window (click budgets, accessibility).

The same driver feeds ``scripts/gui_usability_check.py``, which also writes
screenshots for the blind LLM review (see ``.claude/skills/gui-usability-review``).
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

_GUI = os.environ.get("WHISPER_GUI_TESTS") == "1"
gui_only = pytest.mark.skipif(not _GUI, reason="benötigt WHISPER_GUI_TESTS=1 (Display)")

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "gui_usability_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("gui_usability_check", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    if not _GUI:
        pytest.skip("benötigt WHISPER_GUI_TESTS=1 (Display)")
    return _load().run_checks(tmp_path_factory.mktemp("usability"))


@gui_only
def test_every_task_stays_within_its_click_budget(report):
    over = [(t["id"], t["clicks"], t["budget"]) for t in report["tasks"] if t["clicks"] > t["budget"]]
    assert over == []


@gui_only
def test_every_task_reached_its_goal(report):
    assert [t["id"] for t in report["tasks"] if not t["goal_reached"]] == []


@gui_only
def test_switching_provider_or_model_stays_cheap(report):
    by_id = {t["id"]: t for t in report["tasks"]}
    assert by_id["A_provider"]["clicks"] == 5
    assert by_id["A_action"]["clicks"] <= 2
    assert by_id["C_dictate"]["clicks"] <= 3
    assert by_id["D_model"]["clicks"] <= 3
    assert by_id["D_confirm"]["clicks"] <= 3
    assert by_id["H_record"]["clicks"] == 1
    assert by_id["E_settings"]["clicks"] == 1


@gui_only
def test_every_step_has_a_screenshot(report):
    for task in report["tasks"]:
        for step in task["steps"]:
            assert Path(step["screenshot"]).is_file()


@gui_only
def test_no_blocking_accessibility_findings(report):
    blocking = [f for f in report["audit"] if f["severity"] == "high"]
    assert blocking == []


@gui_only
def test_report_is_json_serialisable(report):
    json.dumps(report)


def test_discard_is_a_one_click_usability_task():
    tasks = {task[0]: task for task in _load().TASKS}
    assert 'F_discard' in tasks
    assert tasks['F_discard'][2] == 1


@gui_only
def test_ai_controls_and_keyboard():
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
    from app.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow(_load()._Recorder())
    window.show()
    window._seg_ai.click()
    app.processEvents()
    assert window._action_combo.isVisible()
    assert window._preset_combo.isVisible()
    assert "Whisper" in window._route.toolTip()
    window._seg_ai.setFocus()
    QTest.keyClick(window._seg_ai, Qt.Key.Key_Tab)
    assert window._action_combo.hasFocus()
    QTest.keyClick(window._action_combo, Qt.Key.Key_Backtab)
    assert window._seg_ai.hasFocus()
    switch = window._btn_dictation
    label = switch.text()
    QTest.keyClick(switch, Qt.Key.Key_Space)
    assert switch.isChecked() and switch.text() == label
    window.close()


@gui_only
def test_mode_button_contrast():
    from PyQt6.QtGui import QColor
    from app import theme

    def linear(channel):
        if channel <= 0.04045:
            return channel / 12.92
        return ((channel + 0.055) / 1.055) ** 2.4

    def luminance(color):
        r, g, b, _ = QColor(color).getRgbF()
        return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)

    for color in (theme.APP_TEXT, theme.BLITZ_300):
        ratio = (luminance(color) + 0.05) / (luminance(theme.APP_SURFACE_HOVER) + 0.05)
        assert ratio >= 5


@gui_only
def test_action_by_mouse():
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
    from app.main_window import MainWindow
    from app.workflows import WorkflowType

    app = QApplication.instance() or QApplication([])
    controller = _load()._Recorder()
    window = MainWindow(controller)
    window.show()
    app.processEvents()
    left = Qt.MouseButton.LeftButton
    QTest.mouseClick(window._seg_ai, left)
    app.processEvents()
    combo = window._action_combo
    QTest.mouseClick(combo, left)
    app.processEvents()
    view = combo.view()
    assert view.isVisible()
    index = combo.model().index(combo.findData(WorkflowType.EMOJI_TEXT), 0)
    assert view.viewport().rect().contains(view.visualRect(index))
    QTest.mouseMove(view.viewport(), view.visualRect(index).center())
    QTest.mouseClick(view.viewport(), left, pos=view.visualRect(index).center())
    assert window._selected_workflow() == WorkflowType.EMOJI_TEXT
    window.close()
