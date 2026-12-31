"""Dialogs for unified diff confirmation, backup restoration, and copying between profiles."""

from __future__ import annotations

from collections.abc import Sequence

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat, QTextDocument
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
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
        self.resize(860, 560)
        layout = QVBoxLayout(self)

        header = QLabel(f"{len(changes)} file(s) will be updated. A backup is saved automatically.")
        header.setTextFormat(Qt.TextFormat.PlainText)
        header.setObjectName("MutedLabel")
        layout.addWidget(header)

        if warning_text:
            warn = QLabel(warning_text)
            warn.setTextFormat(Qt.TextFormat.PlainText)
            warn.setWordWrap(True)
            warn.setStyleSheet(
                f"background-color: {THEME['amber_soft_bg']}; "
                f"color: {THEME['amber_soft_fg']}; "
                f"border: 1px solid {THEME['amber_soft_border']}; "
                "border-radius: 6px; padding: 8px;"
            )
            layout.addWidget(warn)

        tabs = QTabWidget()
        for change in changes:
            status_tag = "modified" if change.existed else "new file"
            view = QPlainTextEdit()
            view.setReadOnly(True)
            view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            view.setPlainText(change.diff_text or "(no textual diff)")
            doc = view.document()
            if doc is not None:
                _DiffHighlighter(doc)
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
    """Lists timestamped backup snapshots and lets the user select one to restore."""

    def __init__(
        self,
        snapshots: Sequence[BackupSnapshot],
        *,
        scope_label: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Backups - {scope_label}")
        self.resize(560, 380)
        self._snapshots = list(snapshots)
        self.selected_snapshot: BackupSnapshot | None = None

        layout = QVBoxLayout(self)
        intro = QLabel(
            f"Select a backup snapshot for {scope_label}. Current files are backed up again before restoring."
        )
        intro.setTextFormat(Qt.TextFormat.PlainText)
        intro.setWordWrap(True)
        intro.setObjectName("MutedLabel")
        layout.addWidget(intro)

        self._list = QListWidget()
        for snap in self._snapshots:
            files_text = ", ".join(snap.files)
            item = QListWidgetItem(f"{snap.timestamp}  |  {files_text}")
            item.setData(Qt.ItemDataRole.UserRole, snap)
            self._list.addItem(item)
        if self._snapshots:
            self._list.setCurrentRow(0)
        layout.addWidget(self._list, stretch=1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn is not None:
            ok_btn.setText("Restore Selected")
            ok_btn.setObjectName("PrimaryButton")
            ok_btn.setEnabled(bool(self._snapshots))
        buttons.accepted.connect(self._accept_selected)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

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
        self.resize(440, 230)
        self._targets = list(targets)

        layout = QVBoxLayout(self)
        info = QLabel(
            "Copy current managed preferences and/or userChrome.css rules to another profile."
        )
        info.setWordWrap(True)
        info.setObjectName("MutedLabel")
        layout.addWidget(info)

        row = QHBoxLayout()
        row.addWidget(QLabel("Target profile:"))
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
