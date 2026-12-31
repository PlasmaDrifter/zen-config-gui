"""Tests for core.zen_mods."""

from __future__ import annotations

import json
from pathlib import Path

from core.zen_mods import load_zen_mods_summary


def test_load_zen_mods_summary_from_json_and_prefs(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    chrome = profile / "chrome"
    chrome.mkdir(parents=True)
    icon = tmp_path / "custom.svg"
    icon.write_text("<svg/>", encoding="utf-8")

    (profile / "zen-themes.json").write_text(
        json.dumps(
            {
                "id1": {"name": "Remove Tab X"},
                "id2": {"name": "Hide Inactive Workspaces"},
                "id3": {"name": "Disable Status Bar"},
                "id4": {"name": "Old Mod", "disabled": True},
            }
        ),
        encoding="utf-8",
    )
    (chrome / "zen-themes.css").write_text("/* css */\n", encoding="utf-8")

    summary = load_zen_mods_summary(
        profile,
        {"theme.custom_menubutton.custom": f"url({icon.resolve().as_uri()})"},
    )
    assert len(summary.enabled_mods) == 3
    assert summary.disabled_mods == ("Old Mod",)
    assert summary.remove_tab_x is True
    assert summary.hide_inactive_workspaces is True
    assert summary.disable_status_bar is True
    assert summary.custom_menubutton_path == str(icon.resolve())
    assert summary.css_size_bytes > 0


def test_load_zen_mods_summary_falls_back_to_css_headers(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    chrome = profile / "chrome"
    chrome.mkdir(parents=True)
    (chrome / "zen-themes.css").write_text(
        "/* Name: Custom MenuButton */\n/* Name: Remove Tab X */\n/* Name: Remove Tab X */\n",
        encoding="utf-8",
    )
    summary = load_zen_mods_summary(
        profile,
        {"theme.custom_menubutton.custom": 'url("file://evil.example/x.svg")'},
    )
    assert summary.enabled_mods == ("Custom MenuButton", "Remove Tab X")
    assert summary.custom_menubutton_path == ""
