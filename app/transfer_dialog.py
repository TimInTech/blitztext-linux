"""File selection and confirmation for portable settings."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QLabel, QMessageBox, QTextEdit, QVBoxLayout,
)

from app.config import BlitztextConfig
from app.feature_settings import FeatureSettings
from app.i18n import t
from app.settings_transfer import (
    ImportPreview, SettingsImportError, apply_import, export_settings, preview_import, read_import, write_export,
)
from app.snippets import looks_secret


def transfer_folder(config: BlitztextConfig) -> Path:
    vault = FeatureSettings.from_config(config).collections_vault_dir.strip()
    if vault:
        return Path(vault).expanduser() / FeatureSettings.from_config(config).collections_vault_subdir
    return Path.home() / "Blitztext-Notizen"


_LABELS = {
    "backend": "settings.transcription_backend.label",
    "model": "settings.whisper_model.label",
    "llm_provider": "settings.llm_provider.label",
    "llm_base_url": "settings.base_url.label",
    "llm_model": "settings.llm_model.label",
    "openai_api_key_env": "settings.api_key_env.label",
    "language": "settings.language.label",
    "ui_language": "settings.ui_language.label",
    "transcription_hotkey": "settings.record_key.label",
    "hotkey_mode": "settings.hotkey_mode.label",
    "notes_folder": "settings.notes_folder.label",
    "audio_device": "settings.audio_device.label",
    "features.agent_profiles": "transfer.profiles",
    "features.agent_workspaces": "transfer.workspaces",
}


def _display(value) -> str:
    if value is None:
        return t("transfer.derived")
    # JSON quotes make line breaks and whitespace in settings visible.
    return escape(json.dumps(value, ensure_ascii=False))


def _old_value(change) -> str:
    value = change.old
    if change.key == "features.agent_profiles" and isinstance(value, list):
        # A local profile can contain plaintext environment secrets.
        value = [{**p, "env": list(p["env"])} if isinstance(p, dict)
                 and isinstance(p.get("env"), dict) else p for p in value]
    raw = json.dumps(value, ensure_ascii=False)
    if looks_secret(raw) or (change.key.endswith("_env") and len(raw) > 50):
        return t("transfer.hidden")
    return _display(value)


def _warnings(profiles: list) -> list[str]:
    warnings = []
    for profile in profiles:
        flags = []
        if profile.get("autonomous"):
            flags.append(t("transfer.autonomous"))
        if profile.get("env"):
            flags.append(t("transfer.env"))
        if flags:
            warnings.append(t("transfer.profile").format(
                name=_display(profile.get("name", "?")), flags=", ".join(flags)
            ))
    return warnings


class TransferPreviewDialog(QDialog):
    def __init__(self, preview: ImportPreview, omitted: list, parent):
        super().__init__(parent)
        self.setObjectName("appDialog")
        self.setWindowTitle(t("transfer.preview"))
        self.resize(650, 500)
        layout = QVBoxLayout(self)
        hint = QLabel(t("transfer.review"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName(t("transfer.preview"))
        layout.addWidget(self.details)
        sections = []
        profiles = next((c.new for c in preview if c.key == "features.agent_profiles"), [])
        flags = []
        if any(p.get("autonomous") for p in profiles):
            flags.append(t("transfer.autonomous"))
        if any(p.get("env") for p in profiles):
            flags.append(t("transfer.env"))
        if flags:
            alert = QLabel("⚠ " + t("transfer.profiles") + " · " + " · ".join(flags))
            alert.setProperty("status", "warning")
            alert.setWordWrap(True)
            layout.addWidget(alert)
        for kind in ("connection", "agent", "normal"):
            changes = [c for c in preview if c.kind == kind]
            if not changes:
                continue
            sections.append(f"<h3>{t('transfer.' + kind)}</h3>")
            for change in changes:
                if change.key == "features.agent_profiles":
                    sections.extend(f"<p><b>⚠ {w}</b></p>" for w in _warnings(change.new))
                label = t(_LABELS[change.key]).rstrip(":") if change.key in _LABELS else change.key
                sections.append(f"<p><b>{label}</b><br>{_old_value(change)} → {_display(change.new)}</p>")
                if change.key == "model" and change.new not in ("tiny", "base"):
                    sections.append(t("transfer.model_hint").format(model=change.new))
        if not preview:
            sections.append(t("transfer.same"))
        for title, names in (("transfer.skipped", preview.skipped), ("transfer.omitted", omitted)):
            if names:
                sections.append(f"<h3>{t(title)}</h3>" + ", ".join(escape(n) for n in names))
        self.details.setHtml("".join(sections))

        self.connections = QCheckBox(t("transfer.confirm"), self)
        self.agents = QCheckBox(t("transfer.confirm_agent"), self)
        has_connections = any(c.kind == "connection" for c in preview)
        has_agents = any(c.kind == "agent" for c in preview)
        self.connections.setVisible(has_connections)
        self.agents.setVisible(has_agents)
        if has_connections:
            warning = QLabel(t("transfer.risk"))
            warning.setProperty("status", "warning")
            warning.setWordWrap(True)
            layout.addWidget(warning)
            layout.addWidget(self.connections)
        if has_agents:
            layout.addWidget(self.agents)
        buttons = QDialogButtonBox()
        self.apply_button = buttons.addButton(t("transfer.apply"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.apply_button.setObjectName("primaryAction")
        self._has_normal = any(c.kind == "normal" for c in preview)
        self.apply_button.setEnabled(self._has_normal)
        self.connections.toggled.connect(self._update_apply)
        self.agents.toggled.connect(self._update_apply)
        cancel = buttons.addButton(t("button.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        cancel.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_apply(self) -> None:
        self.apply_button.setEnabled(
            self._has_normal or self.connections.isChecked() or self.agents.isChecked()
        )


def export_file(parent, config: BlitztextConfig) -> None:
    try:
        folder = transfer_folder(config)
        filename, _ = QFileDialog.getSaveFileName(
            parent, t("transfer.export"), str(folder / "Blitztext.json"), "JSON (*.json)"
        )
        if not filename:
            return
        data = export_settings(config)
        write_export(data, Path(filename), config.config_dir)
    except (OSError, RuntimeError, ValueError, OverflowError):
        QMessageBox.warning(parent, t("transfer.export"), t("transfer.export_error"))
        return
    message = t("transfer.saved")
    if data["omitted"]:
        message += "\n\n" + t("transfer.omitted") + "\n" + ", ".join(data["omitted"])
    QMessageBox.information(parent, t("transfer.export"), message)


def import_file(parent, config: BlitztextConfig) -> bool:
    try:
        filename, _ = QFileDialog.getOpenFileName(
            parent, t("transfer.import"), str(transfer_folder(config)), "JSON (*.json)"
        )
        if not filename:
            return False
        data = read_import(Path(filename))
        preview = preview_import(config, data)
        omitted = data.get("omitted", [])
        if not isinstance(omitted, list) or not all(isinstance(n, str) for n in omitted):
            raise SettingsImportError("invalid omitted fields")
        dialog = TransferPreviewDialog(preview, omitted, parent)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        result = apply_import(config, data, include_connections=dialog.connections.isChecked(),
                              include_agents=dialog.agents.isChecked(), expected=preview)
        return result.backup is not None
    except (OSError, RuntimeError, ValueError, OverflowError):
        QMessageBox.warning(parent, t("transfer.import"), t("transfer.import_error"))
        return False
