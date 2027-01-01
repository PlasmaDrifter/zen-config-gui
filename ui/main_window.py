"""Main application window coordinating the Anodized Spec rail, workspaces, and diff flow."""

from __future__ import annotations

import configparser
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QCloseEvent, QDesktopServices, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.backup import (
    atomic_write_text,
    backup_root_for_dir,
    create_backup,
    list_backups,
    restore_backup,
    snapshot_contains_file,
)
from core.css_store import load_user_chrome, update_user_chrome
from core.diffing import build_file_change
from core.models import FileChange, PrefFileData, ProfilesIniDocument, ProfileStatus
from core.prefs_store import load_pref_file, remove_keys_from_prefs_js, update_user_js
from core.profiles import discover_zen_roots, launch_profile, parse_profiles_ini, read_lock_status
from ui.about_config_tab import AboutConfigTab
from ui.diff_dialog import BackupRestoreDialog, CopyProfileDialog, DiffPreviewDialog
from ui.pending_changes_tab import PendingChangesTab, build_pending_rows
from ui.profiles_tab import ProfilesTab
from ui.raw_editor_tab import RawEditorTab
from ui.sidebar import NAV_SECTION_BY_ID, SidebarRail, abbreviate_home_path
from ui.toggle_switch import StatusDot
from ui.user_chrome_tab import UserChromeTab

APP_NAME = "Zen Config GUI"
APP_VERSION = "v0.1.1"


class MainWindow(QMainWindow):
    """Top-level window for editing Zen Browser about:config, userChrome.css, and profiles.ini."""

    def __init__(
        self,
        *,
        initial_zen_dir: Path | None = None,
        initial_profile_name: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 680)

        self._zen_roots: list[Path] = list(discover_zen_roots())
        self._zen_root: Path | None = self._zen_roots[0] if self._zen_roots else None
        if initial_zen_dir is not None:
            resolved = initial_zen_dir.expanduser().resolve()
            if (resolved / "profiles.ini").is_file():
                if resolved not in self._zen_roots:
                    self._zen_roots.insert(0, resolved)
                self._zen_root = resolved
            else:
                QMessageBox.warning(
                    self,
                    "Invalid Zen Directory",
                    f"No profiles.ini found in {resolved}. Falling back to auto-discovery.",
                )

        self._ini_doc: ProfilesIniDocument | None = None
        self._current_profile: ProfileStatus | None = None
        self._user_js_data: PrefFileData | None = None
        self._pending_profile_switch = False
        self._initial_profile_name = initial_profile_name
        self._dirty_summary_text = "No staged changes"
        self._dirty_is_active = False
        self._last_pending_counts: tuple[int, int] = (0, 0)

        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._restore_dirty_message)

        self._build_ui()
        self._setup_shortcuts()
        self._reload_roots_and_profiles()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()

    def _build_ui(self) -> None:
        central = QWidget()
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # Full-height 264px left rail
        self._sidebar = SidebarRail(APP_NAME)
        self._root_combo = self._sidebar.root_combo
        self._profile_combo = self._sidebar.profile_combo
        self._status_pill = self._sidebar.status_pill

        self._root_combo.currentIndexChanged.connect(self._on_root_changed)
        self._profile_combo.currentIndexChanged.connect(self._on_profile_selected)
        self._sidebar.section_selected.connect(self._navigate_to)
        self._sidebar.root_browse_requested.connect(self._on_browse_root)
        self._sidebar.refresh_requested.connect(self.reload_current_profile)
        self._sidebar.open_folder_requested.connect(self._on_open_folder)
        self._sidebar.backups_requested.connect(self._on_restore_backup)
        self._sidebar.copy_requested.connect(self._on_copy_to_profile)
        self._sidebar.launch_requested.connect(self._on_launch_profile)
        shell.addWidget(self._sidebar)

        # Right side: header + workspace stack + 64px sticky bottom action bar
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        header_wrap = QWidget()
        header_outer = QVBoxLayout(header_wrap)
        header_outer.setContentsMargins(36, 22, 36, 0)
        header_outer.setSpacing(0)

        header_frame = QFrame()
        header_frame.setObjectName("WorkspaceHeader")
        header = QHBoxLayout(header_frame)
        header.setContentsMargins(0, 0, 0, 16)
        header.setSpacing(20)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self._page_title = QLabel("Layout & Borders")
        self._page_title.setObjectName("PageTitle")
        self._page_subtitle = QLabel(
            "Staged changes remain in memory until you review the diff and apply."
        )
        self._page_subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(self._page_title)
        title_col.addWidget(self._page_subtitle)
        header.addLayout(title_col, stretch=1)

        self._quick_search = QLineEdit()
        self._quick_search.setObjectName("QuickSearch")
        self._quick_search.setPlaceholderText("Filter preferences... (Ctrl+F)")
        self._quick_search.setFixedWidth(290)
        self._quick_search.textChanged.connect(self._on_quick_search_changed)
        header.addWidget(self._quick_search, alignment=Qt.AlignmentFlag.AlignBottom)

        header_outer.addWidget(header_frame)
        right_col.addWidget(header_wrap)

        content_wrap = QWidget()
        content_layout = QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(36, 0, 36, 0)
        content_layout.setSpacing(0)

        self._stack = QStackedWidget()
        self._about_tab = AboutConfigTab()
        self._chrome_tab = UserChromeTab()
        self._pending_tab = PendingChangesTab()
        self._raw_tab = RawEditorTab()
        self._profiles_tab = ProfilesTab()

        self._about_tab.state_changed.connect(self._on_state_changed)
        self._chrome_tab.config_changed.connect(self._on_state_changed)
        self._chrome_tab.enable_stylesheets_requested.connect(
            lambda: self._about_tab.set_pref_value(
                "toolkit.legacyUserProfileCustomizations.stylesheets", True
            )
        )
        self._chrome_tab.disable_remote_svg_requested.connect(
            lambda: self._about_tab.set_pref_value("browser.tabs.remoteSVGIconDecoding", False)
        )
        self._pending_tab.revert_requested.connect(self.reload_current_profile)
        self._raw_tab.raw_state_changed.connect(self._on_state_changed)
        self._profiles_tab.profiles_changed.connect(self._reload_ini_document)

        self._workspace_indices = {
            "about": self._stack.addWidget(self._about_tab),
            "chrome": self._stack.addWidget(self._chrome_tab),
            "pending": self._stack.addWidget(self._pending_tab),
            "raw": self._stack.addWidget(self._raw_tab),
            "profiles": self._stack.addWidget(self._profiles_tab),
        }
        content_layout.addWidget(self._stack)
        right_col.addWidget(content_wrap, stretch=1)

        # Sticky 64px bottom action bar
        action_bar_frame = QFrame()
        action_bar_frame.setObjectName("ActionBar")
        action_bar_frame.setFixedHeight(64)
        action_bar = QHBoxLayout(action_bar_frame)
        action_bar.setContentsMargins(36, 0, 36, 0)
        action_bar.setSpacing(10)

        self._dirty_dot = StatusDot()
        action_bar.addWidget(self._dirty_dot)

        self._dirty_label = QLabel("No staged changes")
        self._dirty_label.setObjectName("DirtyTextClean")
        self._dirty_label.setTextFormat(Qt.TextFormat.PlainText)
        action_bar.addWidget(self._dirty_label, stretch=1)

        self._revert_btn = QPushButton("Revert")
        self._revert_btn.clicked.connect(self.reload_current_profile)
        self._revert_btn.setEnabled(False)
        action_bar.addWidget(self._revert_btn)

        self._apply_btn = QPushButton("Review Diff && Apply")
        self._apply_btn.setObjectName("PrimaryButton")
        self._apply_btn.clicked.connect(self.apply_changes)
        self._apply_btn.setEnabled(False)
        action_bar.addWidget(self._apply_btn)
        right_col.addWidget(action_bar_frame)

        shell.addLayout(right_col, stretch=1)
        self.setCentralWidget(central)
        self._navigate_to("layout")

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+S"), self, self.apply_changes)
        QShortcut(QKeySequence("Ctrl+R"), self, self.reload_current_profile)
        QShortcut(QKeySequence("Ctrl+F"), self, self._focus_pref_search)

    def _navigate_to(self, section_id: str) -> None:
        section = NAV_SECTION_BY_ID.get(section_id)
        if section is None:
            return
        self._sidebar.select_section(section_id)
        self._page_title.setText(section.title)
        self._page_subtitle.setText(section.subtitle)
        self._stack.setCurrentIndex(self._workspace_indices[section.workspace])
        if section.workspace == "about":
            self._about_tab.set_section(section_id)
        elif section.workspace == "chrome":
            self._chrome_tab.set_section(section_id)

    def _on_quick_search_changed(self, text: str) -> None:
        self._about_tab.set_search_query(text)
        if text.strip() and self._sidebar.current_section() != "all":
            self._navigate_to("all")

    def _focus_pref_search(self) -> None:
        self._navigate_to("all")
        self._quick_search.setFocus()
        self._quick_search.selectAll()

    def _set_status(self, message: str, timeout_ms: int = 4000) -> None:
        self._dirty_label.setText(message)
        self._dirty_label.setObjectName("DirtyText")
        self._repolish(self._dirty_label)
        self._status_timer.start(timeout_ms)

    def _restore_dirty_message(self) -> None:
        self._dirty_label.setText(self._dirty_summary_text)
        self._dirty_label.setObjectName("DirtyText" if self._dirty_is_active else "DirtyTextClean")
        self._repolish(self._dirty_label)

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        style = widget.style()
        if style is not None:
            style.unpolish(widget)
            style.polish(widget)

    def _reload_roots_and_profiles(self) -> None:
        self._root_combo.blockSignals(True)
        self._root_combo.clear()
        for root in self._zen_roots:
            idx = self._root_combo.count()
            self._root_combo.addItem(abbreviate_home_path(root), root)
            self._root_combo.setItemData(idx, str(root), Qt.ItemDataRole.ToolTipRole)
        if self._zen_root is not None:
            idx = self._root_combo.findData(self._zen_root)
            if idx >= 0:
                self._root_combo.setCurrentIndex(idx)
        self._root_combo.blockSignals(False)
        self._reload_ini_document()

    def _reload_ini_document(self) -> None:
        if self._zen_root is None or not (self._zen_root / "profiles.ini").is_file():
            self._ini_doc = None
            self._profile_combo.clear()
            self._profiles_tab.set_document(None)
            self._update_status_pill(None)
            return

        previous_name = (
            self._initial_profile_name
            if self._initial_profile_name is not None
            else (self._current_profile.name if self._current_profile is not None else None)
        )
        self._initial_profile_name = None
        try:
            self._ini_doc = parse_profiles_ini(self._zen_root)
        except (OSError, configparser.Error, ValueError) as exc:
            self._ini_doc = None
            self._profile_combo.clear()
            self._profiles_tab.set_document(None)
            self._update_status_pill(None)
            QMessageBox.warning(
                self, "Invalid profiles.ini", f"Could not parse profiles.ini: {exc}"
            )
            return
        self._profiles_tab.set_document(self._ini_doc)

        existing_profiles = [p for p in self._ini_doc.profiles if p.exists]
        self._profile_combo.blockSignals(True)
        self._profile_combo.clear()
        target_index = 0
        for idx, prof in enumerate(existing_profiles):
            self._profile_combo.addItem(prof.name, prof)
            self._profile_combo.setItemData(
                idx,
                f"{prof.name} ({'Running' if prof.is_running else 'Stopped'})",
                Qt.ItemDataRole.ToolTipRole,
            )
            if previous_name and prof.name == previous_name:
                target_index = idx
        self._profile_combo.blockSignals(False)

        if existing_profiles:
            self._profile_combo.setCurrentIndex(target_index)
            selected = self._profile_combo.currentData()
            if isinstance(selected, ProfileStatus):
                self._load_profile(selected)
        else:
            self._current_profile = None
            self._update_status_pill(None)

    def _on_root_changed(self) -> None:
        data = self._root_combo.currentData()
        if isinstance(data, Path) and data != self._zen_root:
            if not self._confirm_discard_unsaved():
                idx = self._root_combo.findData(self._zen_root)
                self._root_combo.blockSignals(True)
                self._root_combo.setCurrentIndex(max(0, idx))
                self._root_combo.blockSignals(False)
                return
            self._zen_root = data
            self._reload_ini_document()

    def _on_browse_root(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Zen Browser Root Folder (containing profiles.ini)", str(Path.home())
        )
        if not folder:
            return
        candidate = Path(folder).resolve()
        if not (candidate / "profiles.ini").is_file():
            QMessageBox.warning(self, "Invalid Zen Root", f"No profiles.ini found in {candidate}.")
            return
        if candidate not in self._zen_roots:
            self._zen_roots.append(candidate)
        self._zen_root = candidate
        self._reload_roots_and_profiles()

    def _on_profile_selected(self) -> None:
        if self._pending_profile_switch:
            return
        data = self._profile_combo.currentData()
        if not isinstance(data, ProfileStatus):
            return
        if self._current_profile is not None and data.path == self._current_profile.path:
            return
        if not self._confirm_discard_unsaved():
            self._pending_profile_switch = True
            for idx in range(self._profile_combo.count()):
                item = self._profile_combo.itemData(idx)
                if (
                    isinstance(item, ProfileStatus)
                    and self._current_profile
                    and item.path == self._current_profile.path
                ):
                    self._profile_combo.setCurrentIndex(idx)
                    break
            self._pending_profile_switch = False
            return
        self._load_profile(data)

    def _load_profile(self, profile: ProfileStatus) -> None:
        self._current_profile = profile
        user_js = load_pref_file(profile.path / "user.js")
        prefs_js = load_pref_file(profile.path / "prefs.js")
        css_data = load_user_chrome(profile.path / "chrome" / "userChrome.css")
        self._user_js_data = user_js

        self._about_tab.load_data(user_js, prefs_js, is_running=profile.is_running)
        self._chrome_tab.load_data(css_data)
        self._raw_tab.sync_previews(user_js.raw_text, css_data.raw_text, force=True)
        self._update_status_pill(profile)
        self._sync_cross_tab_hints()
        self._sync_pending_changes()
        self._update_dirty_bar()
        self._set_status(
            f"Loaded profile {profile.name} ({abbreviate_home_path(profile.path)})", 3500
        )

    def reload_current_profile(self) -> None:
        """Reload profiles.ini and current profile files from disk."""
        if self._zen_root is None:
            return
        if self._has_unsaved_changes() and not self._confirm_discard_unsaved():
            return
        self._reload_ini_document()

    def _update_status_pill(self, profile: ProfileStatus | None) -> None:
        if profile is None:
            self._status_pill.setText("No profile")
            self._status_pill.setObjectName("PillInfo")
        elif profile.is_running:
            self._status_pill.setText(f"Running (PID {profile.lock_pid})")
            self._status_pill.setObjectName("PillRunning")
        else:
            self._status_pill.setText("Stopped")
            self._status_pill.setObjectName("PillStopped")
        self._repolish(self._status_pill)

    def _sync_cross_tab_hints(self) -> None:
        cfg = self._chrome_tab.current_config()
        self._about_tab.set_favicon_size_hint(
            cfg.favicon_size_px if cfg.favicon_size_enabled else 0
        )
        remote_svg = self._about_tab.effective_value("browser.tabs.remoteSVGIconDecoding")
        self._chrome_tab.set_status_hints(
            stylesheets_enabled=self._about_tab.stylesheets_enabled(),
            remote_svg_decoding=remote_svg if isinstance(remote_svg, bool) else None,
        )

    def _build_pending_changes(self, *, is_running: bool | None = None) -> list[FileChange]:
        profile = self._current_profile
        if profile is None:
            return []
        running = profile.is_running if is_running is None else is_running
        changes: list[FileChange] = []

        user_js_path = profile.path / "user.js"
        prefs_js_path = profile.path / "prefs.js"
        css_path = profile.path / "chrome" / "userChrome.css"

        if self._raw_tab.has_user_js_override():
            next_user_js = self._raw_tab.user_js_text()
        else:
            current_user_js = load_pref_file(user_js_path)
            next_user_js = update_user_js(
                current_user_js,
                self._about_tab.pending_updates(),
                self._about_tab.pending_removals(),
                deduplicate=self._about_tab.deduplicate_enabled(),
            )
        uj_change = build_file_change("user.js", user_js_path, next_user_js)
        if uj_change is not None:
            changes.append(uj_change)

        removals = self._about_tab.pending_removals()
        if (
            not self._raw_tab.has_user_js_override()
            and removals
            and self._about_tab.should_clean_prefs_js()
            and not running
        ):
            current_prefs_js = load_pref_file(prefs_js_path)
            next_prefs_js = remove_keys_from_prefs_js(
                current_prefs_js, removals, is_running=running
            )
            pj_change = build_file_change("prefs.js", prefs_js_path, next_prefs_js)
            if pj_change is not None:
                changes.append(pj_change)

        if self._raw_tab.has_css_override():
            next_css = self._raw_tab.css_text()
        else:
            css_data = self._chrome_tab.file_data()
            next_css = (
                update_user_chrome(css_data, self._chrome_tab.current_config())
                if css_data is not None
                else ""
            )
        css_change = build_file_change("chrome/userChrome.css", css_path, next_css)
        if css_change is not None:
            changes.append(css_change)

        return changes

    def _render_css_preview(self) -> str:
        if self._raw_tab.has_css_override():
            return self._raw_tab.css_text()
        css_data = self._chrome_tab.file_data()
        if css_data is None:
            return ""
        try:
            return update_user_chrome(css_data, self._chrome_tab.current_config())
        except ValueError as exc:
            self._set_status(f"Invalid CSS value: {exc}", 5000)
            return css_data.raw_text

    def _sync_pending_changes(self) -> None:
        css_data = self._chrome_tab.file_data()
        rows = build_pending_rows(
            baseline_prefs=self._about_tab.baseline_map(),
            pending_updates=self._about_tab.pending_updates(),
            pending_removals=self._about_tab.pending_removals(),
            deduplicate_keys=self._about_tab.duplicate_keys(),
            clean_prefs_js=self._about_tab.should_clean_prefs_js(),
            raw_user_js_override=self._raw_tab.has_user_js_override(),
            css_before=css_data.config if css_data is not None else None,
            css_after=self._chrome_tab.current_config(),
            raw_css_override=self._raw_tab.has_css_override(),
        )
        self._pending_tab.set_rows(rows)
        self._sidebar.set_pending_count(len(rows))
        js_count = sum(1 for r in rows if r.area.startswith("user.js"))
        css_count = sum(1 for r in rows if "userChrome.css" in r.area)
        self._last_pending_counts = (js_count, css_count)

    def _on_state_changed(self) -> None:
        self._sync_cross_tab_hints()
        self._sync_pending_changes()
        if self._current_profile is not None and self._user_js_data is not None:
            user_js_preview = (
                self._raw_tab.user_js_text()
                if self._raw_tab.has_user_js_override()
                else update_user_js(
                    self._user_js_data,
                    self._about_tab.pending_updates(),
                    self._about_tab.pending_removals(),
                    deduplicate=self._about_tab.deduplicate_enabled(),
                )
            )
            css_preview = self._render_css_preview()
            self._raw_tab.sync_previews(user_js_preview, css_preview, force=False)
        self._update_dirty_bar()

    def _has_unsaved_changes(self) -> bool:
        return (
            self._about_tab.has_pending_changes()
            or self._chrome_tab.has_pending_changes()
            or self._raw_tab.has_user_js_override()
            or self._raw_tab.has_css_override()
        )

    def _update_dirty_bar(self) -> None:
        parts: list[str] = []
        total = self._sidebar.pending_count()
        js_count, css_count = self._last_pending_counts
        if self._raw_tab.has_user_js_override():
            parts.append("user.js (raw)")
        elif js_count:
            parts.append(f"user.js ({js_count})")
        if self._raw_tab.has_css_override():
            parts.append("chrome/userChrome.css (raw)")
        elif css_count:
            parts.append(f"chrome/userChrome.css ({css_count})")

        if parts:
            noun = "change" if total == 1 else "changes"
            self._dirty_summary_text = f"{total} staged {noun} pending: " + ", ".join(parts)
            self._dirty_is_active = True
            self._dirty_dot.set_active(True)
            self._revert_btn.setEnabled(True)
            self._apply_btn.setEnabled(True)
        else:
            self._dirty_summary_text = "No staged changes"
            self._dirty_is_active = False
            self._dirty_dot.set_active(False)
            self._revert_btn.setEnabled(False)
            self._apply_btn.setEnabled(False)
        if not self._status_timer.isActive():
            self._restore_dirty_message()

    def apply_changes(self) -> None:
        """Open the unified diff dialog and commit approved edits with backup."""
        profile = self._current_profile
        if profile is None:
            return
        live_running, live_pid = read_lock_status(profile.path)
        try:
            changes = self._build_pending_changes(is_running=live_running)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Settings", str(exc))
            return
        if not changes:
            self._set_status("No effective file changes to apply.", 3000)
            return

        warning_text: str | None = None
        if live_running:
            warning_text = (
                f"Profile '{profile.name}' is currently running (PID {live_pid}). "
                "Only user.js and chrome/userChrome.css will be modified (never prefs.js). "
                "Restart this Zen profile for changes to take effect."
            )

        dialog = DiffPreviewDialog(
            changes,
            title=f"Review Changes - {profile.name}",
            warning_text=warning_text,
            parent=self,
        )
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        now_running, now_pid = read_lock_status(profile.path)
        if now_running and any(
            c.path.resolve() == (profile.path / "prefs.js").resolve() for c in changes
        ):
            QMessageBox.warning(
                self,
                "Profile Started",
                f"Profile '{profile.name}' is now running (PID {now_pid}). Refusing to write prefs.js.",
            )
            return

        try:
            create_backup(profile.path, [c.path for c in changes if c.existed])
            for change in changes:
                atomic_write_text(
                    change.path,
                    change.after,
                    create_parents=True,
                    allowed_root=profile.path,
                )
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Save Failed", f"Failed to write files: {exc}")
            return

        self._load_profile(profile)
        self._set_status(
            f"Saved {len(changes)} file(s) for {profile.name} (backup in {abbreviate_home_path(backup_root_for_dir(profile.path))}).",
            6000,
        )

    def _on_open_folder(self) -> None:
        if self._current_profile is not None and self._current_profile.path.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._current_profile.path)))

    def _on_launch_profile(self) -> None:
        if self._current_profile is None or not self._current_profile.exists:
            return
        try:
            launch_profile(self._current_profile)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Launch Failed", str(exc))

    def _on_restore_backup(self) -> None:
        profile = self._current_profile
        if profile is None:
            return
        backup_dir = backup_root_for_dir(profile.path)
        config_files = (
            profile.path / "user.js",
            profile.path / "prefs.js",
            profile.path / "chrome" / "userChrome.css",
        )
        snapshots = list_backups(profile.path)
        dialog = BackupRestoreDialog(
            snapshots,
            scope_label=profile.name,
            backup_dir=backup_dir,
            on_create_backup=lambda: create_backup(profile.path, config_files),
            on_list_backups=lambda: list_backups(profile.path),
            parent=self,
        )
        accepted = dialog.exec() == dialog.DialogCode.Accepted
        if not accepted or dialog.selected_snapshot is None:
            if dialog.last_created_snapshot is not None:
                self._set_status(
                    f"Backup created at {abbreviate_home_path(backup_dir / dialog.last_created_snapshot.timestamp)}.",
                    6000,
                )
            return
        now_running, now_pid = read_lock_status(profile.path)
        if now_running and snapshot_contains_file(dialog.selected_snapshot, "prefs.js"):
            QMessageBox.warning(
                self,
                "Profile Running",
                f"Profile '{profile.name}' is running (PID {now_pid}) and this snapshot contains prefs.js. Close it before restoring.",
            )
            return
        try:
            restore_backup(profile.path, dialog.selected_snapshot)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Restore Failed", str(exc))
            return
        self._load_profile(profile)
        self._set_status(f"Restored backup {dialog.selected_snapshot.timestamp}.", 5000)

    def _on_copy_to_profile(self) -> None:
        source = self._current_profile
        if source is None or self._ini_doc is None:
            return
        targets = [p for p in self._ini_doc.profiles if p.exists and p.path != source.path]
        if not targets:
            QMessageBox.information(self, "Copy Settings", "No other existing profiles found.")
            return
        dlg = CopyProfileDialog(source, targets, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        target = dlg.selected_target()
        if target is None:
            return

        changes: list[FileChange] = []
        if dlg.copy_prefs():
            src_prefs = self._about_tab.managed_effective_prefs()
            dst_user_js = load_pref_file(target.path / "user.js")
            new_uj = update_user_js(dst_user_js, src_prefs, deduplicate=True)
            uj_change = build_file_change(f"{target.name}/user.js", target.path / "user.js", new_uj)
            if uj_change is not None:
                changes.append(uj_change)

        if dlg.copy_css():
            dst_css = load_user_chrome(target.path / "chrome" / "userChrome.css")
            new_css = update_user_chrome(dst_css, self._chrome_tab.current_config())
            css_change = build_file_change(
                f"{target.name}/chrome/userChrome.css",
                target.path / "chrome" / "userChrome.css",
                new_css,
            )
            if css_change is not None:
                changes.append(css_change)

        if not changes:
            QMessageBox.information(
                self, "Copy Settings", f"{target.name} already matches the selected settings."
            )
            return

        warning = (
            f"Target profile '{target.name}' is running (PID {target.lock_pid}). "
            "Restart it after applying for changes to take effect."
            if target.is_running
            else None
        )
        diff_dlg = DiffPreviewDialog(
            changes, title=f"Copy {source.name} -> {target.name}", warning_text=warning, parent=self
        )
        if diff_dlg.exec() != diff_dlg.DialogCode.Accepted:
            return
        try:
            create_backup(target.path, [c.path for c in changes if c.existed])
            for change in changes:
                atomic_write_text(
                    change.path,
                    change.after,
                    create_parents=True,
                    allowed_root=target.path,
                )
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Copy Failed", str(exc))
            return
        self._set_status(f"Copied {len(changes)} file(s) to {target.name}.", 5000)

    def _confirm_discard_unsaved(self) -> bool:
        if not self._has_unsaved_changes():
            return True
        reply = QMessageBox.question(
            self,
            "Unsaved Changes",
            "Discard unsaved changes?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return reply == QMessageBox.StandardButton.Discard

    def closeEvent(self, a0: QCloseEvent | None) -> None:
        if a0 is None:
            return
        if self._confirm_discard_unsaved():
            a0.accept()
        else:
            a0.ignore()

    def sidebar(self) -> SidebarRail:
        return self._sidebar

    def navigate_to(self, section_id: str) -> None:
        self._navigate_to(section_id)

    def about_tab(self) -> AboutConfigTab:
        return self._about_tab

    def chrome_tab(self) -> UserChromeTab:
        return self._chrome_tab

    def pending_tab(self) -> PendingChangesTab:
        return self._pending_tab
