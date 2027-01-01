"""Dialogs for unified diff confirmation, backup restoration, and copying between profiles."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QSyntaxHighlighter, QTextCharFormat, QTextDocument
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.models import BackupSnapshot, FileChange, ProfileStatus
from ui.theme import THEME


class _DiffHighlighter(QSyntaxHighlighter):
    """Highlights added, removed, and hunk header lines in unified diffs."""

    def __init__(self, doc: QTextDocument) -> None:
        super().__init__(doc)
        self._added = self._fmt(THEME["green_soft_fg"])
        self._removed = self._fmt(THEME["red_soft_fg"])
        self._hunk = self._fmt(THEME["blue_soft_fg"])
        self._meta = self._fmt(THEME["text_muted"])

    @staticmethod
    def _fmt(color_hex: str) -> QTextCharFormat:
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color_hex))
        return fmt

    def highlightBlock(self, text: str | None) -> None:
        if not text:
            return
        if text.startswith("+++") or text.startswith("---"):
            self.setFormat(0, len(text), self._meta)
        elif text.startswith("@@"):
            self.setFormat(0, len(text), self._hunk)
        elif text.startswith("+"):
            self.setFormat(0, len(text), self._added)
        elif text.startswith("-"):
            self.setFormat(0, len(text), self._removed)


class DiffPreviewDialog(QDialog):
    """Shows unified diffs for pending file edits and requires explicit confirmation."""

    def __init__(
        self,
        changes: Sequence[FileChange],
        *,
        title: str = "Review Changes",
        warning_text: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(880, 580)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        header = QLabel(f"{len(changes)} file(s) will be updated. A backup is saved automatically.")
        header.setTextFormat(Qt.TextFormat.PlainText)
        header.setObjectName("MutedLabel")
        layout.addWidget(header)

        if warning_text:
            warn_box = QFrame()
            warn_box.setObjectName("BannerWarning")
            warn_layout = QHBoxLayout(warn_box)
            warn_layout.setContentsMargins(12, 8, 12, 8)
            warn = QLabel(warning_text)
            warn.setTextFormat(Qt.TextFormat.PlainText)
            warn.setWordWrap(True)
            warn_layout.addWidget(warn)
            layout.addWidget(warn_box)

        self._highlighters: list[_DiffHighlighter] = []
        tabs = QTabWidget()
        for change in changes:
            status_tag = "modified" if change.existed else "new file"
            view = QPlainTextEdit()
            view.setReadOnly(True)
            view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            view.setPlainText(change.diff_text or "(no textual diff)")
            doc = view.document()
            if doc is not None:
                self._highlighters.append(_DiffHighlighter(doc))
            tabs.addTab(view, f"{change.label} ({status_tag})")
        layout.addWidget(tabs, stretch=1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Apply
        )
        apply_btn = buttons.button(QDialogButtonBox.StandardButton.Apply)
        if apply_btn is not None:
            apply_btn.setText("Apply Changes")
            apply_btn.setObjectName("PrimaryButton")
            apply_btn.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class BackupRestoreDialog(QDialog):
    """Lists timestamped backup snapshots, shows location, and supports manual backup/restore."""

    def __init__(
        self,
        snapshots: Sequence[BackupSnapshot],
        *,
        scope_label: str,
        backup_dir: Path | None = None,
        on_create_backup: Callable[[], BackupSnapshot | None] | None = None,
        on_list_backups: Callable[[], Sequence[BackupSnapshot]] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Backups - {scope_label}")
        self.resize(700, 460)
        self._snapshots = list(snapshots)
        self._backup_dir = backup_dir
        self._on_create_backup = on_create_backup
        self._on_list_backups = on_list_backups
        self.selected_snapshot: BackupSnapshot | None = None
        self.last_created_snapshot: BackupSnapshot | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        intro = QLabel(
            f"Backups for {scope_label}. Select a snapshot to restore, or create a manual snapshot now. Current files are backed up again before restoring."
        )
        intro.setTextFormat(Qt.TextFormat.PlainText)
        intro.setWordWrap(True)
        intro.setObjectName("MutedLabel")
        layout.addWidget(intro)

        self._open_dir_btn: QPushButton | None = None
        if backup_dir is not None:
            loc_box = QFrame()
            loc_box.setObjectName("ProfileBox")
            loc_layout = QHBoxLayout(loc_box)
            loc_layout.setContentsMargins(12, 10, 12, 10)
            loc_text_col = QVBoxLayout()
            loc_text_col.setSpacing(2)
            loc_heading = QLabel("BACKUP LOCATION")
            loc_heading.setObjectName("ProfileLabel")
            loc_text_col.addWidget(loc_heading)
            loc_path = QLabel(str(backup_dir))
            loc_path.setTextFormat(Qt.TextFormat.PlainText)
            loc_path.setObjectName("KeyBadge")
            loc_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            loc_path.setWordWrap(True)
            loc_text_col.addWidget(loc_path)
            loc_layout.addLayout(loc_text_col, stretch=1)
            self._open_dir_btn = QPushButton("Open Folder")
            self._open_dir_btn.setEnabled(backup_dir.is_dir())
            self._open_dir_btn.clicked.connect(self._open_backup_dir)
            loc_layout.addWidget(self._open_dir_btn)
            layout.addWidget(loc_box)

        self._list = QListWidget()
        layout.addWidget(self._list, stretch=1)

        self._feedback_label = QLabel("")
        self._feedback_label.setTextFormat(Qt.TextFormat.PlainText)
        self._feedback_label.setObjectName("MutedLabel")
        layout.addWidget(self._feedback_label)

        action_row = QHBoxLayout()
        if on_create_backup is not None:
            create_btn = QPushButton("Create Backup Now")
            create_btn.clicked.connect(self._create_backup)
            action_row.addWidget(create_btn)
        action_row.addStretch(1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        self._ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if self._ok_btn is not None:
            self._ok_btn.setText("Restore Selected")
            self._ok_btn.setObjectName("PrimaryButton")
        buttons.accepted.connect(self._accept_selected)
        buttons.rejected.connect(self.reject)
        action_row.addWidget(buttons)
        layout.addLayout(action_row)

        self._populate_list()

    def _populate_list(self) -> None:
        self._list.clear()
        for snap in self._snapshots:
            files_text = ", ".join(snap.files)
            item = QListWidgetItem(f"{snap.timestamp}  |  {files_text}")
            item.setData(Qt.ItemDataRole.UserRole, snap)
            self._list.addItem(item)
        if self._snapshots:
            self._list.setCurrentRow(0)
        if self._ok_btn is not None:
            self._ok_btn.setEnabled(bool(self._snapshots))
        if self._open_dir_btn is not None and self._backup_dir is not None:
            self._open_dir_btn.setEnabled(self._backup_dir.is_dir())

    def _create_backup(self) -> None:
        if self._on_create_backup is None:
            return
        try:
            snapshot = self._on_create_backup()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Backup Failed", str(exc))
            return
        if snapshot is None:
            self._feedback_label.setText("No config files exist yet to back up.")
            return
        self.last_created_snapshot = snapshot
        if self._on_list_backups is not None:
            self._snapshots = list(self._on_list_backups())
        else:
            self._snapshots.insert(0, snapshot)
        self._populate_list()
        self._feedback_label.setText(f"Created backup: {snapshot.timestamp}")

    def _open_backup_dir(self) -> None:
        if self._backup_dir is not None and self._backup_dir.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._backup_dir)))

    def _accept_selected(self) -> None:
        item = self._list.currentItem()
        if item is not None:
            self.selected_snapshot = item.data(Qt.ItemDataRole.UserRole)
            self.accept()


class CopyProfileDialog(QDialog):
    """Selects a target profile and configuration categories to copy."""

    def __init__(
        self,
        source: ProfileStatus,
        targets: Sequence[ProfileStatus],
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Copy Settings from {source.name}")
        self.resize(460, 240)
        self._targets = list(targets)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        info = QLabel(
            "Copy current managed preferences and/or userChrome.css rules to another profile."
        )
        info.setWordWrap(True)
        info.setObjectName("MutedLabel")
        layout.addWidget(info)

        row = QHBoxLayout()
        row.addWidget(QLabel("Target profile"))
        self._target_combo = QComboBox()
        for target in self._targets:
            state = "Running" if target.is_running else "Stopped"
            self._target_combo.addItem(f"{target.name} ({state})", target)
        row.addWidget(self._target_combo, stretch=1)
        layout.addLayout(row)

        self._copy_prefs = QCheckBox("Copy managed about:config preferences (user.js)")
        self._copy_prefs.setChecked(True)
        self._copy_css = QCheckBox("Copy managed userChrome.css rules")
        self._copy_css.setChecked(True)
        layout.addWidget(self._copy_prefs)
        layout.addWidget(self._copy_css)
        layout.addStretch(1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn is not None:
            ok_btn.setText("Preview Copy Diff")
            ok_btn.setObjectName("PrimaryButton")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_target(self) -> ProfileStatus | None:
        data = self._target_combo.currentData()
        return data if isinstance(data, ProfileStatus) else None

    def copy_prefs(self) -> bool:
        return self._copy_prefs.isChecked()

    def copy_css(self) -> bool:
        return self._copy_css.isChecked()
