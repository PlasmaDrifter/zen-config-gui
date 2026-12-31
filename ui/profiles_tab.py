"""profiles.ini management tab for switching defaults, renaming, and transferring profiles."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.backup import (
    atomic_write_text,
    backup_root_for_dir,
    create_backup,
    list_backups,
    restore_backup,
)
from core.diffing import build_file_change
from core.models import ProfilesIniDocument, ProfileStatus
from core.profiles import (
    launch_profile,
    register_profile_folder,
    rename_profile,
    set_default_profile,
    update_profile_path,
)
from ui.diff_dialog import BackupRestoreDialog, DiffPreviewDialog


class ProfilesTab(QWidget):
    """Manages profiles.ini entries with diff previews and automatic backups."""

    profiles_changed = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._doc: ProfilesIniDocument | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        self._stale_banner = QFrame()
        self._stale_banner.setObjectName("BannerWarning")
        stale_layout = QHBoxLayout(self._stale_banner)
        stale_layout.setContentsMargins(10, 8, 10, 8)
        self._stale_label = QLabel()
        self._stale_label.setTextFormat(Qt.TextFormat.PlainText)
        self._stale_label.setWordWrap(True)
        stale_layout.addWidget(self._stale_label)
        self._stale_banner.setVisible(False)
        layout.addWidget(self._stale_banner)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["Section", "Name", "Path", "Default", "Install Defaults", "Status"]
        )
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        vheader = self._table.verticalHeader()
        if vheader is not None:
            vheader.setVisible(False)
        header = self._table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self._table, stretch=1)

        opts_row = QHBoxLayout()
        self._update_installs_cb = QCheckBox("Update live [Install*] defaults when setting default")
        self._update_installs_cb.setChecked(True)
        opts_row.addWidget(self._update_installs_cb)
        opts_row.addStretch(1)
        layout.addLayout(opts_row)

        btn_row = QHBoxLayout()
        self._set_default_btn = QPushButton("Set as Default")
        self._set_default_btn.setObjectName("PrimaryButton")
        self._set_default_btn.clicked.connect(self._on_set_default)
        self._rename_btn = QPushButton("Rename")
        self._rename_btn.clicked.connect(self._on_rename)
        self._repoint_btn = QPushButton("Repoint Folder...")
        self._repoint_btn.clicked.connect(self._on_repoint)
        self._register_btn = QPushButton("Register Transferred Folder...")
        self._register_btn.clicked.connect(self._on_register)
        self._open_btn = QPushButton("Open Folder")
        self._open_btn.clicked.connect(self._on_open_folder)
        self._launch_btn = QPushButton("Launch")
        self._launch_btn.clicked.connect(self._on_launch)
        self._backups_btn = QPushButton("profiles.ini Backups")
        self._backups_btn.clicked.connect(self._on_restore_backup)

        for btn in (
            self._set_default_btn,
            self._rename_btn,
            self._repoint_btn,
            self._register_btn,
            self._open_btn,
            self._launch_btn,
            self._backups_btn,
        ):
            btn_row.addWidget(btn)
        layout.addLayout(btn_row)

    def set_document(self, doc: ProfilesIniDocument | None) -> None:
        """Populate the table with the parsed profiles.ini document."""
        self._doc = doc
        self._table.setRowCount(0)
        if doc is None:
            self._stale_banner.setVisible(False)
            return

        if doc.stale_install_defaults:
            items = ", ".join(f"{sec} -> {path}" for sec, path in doc.stale_install_defaults)
            self._stale_label.setText(f"Stale [Install*] default entries (missing folder): {items}")
            self._stale_banner.setVisible(True)
        else:
            self._stale_banner.setVisible(False)

        self._populate_rows(doc.profiles)

    def _populate_rows(self, profiles: Sequence[ProfileStatus]) -> None:
        self._table.setRowCount(len(profiles))
        for row, prof in enumerate(profiles):
            status = (
                "Missing directory"
                if not prof.exists
                else f"Running (PID {prof.lock_pid})"
                if prof.is_running
                else "Stopped"
            )
            installs = ", ".join(prof.install_keys) if prof.install_keys else "-"
            values = [
                prof.section,
                prof.name,
                prof.raw_path + (" (rel)" if prof.is_relative else " (abs)"),
                "Default=1" if prof.is_default_flag else "-",
                installs,
                status,
            ]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, prof)
                self._table.setItem(row, col, item)
        if profiles:
            self._table.selectRow(0)

    def _selected_profile(self) -> ProfileStatus | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        item = self._table.item(row, 0)
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data if isinstance(data, ProfileStatus) else None

    def _confirm_and_write_ini(self, new_text: str, action_title: str) -> None:
        if self._doc is None:
            return
        change = build_file_change("profiles.ini", self._doc.ini_path, new_text)
        if change is None:
            QMessageBox.information(self, action_title, "No changes are needed in profiles.ini.")
            return
        dialog = DiffPreviewDialog([change], title=action_title, parent=self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        try:
            create_backup(self._doc.zen_root, [self._doc.ini_path])
            atomic_write_text(self._doc.ini_path, new_text, allowed_root=self._doc.zen_root)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Write Failed", f"Could not update profiles.ini: {exc}")
            return
        self.profiles_changed.emit()

    def _on_set_default(self) -> None:
        prof = self._selected_profile()
        if self._doc is None or prof is None:
            return
        try:
            updated = set_default_profile(
                self._doc.zen_root,
                prof.section,
                update_install_sections=self._update_installs_cb.isChecked(),
            )
        except (ValueError, FileNotFoundError) as exc:
            QMessageBox.warning(self, "Cannot Set Default", str(exc))
            return
        self._confirm_and_write_ini(updated, f"Set Default Profile: {prof.name}")

    def _on_rename(self) -> None:
        prof = self._selected_profile()
        if self._doc is None or prof is None:
            return
        new_name, ok = QInputDialog.getText(
            self, "Rename Profile", f"New display name for {prof.section}:", text=prof.name
        )
        if not ok:
            return
        try:
            updated = rename_profile(self._doc.zen_root, prof.section, new_name)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Name", str(exc))
            return
        self._confirm_and_write_ini(updated, f"Rename {prof.section}")

    def _on_repoint(self) -> None:
        prof = self._selected_profile()
        if self._doc is None or prof is None:
            return
        folder = QFileDialog.getExistingDirectory(
            self, f"Select Profile Folder for {prof.name}", str(self._doc.zen_root)
        )
        if not folder:
            return
        try:
            updated = update_profile_path(self._doc.zen_root, prof.section, Path(folder))
        except (ValueError, FileNotFoundError) as exc:
            QMessageBox.warning(self, "Cannot Repoint", str(exc))
            return
        self._confirm_and_write_ini(updated, f"Repoint {prof.section}")

    def _on_register(self) -> None:
        if self._doc is None:
            return
        folder = QFileDialog.getExistingDirectory(
            self, "Select Transferred Profile Folder", str(self._doc.zen_root)
        )
        if not folder:
            return
        suggested = Path(folder).name
        name, ok = QInputDialog.getText(
            self, "Register Profile", "Display name for this profile:", text=suggested
        )
        if not ok:
            return
        try:
            updated = register_profile_folder(self._doc.zen_root, name, Path(folder))
        except (ValueError, FileNotFoundError) as exc:
            QMessageBox.warning(self, "Cannot Register Folder", str(exc))
            return
        self._confirm_and_write_ini(updated, f"Register Profile: {name}")

    def _on_open_folder(self) -> None:
        prof = self._selected_profile()
        if prof is not None and prof.path.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(prof.path)))

    def _on_launch(self) -> None:
        prof = self._selected_profile()
        if prof is None or not prof.exists:
            return
        try:
            launch_profile(prof)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Launch Failed", str(exc))

    def _on_restore_backup(self) -> None:
        if self._doc is None:
            return
        zen_root = self._doc.zen_root
        ini_path = self._doc.ini_path
        backup_dir = backup_root_for_dir(zen_root)
        snapshots = list_backups(zen_root)
        dialog = BackupRestoreDialog(
            snapshots,
            scope_label="profiles.ini",
            backup_dir=backup_dir,
            on_create_backup=lambda: create_backup(zen_root, [ini_path]),
            on_list_backups=lambda: list_backups(zen_root),
            parent=self,
        )
        if dialog.exec() != dialog.DialogCode.Accepted or dialog.selected_snapshot is None:
            return
        try:
            restore_backup(zen_root, dialog.selected_snapshot, target_files=["profiles.ini"])
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Restore Failed", str(exc))
            return
        self.profiles_changed.emit()
