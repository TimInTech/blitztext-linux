"""Collections editor window and storage settings widget for Blitztext Linux."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QDesktopServices, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app import theme
from app.feature_settings import FeatureSettings
from app.i18n import t
from app.note_collections import CollectionConflict, CollectionStore, store_from_settings

logger = logging.getLogger("blitztext.collections_ui")


def _resolved_dir(raw: str) -> Path:
    return Path.home() / os.path.expanduser(raw.strip())


def is_valid_relative_subpath(raw: str) -> bool:
    """Return True for an empty string (uses default) or a relative path without '..'."""
    text = raw.strip()
    if not text:
        return True
    path = Path(text)
    return not path.is_absolute() and ".." not in path.parts


def vault_folder_missing(settings: FeatureSettings) -> bool:
    """Return True when vault mode is active and the vault root does not exist."""
    if settings.collections_backend != "vault" or not settings.collections_vault_dir.strip():
        return False
    return not _resolved_dir(settings.collections_vault_dir).is_dir()


class CollectionsSettingsSection(QFrame):
    """Storage settings section for named collections inside SettingsDialog."""

    def __init__(self, config, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self.setObjectName("sectionSurface")
        settings = FeatureSettings.from_config(config)
        raw_features = config.features if hasattr(config, "features") else {}
        raw_backend = raw_features.get("collections_backend", settings.collections_backend)
        if raw_backend not in ("local", "vault"):
            raw_backend = settings.collections_backend

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 10, 12, 12)
        outer.setSpacing(8)

        title = QLabel(t("collection.settings.group"), self)
        title.setProperty("role", "group")
        outer.addWidget(title)

        self._form = QFormLayout()
        self._form.setVerticalSpacing(8)
        self._form.setHorizontalSpacing(12)
        self._form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self._form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.combo_backend = QComboBox(self)
        self.combo_backend.addItem(t("collection.settings.backend.local"), "local")
        self.combo_backend.addItem(t("collection.settings.backend.vault"), "vault")
        backend_index = self.combo_backend.findData(raw_backend)
        self.combo_backend.setCurrentIndex(backend_index if backend_index >= 0 else 0)
        self._form.addRow(t("collection.settings.backend.label"), self.combo_backend)

        self._local_row = QWidget(self)
        self._local_row.setObjectName("transparentBox")
        local_layout = QHBoxLayout(self._local_row)
        local_layout.setContentsMargins(0, 0, 0, 0)
        local_layout.setSpacing(6)
        self.edit_local_dir = QLineEdit(self._local_row)
        self.edit_local_dir.setText(settings.collections_local_dir)
        self.edit_local_dir.setPlaceholderText(FeatureSettings().collections_local_dir)
        self.btn_browse_local = QPushButton(t("collection.settings.vault_dir.browse"), self._local_row)
        self.btn_browse_local.clicked.connect(self._browse_local_dir)
        local_layout.addWidget(self.edit_local_dir, 1)
        local_layout.addWidget(self.btn_browse_local)
        self._form.addRow(t("collection.settings.local_dir.label"), self._local_row)

        self._vault_row = QWidget(self)
        self._vault_row.setObjectName("transparentBox")
        vault_layout = QHBoxLayout(self._vault_row)
        vault_layout.setContentsMargins(0, 0, 0, 0)
        vault_layout.setSpacing(6)
        self.edit_vault_dir = QLineEdit(self._vault_row)
        self.edit_vault_dir.setText(settings.collections_vault_dir)
        self.edit_vault_dir.setPlaceholderText(t("collection.settings.vault_dir.placeholder"))
        self.btn_browse_vault = QPushButton(t("collection.settings.vault_dir.browse"), self._vault_row)
        self.btn_browse_vault.clicked.connect(self._browse_vault_dir)
        vault_layout.addWidget(self.edit_vault_dir, 1)
        vault_layout.addWidget(self.btn_browse_vault)
        self._form.addRow(t("collection.settings.vault_dir.label"), self._vault_row)

        self.lbl_vault_warning = QLabel(t("collection.settings.vault_dir.missing"), self)
        self.lbl_vault_warning.setWordWrap(True)
        theme.set_status_role(self.lbl_vault_warning, "warning")
        self._form.addRow(self.lbl_vault_warning)

        self.edit_vault_subdir = QLineEdit(self)
        self.edit_vault_subdir.setText(settings.collections_vault_subdir)
        self.edit_vault_subdir.setPlaceholderText(FeatureSettings().collections_vault_subdir)
        self._form.addRow(t("collection.settings.vault_subdir.label"), self.edit_vault_subdir)

        outer.addLayout(self._form)

        self.combo_backend.currentIndexChanged.connect(self._sync_visibility)
        self.edit_vault_dir.textChanged.connect(self._refresh_vault_warning)
        self._sync_visibility()

    def _browse_local_dir(self) -> None:
        start = self.edit_local_dir.text().strip() or FeatureSettings().collections_local_dir
        chosen = QFileDialog.getExistingDirectory(
            self, t("collection.settings.local_dir.dialog_title"), os.path.expanduser(start)
        )
        if chosen:
            self.edit_local_dir.setText(chosen)

    def _browse_vault_dir(self) -> None:
        start = self.edit_vault_dir.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self, t("collection.settings.vault_dir.dialog_title"), os.path.expanduser(start)
        )
        if chosen:
            self.edit_vault_dir.setText(chosen)

    def _sync_visibility(self) -> None:
        vault = self.combo_backend.currentData() == "vault"
        self._form.setRowVisible(self._local_row, not vault)
        self._form.setRowVisible(self._vault_row, vault)
        self._form.setRowVisible(self.edit_vault_subdir, vault)
        self._refresh_vault_warning()

    def _refresh_vault_warning(self) -> None:
        vault = self.combo_backend.currentData() == "vault"
        vault_dir = self.edit_vault_dir.text().strip()
        missing = vault and bool(vault_dir) and not _resolved_dir(vault_dir).is_dir()
        self._form.setRowVisible(self.lbl_vault_warning, missing)

    def validate(self) -> Optional[str]:
        """Validate user input before persisting; return error text or None."""
        backend = self.combo_backend.currentData()
        if backend == "vault":
            if not self.edit_vault_dir.text().strip():
                self.edit_vault_dir.setFocus()
                return t("collection.settings.vault_dir.required")
            if not is_valid_relative_subpath(self.edit_vault_subdir.text()):
                self.edit_vault_subdir.setFocus()
                return t("collection.settings.vault_subdir.invalid")
        return None

    def apply_to(self, draft) -> None:
        """Write validated collection settings onto a BlitztextConfig draft."""
        defaults = FeatureSettings()
        backend = self.combo_backend.currentData()
        if backend not in ("local", "vault"):
            backend = "local"
        local_dir = self.edit_local_dir.text().strip() or defaults.collections_local_dir
        vault_dir = self.edit_vault_dir.text().strip()
        subdir_raw = self.edit_vault_subdir.text().strip()
        vault_subdir = (
            Path(subdir_raw).as_posix()
            if subdir_raw and is_valid_relative_subpath(subdir_raw)
            else defaults.collections_vault_subdir
        )
        draft.set_feature("collections_backend", backend)
        draft.set_feature("collections_local_dir", local_dir)
        draft.set_feature("collections_vault_dir", vault_dir)
        draft.set_feature("collections_vault_subdir", vault_subdir)


class CollectionsWindow(QWidget):
    """In-app editor for named dictation collections with conflict handling."""

    use_as_prompt_requested = pyqtSignal(str)
    use_in_compose_requested = pyqtSignal(str)
    active_collection_changed = pyqtSignal(str)

    def __init__(self, config, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._current_name: Optional[str] = None
        # Exact text returned by store.read() or written by the last store.write().
        self._loaded_text: Optional[str] = None
        # Editor text right after load/save so CRLF normalization does not look dirty.
        self._loaded_editor_text: str = ""
        self._loading = False
        self._switching = False

        self.setObjectName("appWindow")
        self.setWindowTitle(t("collection.window.title"))
        self.resize(760, 520)
        self._setup_ui()
        self.reload_collections()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        root.addWidget(splitter, 1)

        # Left pane: collection list and list actions.
        left = QFrame(splitter)
        left.setObjectName("sectionSurface")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)

        left_header = QHBoxLayout()
        self._list_title = QLabel(t("collection.list.title"), left)
        self._list_title.setProperty("role", "group")
        left_header.addWidget(self._list_title, 1)
        self._backend_label = QLabel("", left)
        self._backend_label.setProperty("role", "muted")
        left_header.addWidget(self._backend_label)
        left_layout.addLayout(left_header)

        self._list = QListWidget(left)
        self._list.setMinimumWidth(190)
        self._list.currentItemChanged.connect(self._on_list_selection_changed)
        left_layout.addWidget(self._list, 1)

        list_actions_top = QHBoxLayout()
        list_actions_top.setSpacing(6)
        self._btn_new = QPushButton(t("collection.button.new"), left)
        self._btn_new.clicked.connect(lambda _c=False: self.create_collection())
        self._btn_rename = QPushButton(t("collection.button.rename"), left)
        self._btn_rename.clicked.connect(lambda _c=False: self.rename_current())
        list_actions_top.addWidget(self._btn_new)
        list_actions_top.addWidget(self._btn_rename)
        left_layout.addLayout(list_actions_top)

        list_actions_bottom = QHBoxLayout()
        list_actions_bottom.setSpacing(6)
        self._btn_set_active = QPushButton(t("collection.button.set_active"), left)
        self._btn_set_active.clicked.connect(self._on_set_active_clicked)
        self._btn_refresh = QPushButton(t("collection.button.refresh"), left)
        self._btn_refresh.clicked.connect(self._on_refresh_clicked)
        list_actions_bottom.addWidget(self._btn_set_active)
        list_actions_bottom.addWidget(self._btn_refresh)
        left_layout.addLayout(list_actions_bottom)

        # Right pane: collection editor and actions.
        right = QFrame(splitter)
        right.setObjectName("sectionSurface")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(12, 10, 12, 10)
        right_layout.setSpacing(8)

        self._header_label = QLabel(t("collection.editor.empty_heading"), right)
        self._header_label.setProperty("role", "title")
        right_layout.addWidget(self._header_label)

        action_bar = QHBoxLayout()
        action_bar.setSpacing(6)
        self._btn_save = QPushButton(t("collection.button.save"), right)
        self._btn_save.setObjectName("primaryAction")
        self._btn_save.clicked.connect(lambda _c=False: self.save_current())
        action_bar.addWidget(self._btn_save)

        self._btn_obsidian = QPushButton(t("collection.button.obsidian"), right)
        self._btn_obsidian.clicked.connect(lambda _c=False: self.open_in_obsidian())
        action_bar.addWidget(self._btn_obsidian)

        action_bar.addStretch(1)

        self._btn_use_as_prompt = QPushButton(t("collection.button.use_as_prompt"), right)
        self._btn_use_as_prompt.clicked.connect(lambda _c=False: self.use_as_prompt())
        action_bar.addWidget(self._btn_use_as_prompt)

        self._btn_compose = QPushButton(t("collection.button.use_in_compose"), right)
        self._btn_compose.clicked.connect(lambda _c=False: self.use_in_compose())
        action_bar.addWidget(self._btn_compose)
        right_layout.addLayout(action_bar)

        self._editor = QPlainTextEdit(right)
        self._editor.setPlaceholderText(t("collection.editor.placeholder"))
        self._editor.textChanged.connect(self._on_editor_text_changed)
        right_layout.addWidget(self._editor, 1)

        self._status_label = QLabel("", right)
        self._status_label.setWordWrap(True)
        right_layout.addWidget(self._status_label)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        self._save_shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        self._save_shortcut.activated.connect(self._on_save_shortcut)

    def _on_save_shortcut(self) -> None:
        if self.is_dirty:
            self.save_current()

    # -- properties -------------------------------------------------------
    @property
    def current_collection(self) -> Optional[str]:
        return self._current_name

    @property
    def is_dirty(self) -> bool:
        return bool(self._current_name) and self._editor.toPlainText() != self._loaded_editor_text

    # -- store helpers ----------------------------------------------------
    def _settings(self) -> FeatureSettings:
        return FeatureSettings.from_config(self._config)

    def _open_store(self, *, show_dialog: bool = False) -> Optional[CollectionStore]:
        settings = self._settings()
        try:
            return store_from_settings(settings)
        except FileNotFoundError:
            self._handle_missing_vault(settings, show_dialog=show_dialog)
            return None
        except OSError as exc:
            msg = t("collection.error.read_failed").format(error=exc)
            self.show_status(msg, "error")
            if show_dialog:
                QMessageBox.warning(self, t("collection.window.title"), msg)
            return None

    def _handle_missing_vault(self, settings: FeatureSettings, *, show_dialog: bool = False) -> None:
        path = settings.collections_vault_dir or ""
        msg = t("collection.error.vault_missing").format(path=path)
        self.show_status(msg, "error")
        if show_dialog:
            QMessageBox.warning(self, t("collection.error.vault_missing_title"), msg)

    # -- UI state sync ----------------------------------------------------
    def show_status(self, message: str, role: str = "") -> None:
        self._status_label.setText(message)
        theme.set_status_role(self._status_label, role)

    def _sync_backend_controls(self) -> None:
        settings = self._settings()
        is_vault = settings.collections_backend == "vault"
        self._backend_label.setText(
            t("collection.backend.vault" if is_vault else "collection.backend.local")
        )
        self._btn_obsidian.setVisible(is_vault)
        self._sync_action_states()

    def _sync_action_states(self) -> None:
        has_selection = bool(self._current_name)
        active_name = self._settings().active_collection.strip()
        is_active = has_selection and self._current_name == active_name
        self._btn_rename.setEnabled(has_selection)
        self._btn_set_active.setEnabled(has_selection and not is_active)
        self._btn_set_active.setText(
            t("collection.button.active" if is_active else "collection.button.set_active")
        )
        self._btn_save.setEnabled(has_selection and self.is_dirty)
        self._btn_obsidian.setEnabled(has_selection and self._settings().collections_backend == "vault")
        self._btn_use_as_prompt.setEnabled(has_selection)
        self._btn_compose.setEnabled(has_selection)
        self._editor.setEnabled(has_selection)
        if self._current_name:
            suffix = " *" if self.is_dirty else ""
            self._header_label.setText(f"{self._current_name}{suffix}")
        else:
            self._header_label.setText(t("collection.editor.empty_heading"))

    def _on_editor_text_changed(self) -> None:
        if not self._loading:
            self._sync_action_states()

    def _format_list_label(self, name: str, active_name: str) -> str:
        if active_name and name == active_name:
            return t("collection.list.active_badge").format(name=name)
        return name

    def _select_list_name(self, name: Optional[str]) -> None:
        self._list.blockSignals(True)
        try:
            if not name:
                self._list.setCurrentRow(-1)
                return
            for row in range(self._list.count()):
                item = self._list.item(row)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == name:
                    self._list.setCurrentRow(row)
                    return
            self._list.setCurrentRow(-1)
        finally:
            self._list.blockSignals(False)

    # -- loading and refreshing -------------------------------------------
    def reload_collections(self, select: Optional[str] = None) -> bool:
        """Reload the collection list from the configured store."""
        self._sync_backend_controls()
        store = self._open_store(show_dialog=False)
        if store is None:
            self._list.blockSignals(True)
            self._list.clear()
            self._list.blockSignals(False)
            if not self.is_dirty:
                self._clear_editor()
            self._sync_action_states()
            return False

        try:
            items = store.list()
        except FileNotFoundError:
            self._handle_missing_vault(self._settings(), show_dialog=False)
            return False
        except OSError as exc:
            self.show_status(t("collection.error.read_failed").format(error=exc), "error")
            return False

        active_name = self._settings().active_collection.strip()
        names = [col.name for col in items]

        self._list.blockSignals(True)
        self._list.clear()
        for col in items:
            item = QListWidgetItem(self._format_list_label(col.name, active_name))
            item.setData(Qt.ItemDataRole.UserRole, col.name)
            self._list.addItem(item)
        self._list.blockSignals(False)

        if self.is_dirty:
            if self._current_name and self._current_name in names:
                self._select_list_name(self._current_name)
            else:
                self._select_list_name(None)
            self._sync_action_states()
            return True

        target: Optional[str] = None
        if select and select in names:
            target = select
        elif self._current_name and self._current_name in names:
            target = self._current_name
        elif active_name and active_name in names:
            target = active_name
        elif names:
            target = names[0]

        if target is None:
            self._clear_editor()
            return True

        self._select_list_name(target)
        self._load_collection(store, target)
        return True

    def select_collection(self, name: str) -> bool:
        """Select and load ``name`` in the editor, prompting if edits are unsaved."""
        if name == self._current_name:
            self._select_list_name(name)
            return True
        if self.is_dirty and not self._confirm_discard_or_save():
            self._select_list_name(self._current_name)
            return False
        return self.reload_collections(select=name)

    def on_collection_appended(self, name: str) -> None:
        """Update the window when a dictation was appended to ``name``."""
        settings = self._settings()
        try:
            store = store_from_settings(settings)
            items = store.list()
        except (FileNotFoundError, OSError):
            return

        active_name = settings.active_collection.strip()
        self._list.blockSignals(True)
        self._list.clear()
        for col in items:
            item = QListWidgetItem(self._format_list_label(col.name, active_name))
            item.setData(Qt.ItemDataRole.UserRole, col.name)
            self._list.addItem(item)
        self._list.blockSignals(False)
        self._select_list_name(self._current_name)

        if self._current_name == name:
            if self.is_dirty:
                # Never overwrite unsaved edits; let save_current() detect the conflict.
                self.show_status(t("collection.status.external_change"), "warning")
            else:
                self._load_collection(store, name)
        elif self._current_name is None:
            self.reload_collections(select=name)
        self._sync_action_states()

    def _clear_editor(self) -> None:
        self._loading = True
        try:
            self._current_name = None
            self._loaded_text = None
            self._loaded_editor_text = ""
            self._editor.clear()
        finally:
            self._loading = False
        self._sync_action_states()

    def _load_collection(self, store: CollectionStore, name: str) -> bool:
        try:
            raw = store.read(name)
        except FileNotFoundError:
            settings = self._settings()
            if vault_folder_missing(settings):
                self._handle_missing_vault(settings, show_dialog=False)
            else:
                self.show_status(t("collection.error.read_failed").format(error=name), "error")
            return False
        except (ValueError, OSError) as exc:
            self.show_status(t("collection.error.read_failed").format(error=exc), "error")
            return False

        self._loading = True
        try:
            self._current_name = name
            self._loaded_text = raw
            self._editor.setPlainText(raw)
            self._loaded_editor_text = self._editor.toPlainText()
        finally:
            self._loading = False
        self.show_status("")
        self._sync_action_states()
        return True

    def _on_list_selection_changed(
        self,
        current: Optional[QListWidgetItem],
        previous: Optional[QListWidgetItem],
    ) -> None:
        if self._switching or current is None:
            return
        target = current.data(Qt.ItemDataRole.UserRole)
        if not isinstance(target, str) or target == self._current_name:
            return
        if self.is_dirty and not self._confirm_discard_or_save():
            self._switching = True
            try:
                self._select_list_name(self._current_name)
            finally:
                self._switching = False
            return
        store = self._open_store(show_dialog=True)
        if store is None or not self._load_collection(store, target):
            # Keep list and editor in sync when the target could not be loaded.
            self._switching = True
            try:
                self._select_list_name(self._current_name)
            finally:
                self._switching = False

    def _on_refresh_clicked(self) -> None:
        if self.is_dirty and not self._confirm_discard_or_save():
            return
        self.reload_collections(select=self._current_name)

    def _on_set_active_clicked(self) -> None:
        if not self._current_name:
            return
        self.active_collection_changed.emit(self._current_name)
        self.reload_collections(select=self._current_name)

    # -- create / rename --------------------------------------------------
    def create_collection(self, name: Optional[str] = None) -> Optional[str]:
        """Create a new collection and select it in the editor."""
        if name is None:
            entered, ok = QInputDialog.getText(
                self, t("collection.new.title"), t("collection.new.prompt")
            )
            if not ok:
                return None
            name = entered
        cleaned = name.strip()
        if not cleaned:
            return None
        if self.is_dirty and not self._confirm_discard_or_save():
            return None

        store = self._open_store(show_dialog=True)
        if store is None:
            return None
        try:
            created = store.get_or_create(cleaned)
        except FileNotFoundError:
            self._handle_missing_vault(self._settings(), show_dialog=True)
            return None
        except ValueError as exc:
            msg = t("collection.error.invalid_name").format(error=exc)
            self.show_status(msg, "error")
            QMessageBox.warning(self, t("collection.new.title"), msg)
            return None
        except OSError as exc:
            msg = t("collection.error.save_failed").format(error=exc)
            self.show_status(msg, "error")
            QMessageBox.warning(self, t("collection.new.title"), msg)
            return None

        self.reload_collections(select=created.name)
        self.show_status(t("collection.status.created").format(name=created.name), "success")
        return created.name

    def rename_current(self, new_name: Optional[str] = None) -> Optional[str]:
        """Rename the currently selected collection."""
        if not self._current_name:
            return None
        old_name = self._current_name
        if new_name is None:
            entered, ok = QInputDialog.getText(
                self,
                t("collection.rename.title"),
                t("collection.rename.prompt").format(name=old_name),
                text=old_name,
            )
            if not ok:
                return None
            new_name = entered
        cleaned = new_name.strip()
        if not cleaned or cleaned == old_name:
            return None
        if self.is_dirty and not self._confirm_discard_or_save():
            return None

        store = self._open_store(show_dialog=True)
        if store is None:
            return None
        try:
            renamed = store.rename(old_name, cleaned)
        except FileExistsError:
            msg = t("collection.error.exists").format(name=cleaned)
            self.show_status(msg, "error")
            QMessageBox.warning(self, t("collection.rename.title"), msg)
            return None
        except FileNotFoundError:
            settings = self._settings()
            if vault_folder_missing(settings):
                self._handle_missing_vault(settings, show_dialog=True)
            else:
                msg = t("collection.error.read_failed").format(error=old_name)
                self.show_status(msg, "error")
                QMessageBox.warning(self, t("collection.rename.title"), msg)
            return None
        except ValueError as exc:
            msg = t("collection.error.invalid_name").format(error=exc)
            self.show_status(msg, "error")
            QMessageBox.warning(self, t("collection.rename.title"), msg)
            return None
        except OSError as exc:
            msg = t("collection.error.save_failed").format(error=exc)
            self.show_status(msg, "error")
            QMessageBox.warning(self, t("collection.rename.title"), msg)
            return None

        was_active = self._settings().active_collection.strip() == old_name
        self._current_name = renamed.name
        if was_active:
            self.active_collection_changed.emit(renamed.name)
        self.reload_collections(select=renamed.name)
        self.show_status(t("collection.status.renamed").format(name=renamed.name), "success")
        return renamed.name

    # -- save and conflict resolution -------------------------------------
    def save_current(self) -> bool:
        """Save the active collection using expected=last read/written text."""
        if not self._current_name:
            return False
        store = self._open_store(show_dialog=True)
        if store is None:
            return False
        name = self._current_name
        new_text = self._editor.toPlainText()
        expected = self._loaded_text

        while True:
            try:
                store.write(name, new_text, expected=expected)
                self._loaded_text = new_text
                self._loaded_editor_text = self._editor.toPlainText()
                self._sync_action_states()
                self.show_status(t("collection.status.saved"), "success")
                return True
            except CollectionConflict as exc:
                choice = self._prompt_conflict(name, exc.current)
                if choice == "reload":
                    self._loading = True
                    try:
                        self._loaded_text = exc.current
                        self._editor.setPlainText(exc.current)
                        self._loaded_editor_text = self._editor.toPlainText()
                    finally:
                        self._loading = False
                    self._sync_action_states()
                    self.show_status(t("collection.status.reloaded"), "warning")
                    return False
                if choice == "keep":
                    # Retry with the latest disk snapshot; another concurrent edit
                    # raises CollectionConflict again instead of overwriting silently.
                    expected = exc.current
                    continue
                return False
            except FileNotFoundError:
                settings = self._settings()
                if vault_folder_missing(settings):
                    self._handle_missing_vault(settings, show_dialog=True)
                else:
                    msg = t("collection.error.save_failed").format(error=name)
                    self.show_status(msg, "error")
                    QMessageBox.warning(self, t("collection.window.title"), msg)
                return False
            except (ValueError, OSError) as exc:
                msg = t("collection.error.save_failed").format(error=exc)
                self.show_status(msg, "error")
                QMessageBox.warning(self, t("collection.window.title"), msg)
                return False

    def _prompt_conflict(self, name: str, _current_text: str) -> str:
        """Ask the user how to resolve a CollectionConflict."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(t("collection.conflict.title"))
        box.setText(t("collection.conflict.message").format(name=name))
        btn_reload = box.addButton(
            t("collection.conflict.reload"), QMessageBox.ButtonRole.AcceptRole
        )
        btn_keep = box.addButton(
            t("collection.conflict.keep_mine"), QMessageBox.ButtonRole.DestructiveRole
        )
        btn_cancel = box.addButton(
            t("button.cancel"), QMessageBox.ButtonRole.RejectRole
        )
        box.setDefaultButton(btn_cancel)
        box.setEscapeButton(btn_cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_reload:
            return "reload"
        if clicked is btn_keep:
            return "keep"
        return "cancel"

    def _confirm_discard_or_save(self) -> bool:
        """Return True when safe to leave the current dirty collection."""
        if not self.is_dirty or not self._current_name:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(t("collection.unsaved.title"))
        box.setText(t("collection.unsaved.message").format(name=self._current_name))
        btn_save = box.addButton(
            t("collection.unsaved.save"), QMessageBox.ButtonRole.AcceptRole
        )
        btn_discard = box.addButton(
            t("collection.unsaved.discard"), QMessageBox.ButtonRole.DestructiveRole
        )
        btn_cancel = box.addButton(
            t("button.cancel"), QMessageBox.ButtonRole.RejectRole
        )
        box.setDefaultButton(btn_save)
        box.setEscapeButton(btn_cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_save:
            return self.save_current()
        if clicked is btn_discard:
            if self._loaded_text is not None:
                self._loading = True
                try:
                    self._editor.setPlainText(self._loaded_text)
                    self._loaded_editor_text = self._editor.toPlainText()
                finally:
                    self._loading = False
            else:
                self._loaded_editor_text = self._editor.toPlainText()
            self._sync_action_states()
            return True
        return False

    # -- external actions -------------------------------------------------
    def open_in_obsidian(self) -> bool:
        """Open the selected collection in Obsidian (vault mode only)."""
        if not self._current_name:
            return False
        store = self._open_store(show_dialog=True)
        if store is None:
            return False
        try:
            uri = store.obsidian_uri(self._current_name)
        except ValueError as exc:
            msg = t("collection.error.invalid_name").format(error=exc)
            self.show_status(msg, "error")
            QMessageBox.warning(self, t("collection.window.title"), msg)
            return False
        if not uri:
            return False
        opened = QDesktopServices.openUrl(QUrl(uri))
        if not opened:
            path = store.root / f"{self._current_name}.md"
            msg = t("collection.error.obsidian_open_failed").format(path=path)
            self.show_status(msg, "warning")
            QMessageBox.warning(self, t("collection.window.title"), msg)
            return False
        return True

    def use_as_prompt(self) -> bool:
        """Emit the current collection text for the prompt window."""
        text = self._editor.toPlainText()
        if not text.strip():
            self.show_status(t("collection.status.empty_text"), "warning")
            return False
        self.use_as_prompt_requested.emit(text)
        return True

    def use_in_compose(self) -> bool:
        """Emit the current collection text for the compose text editor."""
        text = self._editor.toPlainText()
        if not text.strip():
            self.show_status(t("collection.status.empty_text"), "warning")
            return False
        self.use_in_compose_requested.emit(text)
        return True

    def retranslate_ui(self) -> None:
        self.setWindowTitle(t("collection.window.title"))
        self._list_title.setText(t("collection.list.title"))
        self._btn_new.setText(t("collection.button.new"))
        self._btn_rename.setText(t("collection.button.rename"))
        self._btn_refresh.setText(t("collection.button.refresh"))
        self._btn_save.setText(t("collection.button.save"))
        self._btn_obsidian.setText(t("collection.button.obsidian"))
        self._btn_use_as_prompt.setText(t("collection.button.use_as_prompt"))
        self._btn_compose.setText(t("collection.button.use_in_compose"))
        self._editor.setPlaceholderText(t("collection.editor.placeholder"))
        self._sync_backend_controls()
        active_name = self._settings().active_collection.strip()
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item is not None:
                name = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(name, str):
                    item.setText(self._format_list_label(name, active_name))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self.is_dirty and not self._confirm_discard_or_save():
            event.ignore()
            return
        super().closeEvent(event)
