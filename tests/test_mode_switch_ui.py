"""Main window: the visible Local | With AI switch and speech route."""
from __future__ import annotations

import os

import pytest

_GUI = os.environ.get("WHISPER_GUI_TESTS") == "1"
gui_only = pytest.mark.skipif(not _GUI, reason="benötigt WHISPER_GUI_TESTS=1 (Display)")


@pytest.fixture(autouse=True)
def _german_ui():
    from app.i18n import get_language, set_language

    previous = get_language()
    set_language("de")
    yield
    set_language(previous)


@pytest.fixture
def qapp():
    from PyQt6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class _Controller:
    def __init__(self) -> None:
        self.calls: list[object] = []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, *args))
        return call


def _window(qapp, controller=None):
    from app.main_window import MainWindow

    window = MainWindow(controller or _Controller())
    window.show()
    qapp.processEvents()
    return window


@gui_only
def test_switch_is_visible_and_starts_on_local(qapp):
    from app.workflows import WorkflowType

    window = _window(qapp)
    assert window._seg_local.isVisible() and window._seg_ai.isVisible()
    assert window._seg_local.isChecked() and not window._seg_ai.isChecked()
    assert window._selected_workflow() == WorkflowType.LOCAL
    assert window._seg_local.text() == "Lokal" and window._seg_ai.text() == "Mit KI"


@gui_only
def test_clicking_the_switch_selects_the_workflow(qapp):
    from app.workflows import WorkflowType

    controller = _Controller()
    window = _window(qapp, controller)
    window._seg_ai.click()
    assert window._selected_workflow() == WorkflowType.TEXT_IMPROVER
    assert window._seg_ai.isChecked() and not window._seg_local.isChecked()
    window._btn_toggle.click()
    assert ("gui_toggle_recording", WorkflowType.TEXT_IMPROVER) in controller.calls
    window._seg_local.click()
    assert window._selected_workflow() == WorkflowType.LOCAL
    assert window._seg_local.isChecked()


@gui_only
def test_switch_follows_the_workflow_set_by_a_hotkey(qapp):
    from app.workflows import WorkflowType

    window = _window(qapp)
    window.update_state("RECORDING", WorkflowType.EMOJI_TEXT, None)
    assert window._seg_ai.isChecked()
    window.update_state("IDLE", WorkflowType.LOCAL, None)
    assert window._seg_local.isChecked()
    window.update_state("IDLE", WorkflowType.DAMPF_ABLASSEN, None)
    assert window._seg_ai.isChecked()


@gui_only
def test_ai_selection_survives_a_local_hotkey_recording(qapp):
    from app.workflows import WorkflowType

    window = _window(qapp)
    window._seg_ai.click()
    selected = window._selected_workflow()
    for _ in range(2):
        window.update_state("RECORDING", WorkflowType.LOCAL, None)
        window.update_state("TRANSCRIBING", WorkflowType.LOCAL, None)
        window.update_state("IDLE", None, None)
        assert window._seg_ai.isChecked()
        assert window._selected_workflow() == selected


@gui_only
def test_switch_is_locked_while_busy(qapp):
    window = _window(qapp)
    window.update_state("RECORDING", None, None)
    assert not window._seg_local.isEnabled() and not window._seg_ai.isEnabled()
    window.update_state("IDLE", None, None)
    assert window._seg_local.isEnabled() and window._seg_ai.isEnabled()


@gui_only
def test_speech_icon_is_informative_and_not_a_tab_stop(qapp):
    from PyQt6.QtCore import Qt

    window = _window(qapp)
    assert "Spracherkennung: lokal · Whisper base" in window._route.toolTip()
    assert window._route.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert not window._route.pixmap().isNull()
    window._seg_ai.click()
    assert "Text · OpenAI" in window._route.toolTip()
    assert "Whisper base" in window._route.accessibleName()
    assert window._seg_ai.accessibleDescription() == window._route.toolTip()


@gui_only
def test_switch_shows_only_fields_that_apply(qapp):
    from app.workflows import WorkflowType

    window = _window(qapp)
    qapp.processEvents()

    def shown():
        return {name for name, w in {
            "action": window._action_combo, "preset": window._preset_combo,
        }.items() if w.isVisible()}

    assert shown() == set()
    window._seg_ai.click()
    assert shown() == {"action", "preset"}
    menu = window._preset_combo
    assert menu.itemText(menu.count() - 1) == "Eigene Anweisung …"
    window.update_state("IDLE", WorkflowType.EMOJI_TEXT, None)
    assert shown() == {"action"}
    window._seg_local.click()
    assert shown() == set()


@gui_only
def test_action_combo_lists_only_ai_actions_and_sets_the_workflow(qapp):
    from app.llm_service import LLM_WORKFLOWS

    window = _window(qapp)
    window._seg_ai.click()
    items = [window._action_combo.itemData(i) for i in range(window._action_combo.count())]
    assert set(items) == set(LLM_WORKFLOWS)
    target = next(w for w in items if w != window._selected_workflow())
    window._action_combo.setCurrentIndex(window._action_combo.findData(target))
    assert window._selected_workflow() == target


@gui_only
def test_clicking_the_side_that_is_already_active_keeps_the_workflow(qapp):
    from app.workflows import WorkflowType

    window = _window(qapp)
    window.update_state("IDLE", WorkflowType.LOCAL, None)
    window._seg_local.click()
    assert window._selected_workflow() == WorkflowType.LOCAL
    window.update_state("IDLE", WorkflowType.EMOJI_TEXT, None)
    window._seg_ai.click()
    assert window._selected_workflow() == WorkflowType.EMOJI_TEXT


@gui_only
def test_local_tooltip_is_honest_about_hotkeys(qapp):
    window = _window(qapp)
    assert "Hotkey" in window._seg_local.toolTip()


@gui_only
def test_local_click_after_cloud_hotkey_selects_dedicated_local_workflow(qapp):
    from app.workflows import WorkflowType

    window = _window(qapp)
    window.update_state("IDLE", WorkflowType.TRANSCRIPTION, None)
    window._seg_local.click()
    assert window._selected_workflow() == WorkflowType.LOCAL


@gui_only
def test_missing_workflow_selection_falls_back_to_local(qapp):
    from app.workflows import WorkflowType

    window = _window(qapp)
    window._workflow = None
    assert window._selected_workflow() == WorkflowType.LOCAL
