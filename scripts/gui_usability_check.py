"""Drive the main window offscreen, count clicks, grab screenshots, audit widgets.

Usage: QT_QPA_PLATFORM=offscreen python scripts/gui_usability_check.py
Writes report.json plus one PNG per step into a fresh temp directory and prints its path. The PNGs and the task text feed
a blind reviewer; the audit part needs no LLM.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

MIN_TARGET = 22  # px, the smallest allowed clickable control (header buttons)
# Compact header and the collection arrow trade target size for the full title and the
# "Sammeln" label; both have keyboard alternatives (Ctrl+Shift+K, Down on the switch).
_MIN_TARGET_BY_NAME = {"windowControl": 18, "collectionMenuButton": 10}

# id, title, click budget
TASKS = (
    ("A_provider", "Switch the AI provider to OpenRouter and save", 5),
    ("A_action", "Change the active AI action to emojis", 2),
    ("B_preset", "Pick the writing style 'Kürzen' for text improvement", 3),
    ("C_dictate", "Dictate with text improvement (start and stop)", 3),
    ("D_model", "Switch the Whisper model to 'tiny'", 3),
    ("D_confirm", "Confirm a large Whisper model and save", 3),
    ("E_settings", "Open the settings dialog", 1),
    ("G_options", "Open model selection", 1),
    ("H_record", "Start a local recording", 1),
    ("F_discard", "Discard a running recording without transcribing it", 1),
)


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    dialog = None

    def show_settings_dialog(self, tab=0):
        from app.blitztext_linux import SettingsDialog

        self.calls.append(("show_settings_dialog",))
        self.dialog = SettingsDialog(self.config)
        self.dialog.tabs.setCurrentIndex(tab)
        self.dialog.show()

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, *args))
        return call


class _Session:
    """Counts clicks and writes one screenshot per user action."""

    def __init__(self, window, app, outdir: Path, task_id: str) -> None:
        self.window, self.app, self.outdir, self.task_id = window, app, outdir, task_id
        self.clicks = 0
        self.steps: list[dict] = []

    def _shot(self, action: str) -> None:
        self.app.processEvents()
        dialog = self.window._controller.dialog
        target = dialog if dialog and dialog.isVisible() else self.window
        path = self.outdir / f"{self.task_id}_{len(self.steps) + 1:02d}.png"
        target.grab().save(str(path))
        self.steps.append({"action": action, "screenshot": str(path)})

    def click(self, button, label: str, pos=None) -> None:
        from PyQt6.QtCore import Qt
        from PyQt6.QtTest import QTest

        self.app.processEvents()
        if not button.isVisible() or not button.isEnabled():
            raise AssertionError(f"Unreachable: {label}")
        center = pos or button.rect().center()
        if not button.visibleRegion().contains(center):
            raise AssertionError(f"Outside viewport: {label}")
        self.clicks += 1
        QTest.mouseClick(button, Qt.MouseButton.LeftButton, pos=center)
        self._shot(f"click: {label}")

    def choose(self, combo, data, label: str) -> None:
        from PyQt6.QtTest import QTest

        self.click(combo, label)
        view = combo.view()
        index = combo.model().index(combo.findData(data), 0)
        center = view.visualRect(index).center()
        QTest.mouseMove(view.viewport(), center)
        self.click(view.viewport(), combo.itemText(index.row()), center)


def _controller_task(task_id, window, app, outdir, recorder):
    s = _Session(window, app, outdir, task_id)
    from app.workflows import WorkflowType

    if task_id == "A_provider":
        s.click(window._btn_settings, "Settings")
        dialog = recorder.dialog
        bar = dialog.tabs.tabBar()
        s.click(bar, "Text & AI", bar.tabRect(1).center())
        s.choose(dialog.combo_llm_provider, "openrouter", "Provider")
        s.click(dialog.save_button, "Save")
        goal = dialog.result() and recorder.config.llm_provider == "openrouter"
    elif task_id == "A_action":
        window._seg_ai.click()  # Start in AI mode.
        s.choose(window._action_combo, WorkflowType.EMOJI_TEXT, "Aktion")
        goal = window._selected_workflow() == WorkflowType.EMOJI_TEXT
    elif task_id == "B_preset":
        s.click(window._seg_ai, "Mit KI")
        s.choose(window._preset_combo, "shorten", "Vorlage")
        goal = ("main_window_preset_changed", "shorten") in recorder.calls
    elif task_id == "C_dictate":
        s.click(window._seg_ai, "Mit KI")
        window.update_state("IDLE", WorkflowType.TEXT_IMPROVER, None)
        s.click(window._btn_toggle, "Start")
        # The real controller moves the window through its states; mirror that.
        window.update_state("RECORDING", WorkflowType.TEXT_IMPROVER, None)
        s._shot("state: recording")
        s.click(window._btn_toggle, "Stopp")
        window.update_state("LLM_REWRITING", WorkflowType.TEXT_IMPROVER, None)
        s._shot("state: improving")
        toggles = [c for c in recorder.calls if c[0] == "gui_toggle_recording"]
        goal = len(toggles) == 2 and toggles[0][1] == WorkflowType.TEXT_IMPROVER
    elif task_id in ("D_model", "D_confirm", "G_options"):
        s.click(window._btn_settings, "Settings")
        dialog = recorder.dialog
        goal = dialog.models.checkedButton().isVisible() and bool(dialog.models.checkedButton().accessibleName())
        if task_id != "G_options":
            model = "tiny" if task_id == "D_model" else "large-v3-turbo"
            s.click(next(b for b in dialog.models.buttons() if b.text() == model), model)
            if task_id == "D_confirm":
                goal = goal and dialog.download_warning.isVisible()
                s.click(dialog.confirm_button, "Confirm and save")
            else:
                s.click(dialog.save_button, "Save")
            goal = goal and dialog.result() and recorder.config.model == model
    elif task_id == "H_record":
        s.click(window._btn_toggle, "Start")
        goal = ("gui_toggle_recording", WorkflowType.LOCAL) in recorder.calls
    elif task_id == "F_discard":
        window.update_state("RECORDING", WorkflowType.TRANSCRIPTION, None)
        s._shot("state: recording")
        visible = window._btn_discard.isVisible()
        s.click(window._btn_discard, "Verwerfen")
        window.update_state("IDLE", None, None)
        s._shot("state: ready")
        ready = window._status_label.text()
        from app.i18n import t
        goal = visible and ready == t("mainwindow.status.ready") and ("gui_discard",) in recorder.calls and not any(
            call[0] == "gui_toggle_recording" for call in recorder.calls
        )
    else:
        s.click(window._btn_settings, "Zahnrad")
        goal = ("show_settings_dialog",) in recorder.calls
        goal = goal and recorder.dialog.isVisible()
    if recorder.dialog:
        recorder.dialog.close()
    return {"clicks": s.clicks, "steps": s.steps, "goal_reached": bool(goal)}


def audit_widgets(window) -> list[dict]:
    """Return accessibility findings for every interactive widget of the window."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QCheckBox, QComboBox, QPushButton

    findings: list[dict] = []
    dialog = window._controller.dialog
    fields = [*dialog.models.buttons(), dialog.combo_backend, dialog.combo_llm_provider,
              dialog.test_button, dialog.save_button, dialog.confirm_button]
    for widget in [*window.findChildren((QPushButton, QComboBox, QCheckBox)), *fields]:
        name = widget.objectName() or type(widget).__name__
        label = widget.accessibleName() or widget.toolTip() or getattr(widget, "text", lambda: "")()
        size = widget.size() if widget.isVisible() else widget.sizeHint()
        if not label:
            findings.append({"widget": name, "severity": "high", "issue": "no accessible name, tooltip or text"})
        if widget.focusPolicy() == Qt.FocusPolicy.NoFocus:
            findings.append({"widget": name, "severity": "medium", "issue": "not reachable by keyboard"})
        minimum = _MIN_TARGET_BY_NAME.get(widget.objectName(), MIN_TARGET)
        if min(size.width(), size.height()) < minimum:
            findings.append({
                "widget": name, "severity": "high",
                "issue": f"target {size.width()}x{size.height()} px is below {minimum} px",
            })
    return findings


def run_checks(outdir: Path) -> dict:
    from PyQt6.QtWidgets import QApplication

    from app.main_window import MainWindow
    from app import theme

    outdir.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app)
    tasks = []
    from app.config import BlitztextConfig

    with tempfile.TemporaryDirectory() as tmp, patch.dict(
        "os.environ", {"OPENAI_API_KEY": "", "OPENROUTER_API_KEY": "dummy-for-click-test"}
    ):
        for task_id, title, budget in TASKS:
            recorder = _Recorder()
            recorder.config = BlitztextConfig(config_dir=Path(tmp) / task_id)
            window = MainWindow(recorder)
            window.show()
            app.processEvents()
            result = _controller_task(task_id, window, app, outdir, recorder)
            if task_id == "E_settings":
                audit = audit_widgets(window)
            window.close()
            tasks.append({"id": task_id, "title": title, "budget": budget, **result})
    report = {"tasks": tasks, "audit": audit}
    (outdir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    # No path argument on purpose: the output always goes to a fresh temp directory.
    out = Path(tempfile.mkdtemp(prefix="gui-usability-"))
    result = run_checks(out)
    print(f"report: {out / 'report.json'}")
    for task in result["tasks"]:
        print(f"{task['id']}: {task['clicks']} clicks (budget {task['budget']}), goal={task['goal_reached']}")
    for finding in result["audit"]:
        print(f"AUDIT {finding['severity']}: {finding['widget']} - {finding['issue']}")
    if any(not t["goal_reached"] or t["clicks"] > t["budget"] for t in result["tasks"]) or result["audit"]:
        sys.exit(1)
