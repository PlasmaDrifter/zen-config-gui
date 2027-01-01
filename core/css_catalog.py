"""Section metadata and safe URI/color helpers for managed userChrome.css rules."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlparse

SECTION_ORDER: tuple[str, ...] = (
    "toolbar_color",
    "dropdown_icon",
    "favicon_size",
    "toolbar_offset",
    "window_controls_offset",
    "essentials_icon",
    "hide_library_download_list",
    "library_panel",
    "tabs_top_offset",
    "hide_workspace_indicator",
    "hide_new_tab_button",
    "hide_workspace_switcher",
    "hide_sidebar_media_player",
    "hide_sleeping_tab_icon",
    "hide_urlbar_containers",
    "urlbar_blur",
    "urlbar_solid_bg",
    "hide_tab_audio_overlay",
    "tab_row_height",
    "essentials_active_bg",
)

SECTION_LABELS: dict[str, str] = {
    "toolbar_color": "Toolbar button color",
    "dropdown_icon": "Settings dropdown icon",
    "favicon_size": "Tab favicon size",
    "toolbar_offset": "Top toolbar vertical offset",
    "window_controls_offset": "Window controls vertical offset",
    "essentials_icon": "Essentials tab icon size",
    "hide_library_download_list": "Hide Library hover download list",
    "library_panel": "Compact horizontal Library panel",
    "tabs_top_offset": "Compact tab strip top offset",
    "hide_workspace_indicator": "Hide Space / workspace indicator",
    "hide_new_tab_button": "Hide New Tab (+) button",
    "hide_workspace_switcher": "Hide workspace switcher button",
    "hide_sidebar_media_player": "Hide sidebar media player",
    "hide_sleeping_tab_icon": "Hide sleeping tab icon",
    "hide_urlbar_containers": "Hide container info in URL bar",
    "urlbar_blur": "Floating URL bar background blur",
    "urlbar_solid_bg": "Solid (non-transparent) URL bar background",
    "hide_tab_audio_overlay": "Hide tab mute / audio overlay",
    "tab_row_height": "Custom tab row height",
    "essentials_active_bg": "Active Essentials highlight color",
}

_SAFE_HEX_RE = re.compile(r"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})")
_SAFE_RGBA_RE = re.compile(
    r"rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(?:\s*,\s*(?:0|1(?:\.0+)?|0?\.\d+))?\s*\)"
)
_SAFE_NAMED_COLOR_RE = re.compile(r"[A-Za-z]{3,24}")


def validate_css_color(value: str, fallback: str) -> str:
    """Validate a CSS color literal to prevent stylesheet injection."""
    cleaned = value.strip()
    if (
        _SAFE_HEX_RE.fullmatch(cleaned)
        or _SAFE_RGBA_RE.fullmatch(cleaned)
        or _SAFE_NAMED_COLOR_RE.fullmatch(cleaned)
    ):
        return cleaned
    return fallback


def _reject_control_chars(value: str) -> str:
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("Path cannot contain control characters or NUL bytes.")
    return value


def format_file_css_url(file_path: str, *, quoted: bool = True) -> str:
    """Convert a local filesystem path into a properly escaped CSS url(file://...)."""
    cleaned = _reject_control_chars(file_path.strip())
    if not cleaned:
        return ""
    uri = Path(cleaned).expanduser().resolve().as_uri()
    if quoted:
        return f'url("{uri}")'
    return f"url({uri})"


def parse_file_css_url(css_value: str) -> str:
    """Extract a local filesystem path from a local CSS url(file://...) expression."""
    match = re.search(r'url\(\s*["\']?(file://[^"\')]+)["\']?\s*\)', css_value, re.IGNORECASE)
    if not match:
        return ""
    parsed = urlparse(match.group(1))
    if parsed.scheme != "file" or parsed.netloc not in ("", "localhost"):
        return ""
    decoded = unquote(parsed.path)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in decoded):
        return ""
    return decoded


def section_start_marker(section_id: str) -> str:
    return f"/* >>> zen-config-gui:start:{section_id} >>> */"


def section_end_marker(section_id: str) -> str:
    return f"/* <<< zen-config-gui:end:{section_id} <<< */"
