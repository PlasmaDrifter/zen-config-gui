"""Tests for core.prefs_store."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.prefs_store import (
    format_pref_value,
    parse_pref_input,
    parse_pref_text,
    remove_keys_from_prefs_js,
    update_user_js,
)

SAMPLE_USER_JS = """// Optimize cache settings
user_pref("browser.cache.disk.enable", false);
user_pref("services.sync.engine.addons", false);
user_pref("services.sync.engine.addons", false);
user_pref("services.sync.engine.addons", false);
user_pref("browser.sessionstore.interval", 300000); // trailing comment
/* block comment with user_pref("ignored.pref", true); */
user_pref("custom.note", "hello // not a comment; \\"quoted\\"");
"""


def test_parse_pref_text_handles_comments_escapes_and_duplicates(tmp_path: Path) -> None:
    data = parse_pref_text(SAMPLE_USER_JS, tmp_path / "user.js")
    pref_map = data.as_map()
    assert pref_map["browser.cache.disk.enable"].value is False
    assert pref_map["browser.sessionstore.interval"].value == 300000
    assert pref_map["custom.note"].value == 'hello // not a comment; "quoted"'
    assert "ignored.pref" not in pref_map
    assert data.duplicates == ("services.sync.engine.addons",)


def test_update_user_js_adopts_updates_and_deduplicates(tmp_path: Path) -> None:
    data = parse_pref_text(SAMPLE_USER_JS, tmp_path / "user.js")
    updated = update_user_js(
        data,
        {
            "browser.cache.disk.enable": True,
            "mousewheel.min_line_scroll_amount": 135,
            "zen.mediacontrols.enabled": False,
        },
        removals={"browser.sessionstore.interval"},
        deduplicate=True,
    )
    reparsed = parse_pref_text(updated, tmp_path / "user.js")
    pref_map = reparsed.as_map()
    assert reparsed.has_managed_block is True
    assert reparsed.duplicates == ()
    assert pref_map["browser.cache.disk.enable"].value is True
    assert pref_map["browser.cache.disk.enable"].managed is True
    assert pref_map["mousewheel.min_line_scroll_amount"].value == 135
    assert "browser.sessionstore.interval" not in pref_map
    assert pref_map["custom.note"].value == 'hello // not a comment; "quoted"'
    assert updated.count("services.sync.engine.addons") == 1


def test_update_user_js_empty_managed_block_omits_markers(tmp_path: Path) -> None:
    data = parse_pref_text('user_pref("a.b", 1);\n', tmp_path / "user.js")
    updated = update_user_js(data, {}, removals={"a.b"})
    assert updated == ""


def test_remove_keys_from_prefs_js_refuses_when_running(tmp_path: Path) -> None:
    prefs = parse_pref_text(
        'user_pref("zen.mediacontrols.enabled", false);\nuser_pref("keep.me", 1);\n',
        tmp_path / "prefs.js",
    )
    with pytest.raises(RuntimeError, match="running"):
        remove_keys_from_prefs_js(prefs, {"zen.mediacontrols.enabled"}, is_running=True)

    cleaned = remove_keys_from_prefs_js(prefs, {"zen.mediacontrols.enabled"}, is_running=False)
    assert "zen.mediacontrols.enabled" not in cleaned
    assert 'user_pref("keep.me", 1);' in cleaned


def test_format_and_parse_pref_input() -> None:
    assert format_pref_value(True) == "true"
    assert format_pref_value(-1) == "-1"
    assert format_pref_value('a"b') == '"a\\"b"'
    assert parse_pref_input("yes", "bool") is True
    assert parse_pref_input("0", "bool") is False
    assert parse_pref_input("-42", "int") == -42
    with pytest.raises(ValueError):
        parse_pref_input("abc", "int")
    with pytest.raises(ValueError):
        parse_pref_input("maybe", "bool")


def test_managed_key_injection_and_markers_in_strings(tmp_path: Path) -> None:
    malicious = (
        "// >>> zen-config-gui:start >>>\n"
        'user_pref("a\\"); user_pref(\\"evil.pref\\", true); //", false);\n'
        'user_pref("extensions.webextensions.migrated.ublock0@raymondhill.net", true);\n'
        "// <<< zen-config-gui:end <<<\n"
        'user_pref("keep.str", "// >>> zen-config-gui:start >>>");\n'
        'user_pref("still.unmanaged", 7);\n'
    )
    data = parse_pref_text(malicious, tmp_path / "user.js")
    entries = data.as_map()
    assert entries["still.unmanaged"].managed is False

    updated = update_user_js(data, {"mousewheel.min_line_scroll_amount": 50})
    assert "evil.pref" not in updated
    assert "ublock0@raymondhill.net" in updated
    assert 'user_pref("still.unmanaged", 7);' in updated
