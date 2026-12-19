"""One copy-only commands menu for the main window and tray."""
from pathlib import Path

from PyQt6.QtWidgets import QApplication, QMenu

from app.feature_settings import FeatureSettings
from app.i18n import t
from app.snippets import default_local_path, ensure_local_default, load_snippets


def _source(settings: FeatureSettings) -> Path:
    if settings.snippets_source == "vault" and settings.collections_vault_dir.strip():
        root = Path(settings.collections_vault_dir).expanduser().resolve()
        source = (root / settings.snippets_vault_file).resolve()
        if source.is_relative_to(root) and source.is_file():
            return source
    return ensure_local_default(default_local_path())


class SnippetMenu(QMenu):
    def __init__(self, controller, parent):
        super().__init__(t("snippet.menu"), parent)
        self.controller = controller
        self.addAction(t("snippet.empty")).setEnabled(False)
        self.setToolTipsVisible(True)
        self.aboutToShow.connect(self.refresh)

    def refresh(self):
        for action in self.actions():
            if action.menu():
                action.menu().deleteLater()
        self.clear()
        settings = FeatureSettings.from_config(getattr(self.controller, "config", None))
        try:
            snippets = load_snippets(_source(settings))
        except (OSError, RuntimeError, ValueError):
            self.addAction(t("snippet.error")).setEnabled(False)
            return
        groups = {"": self}
        for item in snippets:
            if item.group not in groups:
                groups[item.group] = self.addMenu(item.group.replace("&", "&&"))
                groups[item.group].setToolTipsVisible(True)
            action = groups[item.group].addAction(item.title.replace("&", "&&"))
            action.setToolTip(item.command)
            action.triggered.connect(
                lambda checked=False, command=item.command: QApplication.clipboard().setText(command)
            )
        if not snippets:
            self.addAction(t("snippet.empty")).setEnabled(False)
        if snippets.skipped_secrets or snippets.skipped_invalid:
            self.addSeparator()
            for key, count in (("snippet.secret", snippets.skipped_secrets),
                               ("snippet.invalid", snippets.skipped_invalid)):
                if count:
                    self.addAction(t(key).format(count=count)).setEnabled(False)
