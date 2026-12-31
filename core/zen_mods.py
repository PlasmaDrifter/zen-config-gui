"""Read-only inspector for installed Zen Browser Mods (zen-themes.json / zen-themes.css)."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from core.css_catalog import parse_file_css_url
from core.models import PrefValue

_CSS_NAME_RE = re.compile(r"/\*\s*Name:\s*([^*]+?)\s*\*/")
_CUSTOM_MENUBUTTON_PREF = "theme.custom_menubutton.custom"


@dataclass(frozen=True)
class ZenModsSummary:
    """Read-only summary of installed Zen Mods and recognized visual prefs."""

    enabled_mods: tuple[str, ...] = ()
    disabled_mods: tuple[str, ...] = ()
    css_size_bytes: int = 0
    custom_menubutton_path: str = ""
    remove_tab_x: bool = False
    hide_inactive_workspaces: bool = False
    disable_status_bar: bool = False


def _load_mod_names(profile_path: Path) -> tuple[list[str], list[str]]:
    enabled: list[str] = []
    disabled: list[str] = []
    themes_json = profile_path / "zen-themes.json"
    if themes_json.is_file() and not themes_json.is_symlink():
        try:
            raw = json.loads(themes_json.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            raw = None
        if isinstance(raw, dict):
            for item in raw.values():
                if not isinstance(item, dict):
                    continue
                name = item.get("name")
                if not isinstance(name, str) or not name.strip():
                    continue
                if item.get("disabled") is True:
                    disabled.append(name.strip())
                else:
                    enabled.append(name.strip())
            if enabled or disabled:
                return enabled, disabled

    themes_css = profile_path / "chrome" / "zen-themes.css"
    if themes_css.is_file() and not themes_css.is_symlink():
        try:
            text = themes_css.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return enabled, disabled
        seen: set[str] = set()
        for match in _CSS_NAME_RE.finditer(text):
            name = match.group(1).strip()
            if name and name not in seen:
                seen.add(name)
                enabled.append(name)
    return enabled, disabled


def load_zen_mods_summary(
    profile_path: Path,
    prefs_map: Mapping[str, PrefValue],
) -> ZenModsSummary:
    """Inspect a profile's Zen Mods metadata without modifying any files."""
    enabled, disabled = _load_mod_names(profile_path)
    themes_css = profile_path / "chrome" / "zen-themes.css"
    css_size = 0
    if themes_css.is_file() and not themes_css.is_symlink():
        try:
            css_size = themes_css.stat().st_size
        except OSError:
            css_size = 0

    custom_icon_raw = prefs_map.get(_CUSTOM_MENUBUTTON_PREF)
    custom_icon_path = (
        parse_file_css_url(custom_icon_raw) if isinstance(custom_icon_raw, str) else ""
    )

    enabled_lower = {name.lower() for name in enabled}
    return ZenModsSummary(
        enabled_mods=tuple(enabled),
        disabled_mods=tuple(disabled),
        css_size_bytes=css_size,
        custom_menubutton_path=custom_icon_path,
        remove_tab_x="remove tab x" in enabled_lower,
        hide_inactive_workspaces="hide inactive workspaces" in enabled_lower,
        disable_status_bar="disable status bar" in enabled_lower,
    )
