"""Offscreen PyQt6 smoke tests exercising MainWindow without touching real ~/.zen."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from ui.main_window import MainWindow


def _build_fixture_root(tmp_path: Path) -> Path:
    zen_root = tmp_path / ".zen"
    zen_root.mkdir()
    p1 = zen_root / "abc.Main"
    p1.mkdir()
    (p1 / "chrome").mkdir()
    (p1 / "user.js").write_text(
        'user_pref("services.sync.engine.addons", false);\n'
        'user_pref("services.sync.engine.addons", false);\n'
        'user_pref("mousewheel.min_line_scroll_amount", 135);\n',
        encoding="utf-8",
    )
    (p1 / "prefs.js").write_text(
        'user_pref("mousewheel.min_line_scroll_amount", 135);\n'
        'user_pref("zen.mediacontrols.enabled", true);\n',
        encoding="utf-8",
    )
    (p1 / "chrome" / "userChrome.css").write_text(
        ".tabbrowser-tab .tab-icon-image { width: 30px !important; height: 30px !important; }\n",
        encoding="utf-8",
    )

    p2 = zen_root / "def.Second"
    p2.mkdir()
    (p2 / "prefs.js").write_text(
        'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);\n',
        encoding="utf-8",
    )

    (zen_root / "profiles.ini").write_text(
        "[General]\nStartWithLastProfile=1\nVersion=2\n\n"
        "[Profile0]\nName=Main\nIsRelative=1\nPath=abc.Main\nDefault=1\n\n"
        "[Profile1]\nName=Second\nIsRelative=1\nPath=def.Second\n",
        encoding="utf-8",
    )
    return zen_root


def test_main_window_loads_edits_and_builds_diffs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Discard,
    )

    zen_root = _build_fixture_root(tmp_path)
    window = MainWindow(initial_zen_dir=zen_root, initial_profile_name="Main")

    about = window.about_tab()
    chrome = window.chrome_tab()

    assert about.stylesheets_enabled() is False
    assert chrome.current_config().favicon_size_enabled is True
    assert chrome.current_config().favicon_size_px == 30

    # Stage about:config edits and verify diff builder picks up user.js + prefs.js reset.
    about._dedup_cb.setChecked(True)
    about.set_pref_value("toolkit.legacyUserProfileCustomizations.stylesheets", True)
    about.reset_pref("zen.mediacontrols.enabled")
    assert about.stylesheets_enabled() is True

    changes = window._build_pending_changes()
    labels = {c.label for c in changes}
    assert "user.js" in labels
    assert "prefs.js" in labels
    assert "chrome/userChrome.css" in labels

    user_js_change = next(c for c in changes if c.label == "user.js")
    assert "toolkit.legacyUserProfileCustomizations.stylesheets" in user_js_change.after
    assert user_js_change.after.count("services.sync.engine.addons") == 1

    css_change = next(c for c in changes if c.label == "chrome/userChrome.css")
    assert css_change.after.count(".tabbrowser-tab .tab-icon-image") == 1

    window.close()


def test_backup_restore_dialog_manual_backup_and_location(tmp_path: Path) -> None:
    from core.backup import backup_root_for_dir, create_backup, list_backups
    from ui.diff_dialog import BackupRestoreDialog

    app = QApplication.instance() or QApplication([])
    assert app is not None

    profile = tmp_path / "profile"
    profile.mkdir()
    user_js = profile / "user.js"
    user_js.write_text('user_pref("a", 1);\n', encoding="utf-8")
    data_dir = tmp_path / "data"
    backup_dir = backup_root_for_dir(profile, data_dir=data_dir)

    dlg = BackupRestoreDialog(
        (),
        scope_label="TestProfile",
        backup_dir=backup_dir,
        on_create_backup=lambda: create_backup(profile, [user_js], data_dir=data_dir),
        on_list_backups=lambda: list_backups(profile, data_dir=data_dir),
    )
    assert dlg._list.count() == 0
    assert dlg._ok_btn is not None and not dlg._ok_btn.isEnabled()
    assert dlg._open_dir_btn is not None and not dlg._open_dir_btn.isEnabled()

    dlg._create_backup()
    assert dlg.last_created_snapshot is not None
    assert dlg._list.count() == 1
    assert dlg._ok_btn.isEnabled()
    assert dlg._open_dir_btn.isEnabled()
    assert backup_dir.is_dir()


def test_all_prefs_tab_truncates_huge_values_without_hanging(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None

    zen_root = _build_fixture_root(tmp_path)
    huge = "x" * 15000
    (zen_root / "abc.Main" / "prefs.js").write_text(
        f'user_pref("browser.uiCustomization.state", "{huge}");\n',
        encoding="utf-8",
    )
    window = MainWindow(initial_zen_dir=zen_root, initial_profile_name="Main")
    window.show()
    app.processEvents()
    about = window.about_tab()
    about.set_section("all")
    app.processEvents()

    found_val = ""
    for row in range(about._table.rowCount()):
        key_item = about._table.item(row, 0)
        if key_item is not None and key_item.text() == "browser.uiCustomization.state":
            val_item = about._table.item(row, 1)
            found_val = val_item.text() if val_item is not None else ""
            break
    assert found_val.endswith("...")
    assert len(found_val) <= 123
    assert about.effective_value("browser.uiCustomization.state") == huge
    window.close()


def test_pending_changes_sync(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from ui.pending_changes_tab import build_pending_rows

    app = QApplication.instance() or QApplication([])
    assert app is not None
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Discard,
    )

    zen_root = _build_fixture_root(tmp_path)
    window = MainWindow(initial_zen_dir=zen_root, initial_profile_name="Main")
    window.show()
    app.processEvents()

    assert window.pending_tab().row_count() == 0
    assert window.sidebar().pending_count() == 0
    assert window.sidebar().nav_label("pending") == "Pending Changes"

    window.about_tab().set_pref_value("mousewheel.min_line_scroll_amount", 90)
    window.about_tab().reset_pref("zen.mediacontrols.enabled")
    window.chrome_tab()._tb_color_cb.setChecked(True)
    window.chrome_tab()._lib_panel_cb.setChecked(True)
    app.processEvents()

    assert window.pending_tab().row_count() >= 4
    assert window.sidebar().pending_count() >= 4
    assert "Pending Changes (" in window.sidebar().nav_label("pending")

    rows = build_pending_rows(
        baseline_prefs={"a": 1},
        pending_updates={"a": 2},
        pending_removals={"b"},
        deduplicate_keys=("dup.key",),
        clean_prefs_js=True,
        raw_user_js_override=False,
        css_before=None,
        css_after=window.chrome_tab().current_config(),
        raw_css_override=True,
    )
    assert len(rows) == 4
    assert rows[0].before == "1" and rows[0].after == "2"
    assert rows[1].area == "user.js + prefs.js"
    assert rows[2].setting == "Deduplicate repeated keys"
    assert rows[3].area == "userChrome.css (raw)"

    window.close()


def test_str_pref_dropdown_and_new_css_controls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Discard,
    )

    zen_root = _build_fixture_root(tmp_path)
    window = MainWindow(initial_zen_dir=zen_root, initial_profile_name="Main")
    about = window.about_tab()
    chrome = window.chrome_tab()

    about.set_pref_value("zen.urlbar.behavior", "floating-on-type")
    about.set_pref_value("zen.glance.activation-modifiers", "alt")
    chrome._urlbar_blur_cb.setChecked(True)
    chrome._urlbar_blur_spin.setValue(14)
    chrome._tab_height_cb.setChecked(True)
    chrome._tab_height_spin.setValue(46)

    changes = window._build_pending_changes()
    uj = next(c for c in changes if c.label == "user.js")
    css = next(c for c in changes if c.label == "chrome/userChrome.css")
    assert '"floating-on-type"' in uj.after
    assert '"alt"' in uj.after
    assert "blur(14px)" in css.after
    assert "height: 46px !important;" in css.after
    window.close()


def test_sidebar_navigation_quick_search_and_live_running_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ui.sidebar import NAV_SECTIONS
    from ui.theme import build_stylesheet, make_mono_font

    app = QApplication.instance() or QApplication([])
    assert app is not None
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Discard,
    )

    qss = build_stylesheet()
    assert "check-dark.svg" in qss
    assert make_mono_font(9.5).families()[0] == "JetBrains Mono"

    zen_root = _build_fixture_root(tmp_path)
    window = MainWindow(initial_zen_dir=zen_root, initial_profile_name="Main")
    window.show()
    app.processEvents()

    for section in NAV_SECTIONS:
        window.navigate_to(section.section_id)
        assert window.sidebar().current_section() == section.section_id
    app.processEvents()

    window.navigate_to("layout")
    window._quick_search.setText("mousewheel")
    app.processEvents()
    assert window.sidebar().current_section() == "all"
    assert window.about_tab()._table.rowCount() >= 1

    window.about_tab().reset_pref("zen.mediacontrols.enabled")
    stopped_labels = {c.label for c in window._build_pending_changes(is_running=False)}
    running_labels = {c.label for c in window._build_pending_changes(is_running=True)}
    assert "prefs.js" in stopped_labels
    assert "prefs.js" not in running_labels

    # Verify Copy button beside about:config key writes the exact key to clipboard
    from PyQt6.QtWidgets import QPushButton

    copy_buttons = [
        b for b in window.about_tab().findChildren(QPushButton) if b.objectName() == "CopyKeyButton"
    ]
    assert len(copy_buttons) >= 40
    copy_buttons[0].click()
    cb = QApplication.clipboard()
    assert cb is not None and "." in cb.text()
    assert copy_buttons[0].text() == "Copied"

    window.close()
