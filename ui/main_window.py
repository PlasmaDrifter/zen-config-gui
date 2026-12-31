"""Main application window coordinating profile state, diffs, backups, and tabs."""

from __future__ import annotations

import configparser
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QCloseEvent, QDesktopServices, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QTabWidget,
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
from core.zen_mods import ZenModsSummary, load_zen_mods_summary
from ui.about_config_tab import AboutConfigTab
from ui.diff_dialog import BackupRestoreDialog, CopyProfileDialog, DiffPreviewDialog
from ui.pending_changes_tab import PendingChangesTab, build_pending_rows
from ui.profiles_tab import ProfilesTab
from ui.raw_editor_tab import RawEditorTab
from ui.user_chrome_tab import UserChromeTab
from ui.visual_preview import PreviewState, VisualPreviewDialog

APP_NAME = "Zen Config GUI"
APP_VERSION = "v0.1.0"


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
        self.resize(1300, 860)
        self._preview_dialog: VisualPreviewDialog | None = None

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
        self._zen_mods = ZenModsSummary()
        self._pending_profile_switch = False
        self._initial_profile_name = initial_profile_name

        self._build_ui()
        self._setup_shortcuts()
        self._reload_roots_and_profiles()

    def _build_ui(self) -> None:
        central = QWidget()
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(12, 10, 12, 10)
        root_layout.setSpacing(10)

        # Header / Profile toolbar
        header_card = QFrame()
        header_card.setObjectName("Card")
        header = QHBoxLayout(header_card)
        header.setContentsMargins(12, 10, 12, 10)
        header.setSpacing(8)

        title = QLabel(APP_NAME)
        title.setObjectName("TitleLabel")
        header.addWidget(title)

        header.addSpacing(8)
        header.addWidget(QLabel("Root:"))
        self._root_combo = QComboBox()
        self._root_combo.setMinimumWidth(160)
        self._root_combo.currentIndexChanged.connect(self._on_root_changed)
        header.addWidget(self._root_combo)

        browse_root_btn = QPushButton("Browse...")
        browse_root_btn.clicked.connect(self._on_browse_root)
        header.addWidget(browse_root_btn)

        header.addWidget(QLabel("Profile:"))
        self._profile_combo = QComboBox()
        self._profile_combo.setMinimumWidth(200)
        self._profile_combo.currentIndexChanged.connect(self._on_profile_selected)
        header.addWidget(self._profile_combo, stretch=1)

        self._status_pill = QLabel("No profile")
        self._status_pill.setObjectName("PillInfo")
        header.addWidget(self._status_pill)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.reload_current_profile)
        header.addWidget(refresh_btn)

        open_btn = QPushButton("Open Folder")
        open_btn.clicked.connect(self._on_open_folder)
        header.addWidget(open_btn)

        launch_btn = QPushButton("Launch")
        launch_btn.clicked.connect(self._on_launch_profile)
        header.addWidget(launch_btn)

        self._backups_btn = QPushButton("Backups")
        self._backups_btn.setToolTip("View, create, or restore config backups")
        self._backups_btn.clicked.connect(self._on_restore_backup)
        header.addWidget(self._backups_btn)

        copy_btn = QPushButton("Copy To...")
        copy_btn.clicked.connect(self._on_copy_to_profile)
        header.addWidget(copy_btn)

        root_layout.addWidget(header_card)

        # Tabs
        self._tabs = QTabWidget()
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
        self._chrome_tab.popout_preview_requested.connect(self.open_popout_preview)
        self._pending_tab.apply_requested.connect(self.apply_changes)
        self._pending_tab.revert_requested.connect(self.reload_current_profile)
        self._raw_tab.raw_state_changed.connect(self._on_state_changed)
        self._profiles_tab.profiles_changed.connect(self._reload_ini_document)

        self._tabs.addTab(self._about_tab, "about:config")
        self._tabs.addTab(self._chrome_tab, "userChrome.css")
        self._pending_tab_index = self._tabs.addTab(self._pending_tab, "Pending Changes")
        self._tabs.addTab(self._raw_tab, "Raw Files")
        self._tabs.addTab(self._profiles_tab, "Profiles (profiles.ini)")
        root_layout.addWidget(self._tabs, stretch=1)

        # Sticky save bar
        action_card = QFrame()
        action_card.setObjectName("Card")
        action_bar = QHBoxLayout(action_card)
        action_bar.setContentsMargins(12, 8, 12, 8)
        self._dirty_label = QLabel("No unsaved changes")
        self._dirty_label.setObjectName("MutedLabel")
        action_bar.addWidget(self._dirty_label, stretch=1)

        self._revert_btn = QPushButton("Revert")
        self._revert_btn.clicked.connect(self.reload_current_profile)
        self._revert_btn.setEnabled(False)
        action_bar.addWidget(self._revert_btn)

        self._apply_btn = QPushButton("Preview && Apply Changes")
        self._apply_btn.setObjectName("PrimaryButton")
        self._apply_btn.clicked.connect(self.apply_changes)
        self._apply_btn.setEnabled(False)
        action_bar.addWidget(self._apply_btn)
        root_layout.addWidget(action_card)

        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+S"), self, self.apply_changes)
        QShortcut(QKeySequence("Ctrl+R"), self, self.reload_current_profile)
        QShortcut(QKeySequence("Ctrl+F"), self, self._focus_pref_search)

    def _set_status(self, message: str, timeout_ms: int = 4000) -> None:
        bar = self.statusBar()
        if bar is not None:
            bar.showMessage(message, timeout_ms)

    def _focus_pref_search(self) -> None:
        self._tabs.setCurrentIndex(0)
        self._about_tab.focus_search()

    def _reload_roots_and_profiles(self) -> None:
        self._root_combo.blockSignals(True)
        self._root_combo.clear()
        for root in self._zen_roots:
            self._root_combo.addItem(str(root), root)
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
            state = "Running" if prof.is_running else "Stopped"
            self._profile_combo.addItem(f"{prof.name}  [{state}]", prof)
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
        prefs_merged = {k: e.value for k, e in prefs_js.as_map().items()}
        prefs_merged.update({k: e.value for k, e in user_js.as_map().items()})
        self._zen_mods = load_zen_mods_summary(profile.path, prefs_merged)

        self._about_tab.load_data(user_js, prefs_js, is_running=profile.is_running)
        self._chrome_tab.load_data(css_data)
        self._raw_tab.sync_previews(user_js.raw_text, css_data.raw_text, force=True)
        self._update_status_pill(profile)
        self._sync_cross_tab_hints()
        self._sync_preview_and_pending()
        self._update_dirty_bar()
        self._set_status(f"Loaded profile {profile.name} ({profile.path})", 4000)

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
        pill_style = self._status_pill.style()
        if pill_style is not None:
            pill_style.unpolish(self._status_pill)
            pill_style.polish(self._status_pill)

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

    def _build_pending_changes(self) -> list[FileChange]:
        profile = self._current_profile
        if profile is None:
            return []
        changes: list[FileChange] = []

        user_js_path = profile.path / "user.js"
        prefs_js_path = profile.path / "prefs.js"
        css_path = profile.path / "chrome" / "userChrome.css"

        # Compute user.js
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

        # Optional stopped-profile prefs.js cleanup for resets
        removals = self._about_tab.pending_removals()
        if (
            not self._raw_tab.has_user_js_override()
            and removals
            and self._about_tab.should_clean_prefs_js()
            and not profile.is_running
        ):
            current_prefs_js = load_pref_file(prefs_js_path)
            next_prefs_js = remove_keys_from_prefs_js(
                current_prefs_js, removals, is_running=profile.is_running
            )
            pj_change = build_file_change("prefs.js", prefs_js_path, next_prefs_js)
            if pj_change is not None:
                changes.append(pj_change)

        # Compute userChrome.css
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

    def _eff_int(self, key: str) -> int | None:
        val = self._about_tab.effective_value(key)
        return val if isinstance(val, int) and not isinstance(val, bool) else None

    def _eff_bool(self, key: str) -> bool | None:
        val = self._about_tab.effective_value(key)
        return val if isinstance(val, bool) else None

    def _build_preview_state(self) -> PreviewState:
        sep = self._eff_int("zen.theme.content-element-separation")
        edge_h = self._eff_int("zen.view.compact.outside-window-edge-offset.horizontal")
        edge_v = self._eff_int("zen.view.compact.outside-window-edge-offset.vertical")
        return PreviewState(
            css=self._chrome_tab.current_config(),
            use_single_toolbar=self._eff_bool("zen.view.use-single-toolbar") is True,
            content_separation_px=sep if sep is not None else 8,
            mediacontrols_enabled=self._eff_bool("zen.mediacontrols.enabled") is not False,
            remote_svg_decoding=self._eff_bool("browser.tabs.remoteSVGIconDecoding"),
            stylesheets_enabled=self._about_tab.stylesheets_enabled(),
            compact_enabled=self._eff_bool("zen.view.compact.enable-at-startup") is True,
            compact_hide_toolbar=self._eff_bool("zen.view.compact.hide-toolbar") is True,
            compact_hide_tabbar=self._eff_bool("zen.view.compact.hide-tabbar") is not False,
            compact_color_sidebar=self._eff_bool("zen.view.compact.color-sidebar") is not False,
            compact_edge_h_px=edge_h if edge_h is not None else 0,
            compact_edge_v_px=edge_v if edge_v is not None else 0,
            scroll_min_line=self._eff_int("mousewheel.min_line_scroll_amount"),
            scroll_multiplier_y=self._eff_int("mousewheel.default.delta_multiplier_y"),
            disk_cache_enabled=self._eff_bool("browser.cache.disk.enable"),
            memory_cache_enabled=self._eff_bool("browser.cache.memory.enable"),
            sessionstore_interval_ms=self._eff_int("browser.sessionstore.interval"),
            process_count_web_isolated=self._eff_int("dom.ipc.processCount.webIsolated"),
            bfcache_pages=self._eff_int("browser.sessionhistory.max_total_viewers"),
            max_history_entries=self._eff_int("browser.sessionhistory.max_entries"),
            zen_mods=self._zen_mods,
        )

    def _sync_preview_and_pending(self) -> None:
        state = self._build_preview_state()
        self._chrome_tab.set_preview_state(state)
        if self._preview_dialog is not None and self._preview_dialog.isVisible():
            self._preview_dialog.set_state(state)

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
        tab_label = f"Pending Changes ({len(rows)})" if rows else "Pending Changes"
        self._tabs.setTabText(self._pending_tab_index, tab_label)

    def open_popout_preview(self) -> None:
        """Open or focus the non-modal floating Visual Preview window."""
        if self._preview_dialog is None:
            self._preview_dialog = VisualPreviewDialog(parent=self)
        self._preview_dialog.set_state(self._build_preview_state())
        self._preview_dialog.show()
        self._preview_dialog.raise_()
        self._preview_dialog.activateWindow()

    def _on_state_changed(self) -> None:
        self._sync_cross_tab_hints()
        self._sync_preview_and_pending()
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
        if self._raw_tab.has_user_js_override():
            parts.append("user.js (raw)")
        elif self._about_tab.has_pending_changes():
            parts.append(f"about:config ({self._about_tab.pending_change_count()})")
        if self._raw_tab.has_css_override():
            parts.append("userChrome.css (raw)")
        elif self._chrome_tab.has_pending_changes():
            parts.append("userChrome.css")

        if parts:
            self._dirty_label.setText("Unsaved changes: " + ", ".join(parts))
            self._revert_btn.setEnabled(True)
            self._apply_btn.setEnabled(True)
        else:
            self._dirty_label.setText("No unsaved changes")
            self._revert_btn.setEnabled(False)
            self._apply_btn.setEnabled(False)

    def apply_changes(self) -> None:
        """Open the unified diff dialog and commit approved edits with backup."""
        profile = self._current_profile
        if profile is None:
            return
        try:
            changes = self._build_pending_changes()
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Settings", str(exc))
            return
        if not changes:
            self._set_status("No effective file changes to apply.", 3000)
            return

        live_running, live_pid = read_lock_status(profile.path)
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

        # Re-check lock status immediately before writing to prevent TOCTOU edits to prefs.js.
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
            f"Saved {len(changes)} file(s) for {profile.name} (backup saved in {backup_root_for_dir(profile.path)}).",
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
                    f"Backup created at {backup_dir / dialog.last_created_snapshot.timestamp}.",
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

    def current_tab_widget(self) -> QTabWidget:
        """Expose tab widget for automated UI smoke testing."""
        return self._tabs

    def about_tab(self) -> AboutConfigTab:
        return self._about_tab

    def chrome_tab(self) -> UserChromeTab:
        return self._chrome_tab

    def pending_tab(self) -> PendingChangesTab:
        return self._pending_tab
