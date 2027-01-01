"""Immutable data models for Zen Browser profile and configuration management."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

PrefType = Literal["bool", "int", "str"]
PrefValue = bool | int | str
CloseSide = Literal["left", "right"]
LibraryTabsFilter = Literal["downloads_history", "all"]


@dataclass(frozen=True)
class ProfileStatus:
    """Represents a single Zen Browser profile entry from profiles.ini."""

    section: str
    name: str
    raw_path: str
    path: Path
    is_relative: bool
    is_default_flag: bool
    install_keys: tuple[str, ...]
    exists: bool
    is_running: bool
    lock_pid: int | None


@dataclass(frozen=True)
class ProfilesIniDocument:
    """Parsed snapshot of a Zen root directory's profiles.ini."""

    zen_root: Path
    ini_path: Path
    raw_text: str
    profiles: tuple[ProfileStatus, ...]
    install_defaults: tuple[tuple[str, str], ...]
    stale_install_defaults: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PrefSpec:
    """Metadata describing a curated about:config preference."""

    key: str
    label: str
    category: str
    pref_type: PrefType
    description: str
    default_value: PrefValue | None = None
    min_val: int | None = None
    max_val: int | None = None
    step: int = 1
    inverted_bool_label: str | None = None
    hint: str | None = None
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class PrefEntry:
    """A single parsed user_pref(key, value); entry."""

    key: str
    value: PrefValue
    pref_type: PrefType
    raw_value: str
    span: tuple[int, int]
    managed: bool


@dataclass(frozen=True)
class PrefFileData:
    """Parsed contents of user.js or prefs.js."""

    path: Path
    existed: bool
    raw_text: str
    entries: tuple[PrefEntry, ...]
    duplicates: tuple[str, ...]
    has_managed_block: bool

    def as_map(self) -> dict[str, PrefEntry]:
        """Return the effective last-wins mapping of preference keys."""
        result: dict[str, PrefEntry] = {}
        for entry in self.entries:
            result[entry.key] = entry
        return result


@dataclass(frozen=True)
class CssSectionConfig:
    """Structured configuration for managed userChrome.css rules."""

    toolbar_color_enabled: bool = False
    toolbar_color: str = "#FFFF00"
    toolbar_include_generic_button: bool = False

    dropdown_icon_enabled: bool = False
    dropdown_icon_path: str = ""

    favicon_size_enabled: bool = False
    favicon_size_px: int = 23

    toolbar_offset_enabled: bool = False
    toolbar_offset_px: int = 4

    window_controls_offset_enabled: bool = False
    window_controls_offset_px: int = 4

    essentials_icon_enabled: bool = False
    essentials_icon_index: int | None = 1
    essentials_icon_size_px: int = 22

    hide_library_download_list: bool = False

    library_panel_enabled: bool = False
    library_hide_header: bool = True
    library_close_side: CloseSide = "left"
    library_hide_donate: bool = True
    library_tabs_filter: LibraryTabsFilter = "downloads_history"
    library_hide_tab_labels: bool = True
    library_sprite_size_px: int = 18
    library_icon_fill: str = "rgba(255, 255, 255, 0.1)"
    library_icon_stroke: str = "rgba(255, 255, 255, 0.6)"

    tabs_top_offset_enabled: bool = False
    tabs_top_offset_vh: int = 10

    hide_workspace_indicator: bool = False
    hide_new_tab_button: bool = False
    hide_workspace_switcher: bool = False
    hide_sidebar_media_player: bool = False
    hide_sleeping_tab_icon: bool = False

    hide_urlbar_containers: bool = False
    urlbar_blur_enabled: bool = False
    urlbar_blur_px: int = 10
    urlbar_brightness_pct: int = 70
    urlbar_solid_bg: bool = False
    hide_tab_audio_overlay: bool = False
    tab_row_height_enabled: bool = False
    tab_row_height_px: int = 40
    essentials_active_bg_enabled: bool = False
    essentials_active_bg_color: str = "rgba(255, 255, 255, 0.2)"


@dataclass(frozen=True)
class CssFileData:
    """Parsed userChrome.css file state and extracted structured config."""

    path: Path
    existed: bool
    raw_text: str
    config: CssSectionConfig
    detected_sections: tuple[str, ...]
    managed_sections: tuple[str, ...]


@dataclass(frozen=True)
class FileChange:
    """Pending file mutation with unified diff preview."""

    label: str
    path: Path
    before: str
    after: str
    diff_text: str
    existed: bool


@dataclass(frozen=True)
class BackupSnapshot:
    """Metadata for a timestamped backup directory."""

    snapshot_dir: Path
    timestamp: str
    files: tuple[str, ...]
