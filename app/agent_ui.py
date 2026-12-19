"""Agent settings and a live, copy-only command preview."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPlainTextEdit,
    QPushButton, QVBoxLayout, QWidget,
)

from app.agent_entries import checked_profile, environment
from app.agent_launch import (
    AgentCli, Workspace, build_argv, capabilities, parse_workspace, to_shell_line,
)
from app.feature_settings import FeatureSettings
from app.i18n import t


_ERROR_KEYS = {
    "Invalid command text": "agent.error.text",
    "Expected non-empty text": "agent.error.empty",
    "Expected an environment mapping": "agent.error.mapping",
    "Invalid environment variable name": "agent.error.variable",
    "Environment variable could run other code": "agent.error.code",
    "Environment variable for approvals or hooks requires autonomous mode": "agent.error.approval",
    "Unknown agent CLI": "agent.error.cli",
    "Launch switches must be booleans": "agent.error.switch",
    "Plan mode and autonomous mode are mutually exclusive": "agent.error.exclusive",
    "Plan mode unavailable for this CLI": "agent.error.plan",
    "Unsupported effort level": "agent.error.effort",
    "Expected a profile object": "agent.error.profile",
    "Missing or unknown profile field": "agent.error.field",
    "Unknown home directory": "agent.error.home",
    "Main directory must be absolute": "agent.error.absolute",
    "Expected a workspace object with known fields": "agent.error.workspace",
    "Expected a list of extra directories": "agent.error.list",
    "Extra directories unavailable for this CLI": "agent.error.extra",
    "Read-only mode conflicts with writable extra directories": "agent.error.read",
    "Interactive start prompt unavailable for this CLI": "agent.error.prompt",
    "Gemini splits directory names at commas": "agent.error.comma",
    "Expected an argument list": "agent.error.argv",
    "Expected one unique NAME=value per line": "agent.error.env",
    "Keep credentials out of profiles": "agent.error.secret",
}


def _notice(status="warning"):
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setProperty("status", status)
    label.setWordWrap(True)
    label.hide()
    return label


def _show(label, text):
    label.setText(text)
    label.setVisible(bool(text))


def _reason(error):
    return t(_ERROR_KEYS[str(error)]) if str(error) in _ERROR_KEYS else str(error)


def _lines(text=""):
    edit = QPlainTextEdit()
    edit.setPlainText(text)
    edit.setTabChangesFocus(True)
    edit.setMaximumHeight(94)
    return edit


def _describe(entry):
    if isinstance(entry, Workspace):
        return " · ".join(map(str, (entry.main_dir, *entry.extra_dirs)))
    parts = [entry.name, entry.cli.value]
    if entry.plan_mode:
        parts.append(_plan_label(capabilities(entry.cli)))
    if entry.autonomous:
        parts.append("⚠ " + t("agent.full"))
    return " · ".join(parts)


def _plan_label(options):
    return t("agent.read" if options.plan_kind == "read-only" else "agent.plan")


class EntryEditor(QDialog):
    def __init__(self, profile, data, parent=None):
        super().__init__(parent)
        self.setObjectName("appDialog")
        self.setWindowTitle(t("agent.profile" if profile else "agent.workspace"))
        self.resize(490, 360)
        self.profile = profile
        self.form = QFormLayout(self)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.errors = {}
        if profile:
            self._profile_fields(data)
        else:
            self.main = QLineEdit()
            self.main.setPlaceholderText("~/…")
            if isinstance(data.get("main_dir"), str):
                self.main.setText(data["main_dir"])
            extra = data.get("extra_dirs")
            self.extra = _lines("\n".join(x for x in extra if isinstance(x, str))
                                if isinstance(extra, list) else "")
            self.extra.setPlaceholderText(t("agent.per_path"))
            for key, field in (("agent.main", self.main), ("agent.extra", self.extra)):
                row = QHBoxLayout()
                row.addWidget(field)
                browse = QPushButton(t("agent.browse"))
                browse.clicked.connect(lambda _, f=field: self._browse(f))
                row.addWidget(browse)
                field.setAccessibleName(t(key))
                self.form.addRow(t(key), row)
                self._error_row(field)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("agent.apply"))
        buttons.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primaryAction")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(t("button.cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)
        if data:
            try:
                (checked_profile if profile else parse_workspace)(data)
            except ValueError as exc:
                self._invalid(exc)

    def _error_row(self, field):
        self.errors[field] = _notice("error")
        self.form.addRow(self.errors[field])

    def _invalid(self, exc):
        if self.profile:
            field = self.env
            if self.cli.currentIndex() < 0:
                field = self.cli
            elif str(exc) == "Unsupported effort level":
                field = self.effort
            elif not self.name.text().strip():
                field = self.name
            elif str(exc) == "Invalid command text":
                # The core uses the same reason for all text fields.
                for candidate in (self.name, self.model):
                    try:
                        checked_profile(dict(name=candidate.text() or "-", cli=self.cli.currentText()))
                    except ValueError:
                        field = candidate
                        break
        else:
            try:
                parse_workspace(dict(main_dir=self.main.text()))
            except ValueError:
                field = self.main
            else:
                field = self.extra
        for widget, label in self.errors.items():
            message = _reason(exc) if widget is field else ""
            _show(label, message)
            widget.setAccessibleDescription(message)
        field.setFocus()

    def _browse(self, field):
        path = QFileDialog.getExistingDirectory(self, t("agent.browse"))
        if path:
            if field is self.main:
                field.setText(path)
            else:
                field.appendPlainText(path)

    def _profile_fields(self, data):
        self.name = QLineEdit()
        self.cli = QComboBox()
        self.cli.addItems([cli.value for cli in AgentCli])
        self.model = QLineEdit()
        self.model.setPlaceholderText(t("agent.default"))
        for key, field in (("name", self.name), ("model", self.model)):
            if isinstance(data.get(key), str):
                field.setText(data[key])
        self.effort = QComboBox()
        self.plan = QCheckBox()
        self.full = QCheckBox("⚠ " + t("agent.full"))
        self.plan.toggled.connect(self.full.setDisabled)
        self.full.toggled.connect(self.plan.setDisabled)
        self.env = _lines()
        self.env.setPlaceholderText(t("agent.per_env"))
        env = data.get("env")
        if isinstance(env, dict):
            self.env.setPlainText("\n".join(f"{key}={value}" for key, value in env.items()
                                           if isinstance(value, str)))
        self.form.addRow(t("agent.name"), self.name)
        self._error_row(self.name)
        self.form.addRow(t("agent.cli"), self.cli)
        self._error_row(self.cli)
        self.form.addRow(t("agent.model"), self.model)
        self._error_row(self.model)
        self.form.addRow(t("agent.effort"), self.effort)
        self._error_row(self.effort)
        self.form.addRow(self.plan)
        self.form.addRow(self.full)
        warning = _notice("error")
        warning.setText(t("agent.danger"))
        self.form.addRow(warning)
        self.full.toggled.connect(warning.setVisible)
        self.form.addRow(t("agent.env"), self.env)
        self._error_row(self.env)
        note = _notice()
        self.form.addRow(note)
        _show(note, t("agent.no_secrets"))
        if data:
            self.cli.setCurrentIndex(self.cli.findText(str(data.get("cli"))))
        self.cli.currentIndexChanged.connect(self._options)
        self._options()
        if isinstance(data.get("effort"), str):
            self.effort.setCurrentText(data["effort"])
        self.plan.setChecked(data.get("plan_mode") is True and self.cli.currentIndex() >= 0
                             and capabilities(AgentCli(self.cli.currentText())).plan_mode)
        self.full.setChecked(data.get("autonomous") is True and not self.plan.isChecked())

    def _options(self):
        self.plan.setChecked(False)
        self.full.setChecked(False)
        self.effort.clear()
        if self.cli.currentIndex() < 0:
            self.plan.hide()
            self.form.setRowVisible(self.effort, False)
            return
        options = capabilities(AgentCli(self.cli.currentText()))
        self.effort.addItem(t("agent.default"))
        self.effort.addItems(options.effort_levels)
        self.form.setRowVisible(self.effort, bool(options.effort_levels))
        self.plan.setText(_plan_label(options))
        self.plan.setVisible(options.plan_mode)

    def accept(self):
        try:
            if self.profile:
                data = dict(name=self.name.text(), cli=self.cli.currentText(), model=self.model.text(),
                            effort=self.effort.currentText() if self.effort.currentIndex() > 0 else "",
                            plan_mode=self.plan.isChecked(), autonomous=self.full.isChecked(),
                            env=environment(self.env.toPlainText()))
                checked_profile(data)
            else:
                data = dict(main_dir=self.main.text(),
                            extra_dirs=[s for s in self.extra.toPlainText().split("\n") if s])
                parse_workspace(data)
        except ValueError as exc:
            self._invalid(exc)
            return
        self.data = data
        super().accept()


class EntryList(QWidget):
    def __init__(self, profile, entries):
        super().__init__()
        self.profile = profile
        self.entries = list(entries)
        self.changed = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        title = t("agent.profiles" if profile else "agent.workspaces")
        layout.addWidget(QLabel(title))
        self.items = QListWidget()
        self.items.setAccessibleName(title)
        self.items.setMinimumHeight(78)
        self.items.setMaximumHeight(125)
        layout.addWidget(self.items)
        self.error = _notice("error")
        layout.addWidget(self.error)
        row = QHBoxLayout()
        layout.addLayout(row)
        add = QPushButton(t("agent.add"))
        self.edit = QPushButton(t("agent.edit"))
        self.delete = QPushButton(t("agent.delete"))
        for button in (add, self.edit, self.delete):
            row.addWidget(button)
        add.clicked.connect(lambda: self._open(-1))
        self.edit.clicked.connect(lambda: self._open(self.items.currentRow()))
        self.items.itemActivated.connect(lambda: self._open(self.items.currentRow()))
        self.delete.clicked.connect(self._delete)
        self.items.currentRowChanged.connect(self._select)
        self._refresh(0)

    def _select(self, row):
        self.edit.setEnabled(row >= 0)
        self.delete.setEnabled(row >= 0)
        _show(self.error, self.items.item(row).data(Qt.ItemDataRole.UserRole) if row >= 0 else "")

    def _refresh(self, row):
        self.items.clear()
        for data in self.entries:
            reason = ""
            try:
                title = _describe((checked_profile if self.profile else parse_workspace)(data))
            except ValueError as exc:
                reason = _reason(exc)
                title = "⚠ " + reason
            self.items.addItem(title)
            self.items.item(self.items.count() - 1).setData(Qt.ItemDataRole.UserRole, reason)
        self.items.setCurrentRow(min(row, len(self.entries) - 1))
        self._select(self.items.currentRow())

    def _open(self, row):
        editor = EntryEditor(self.profile, self.entries[row] if row >= 0 else {}, self)
        if editor.exec():
            if row < 0:
                row = len(self.entries)
                self.entries.append(editor.data)
            else:
                self.entries[row] = editor.data
            self.changed = True
            self._refresh(row)
        editor.deleteLater()

    def _delete(self):
        row = self.items.currentRow()
        if row >= 0:
            self.entries.pop(row)
            self.changed = True
            self._refresh(row)


class AgentSettings(QWidget):
    def __init__(self, config):
        super().__init__()
        settings = FeatureSettings.from_config(config)
        layout = QVBoxLayout(self)
        self.workspaces = EntryList(False, settings.agent_workspaces)
        self.profiles = EntryList(True, settings.agent_profiles)
        layout.addWidget(self.workspaces)
        layout.addWidget(self.profiles)
        layout.addStretch()

    def apply_to(self, draft):
        if self.workspaces.changed:
            draft.set_feature("agent_workspaces", self.workspaces.entries)
        if self.profiles.changed:
            draft.set_feature("agent_profiles", self.profiles.entries)


class AgentDialog(QDialog):
    def __init__(self, config, prompt="", parent=None):
        super().__init__(parent)
        self.setObjectName("appDialog")
        self.setWindowTitle(t("agent.launch"))
        self.resize(620, 560)
        layout = QVBoxLayout(self)
        intro = QLabel(t("agent.copy_only"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        layout.addLayout(form)
        self.workspace = QComboBox()
        self.profile = QComboBox()
        for combo in (self.workspace, self.profile):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(12)
        self.workspace_error = _notice("error")
        self.profile_error = _notice("error")
        form.addRow(t("agent.workspace"), self.workspace)
        form.addRow(self.workspace_error)
        form.addRow(t("agent.profile"), self.profile)
        form.addRow(self.profile_error)
        self.warning = _notice("error")
        font = self.warning.font()
        font.setBold(True)
        self.warning.setFont(font)
        layout.addWidget(self.warning)
        self.extra = QCheckBox(t("agent.extra"))
        layout.addWidget(self.extra)
        self.explanation = _notice()
        layout.addWidget(self.explanation)
        self.extra_error = _notice("error")
        layout.addWidget(self.extra_error)
        self.prompt = _lines(prompt)
        self.prompt_label = QLabel()
        self.prompt_label.setBuddy(self.prompt)
        self.prompt_label.setWordWrap(True)
        layout.addWidget(self.prompt_label)
        layout.addWidget(self.prompt)
        self.error = _notice("error")
        layout.addWidget(self.error)
        self.env = _lines()
        self.env.setReadOnly(True)
        self.env.setAccessibleName(t("agent.env"))
        self.env.setMaximumHeight(74)
        layout.addWidget(self.env)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setAccessibleName(t("agent.command"))
        self.preview.setTabChangesFocus(True)
        layout.addWidget(QLabel(t("agent.command")))
        layout.addWidget(self.preview, 1)
        self.status = _notice("success")
        layout.addWidget(self.status)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.settings = QPushButton(t("agent.manage"))
        row.addWidget(self.settings)
        row.addStretch()
        self.copy_prompt = QPushButton(t("agent.copy_prompt"))
        self.copy = QPushButton(t("agent.copy"))
        self.copy.setObjectName("primaryAction")
        self.copy.setDefault(True)
        row.addWidget(self.copy_prompt)
        row.addWidget(self.copy)
        self.copy.clicked.connect(lambda: self._copy(self.line))
        self.copy_prompt.clicked.connect(lambda: self._copy(self.prompt.toPlainText()))
        self.include_extra = True
        self.reload(config)
        self.workspace.currentIndexChanged.connect(self._workspace_changed)
        self.profile.currentIndexChanged.connect(self._select)
        self.extra.toggled.connect(self._toggle_extra)
        self.prompt.textChanged.connect(self._render)

    def reload(self, config):
        settings = FeatureSettings.from_config(config)
        for combo, entries, parse in (
            (self.workspace, settings.agent_workspaces, parse_workspace),
            (self.profile, settings.agent_profiles, checked_profile),
        ):
            previous = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for data in entries:
                try:
                    entry = parse(data)
                except ValueError as exc:
                    combo.addItem("⚠ " + _reason(exc), None)
                else:
                    combo.addItem(_describe(entry), entry)
                    if entry == previous:
                        combo.setCurrentIndex(combo.count() - 1)
            combo.blockSignals(False)
        self._select()

    def _workspace_changed(self):
        self.include_extra = True
        self._select()

    def _toggle_extra(self, enabled):
        self.include_extra = enabled
        self._render()

    def _select(self):
        workspace = self.workspace.currentData()
        profile = self.profile.currentData()
        for combo, label in ((self.workspace, self.workspace_error), (self.profile, self.profile_error)):
            _show(label, "" if combo.currentData() else combo.currentText() or t("agent.missing"))
        options = capabilities(profile.cli) if profile else None
        separate = options is not None and not options.prompt
        self.prompt_label.setText(t("agent.separate" if separate else "agent.prompt"))
        self.copy_prompt.setVisible(separate)
        _show(self.warning, "⚠ " + t("agent.danger") if profile and profile.autonomous else "")
        env = profile.env if profile else {}
        self.env.setVisible(bool(env))
        self.env.setPlainText(t("agent.env") + "\n" + "\n".join(f"{k}={v}" for k, v in env.items()))
        extras = workspace.extra_dirs if workspace else ()
        reason = ""
        if options and not options.extra_dirs:
            reason = t("agent.unsupported")
        elif options and profile.plan_mode and options.extra_dirs_writable:
            reason = t("agent.locked")
        self.extra.setVisible(bool(extras))
        self.extra.setEnabled(bool(options and not reason))
        self.extra.blockSignals(True)
        self.extra.setChecked(bool(extras and options and not reason and self.include_extra))
        self.extra.blockSignals(False)
        if extras and options and options.extra_dirs_writable and not reason:
            reason = t("agent.writable")
        _show(self.explanation, reason if extras else "")
        self._render()

    def _render(self):
        self.line = ""
        _show(self.status, "")
        _show(self.error, "")
        _show(self.extra_error, "")
        workspace = self.workspace.currentData()
        profile = self.profile.currentData()
        prompt = self.prompt.toPlainText()
        self.copy_prompt.setEnabled(bool(prompt))
        if workspace and profile:
            if not self.extra.isChecked():
                workspace = Workspace(workspace.main_dir)
            try:
                argv = build_argv(profile, workspace, prompt if capabilities(profile.cli).prompt else None)
                self.line = to_shell_line(argv, cwd=workspace.main_dir, env=profile.env)
            except ValueError as exc:
                target = self.extra_error if str(exc) == "Gemini splits directory names at commas" else self.error
                _show(target, _reason(exc))
        self.preview.setPlainText(self.line)
        self.copy.setEnabled(bool(self.line))

    def _copy(self, text):
        if text:
            QApplication.clipboard().setText(text)
            _show(self.status, t("agent.copied"))
