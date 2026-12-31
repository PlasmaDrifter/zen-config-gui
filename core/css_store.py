"""Brace-depth-aware userChrome.css parser, rule adopter, and managed generator."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, cast

from core.css_catalog import (
    SECTION_ORDER,
    format_file_css_url,
    parse_file_css_url,
    section_end_marker,
    section_start_marker,
    validate_css_color,
)
from core.models import CssFileData, CssSectionConfig

_START_MARKER_RE = re.compile(r"/\* >>> zen-config-gui:start:([a-z0-9_]+) >>> \*/")
_END_MARKER_RE = re.compile(r"/\* <<< zen-config-gui:end:([a-z0-9_]+) <<< \*/")
_PX_RE = re.compile(r"(-?\d+)\s*px", re.IGNORECASE)
_VH_RE = re.compile(r"(\d+)\s*vh", re.IGNORECASE)
_NTH_CHILD_RE = re.compile(r":nth-child\(\s*(\d+)\s*\)")
_PROP_RE = r"{prop}\s*:\s*([^;}}!]+)"


@dataclass(frozen=True)
class _CssBlock:
    start: int
    end: int
    selector: str
    body: str


@dataclass(frozen=True)
class _ManagedSpan:
    section_id: str
    start: int
    end: int
    body: str


def _clamp_int(value: int, low: int, high: int, fallback: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return fallback
    return max(low, min(high, value))


def _normalize_selector(selector: str) -> str:
    cleaned = _strip_css_comments(selector)
    return re.sub(r"\s+", " ", cleaned).strip()


def _strip_css_comments(text: str) -> str:
    """Linear-time CSS comment stripper (avoids backtracking regexes)."""
    out: list[str] = []
    pos = 0
    length = len(text)
    while pos < length:
        if text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            if end == -1:
                break
            pos = end + 2
            continue
        out.append(text[pos])
        pos += 1
    return "".join(out)


def _skip_css_string(text: str, pos: int) -> int:
    quote = text[pos]
    pos += 1
    while pos < len(text):
        if text[pos] == "\\":
            pos += 2
            continue
        if text[pos] == quote:
            return pos + 1
        pos += 1
    return len(text)


def _find_managed_spans(text: str) -> list[_ManagedSpan]:
    """Scan standalone managed comment markers outside CSS quoted strings."""
    spans: list[_ManagedSpan] = []
    open_section: str | None = None
    open_start = 0
    open_body_start = 0
    pos = 0
    length = len(text)

    while pos < length:
        if text[pos] in ('"', "'"):
            pos = _skip_css_string(text, pos)
            continue
        if text.startswith("/*", pos):
            comment_end = text.find("*/", pos + 2)
            if comment_end == -1:
                break
            token_end = comment_end + 2
            comment = text[pos:token_end]
            line_start = text.rfind("\n", 0, pos) + 1
            nl = text.find("\n", token_end)
            line_end = length if nl == -1 else nl
            standalone = (
                text[line_start:pos].strip() == "" and text[token_end:line_end].strip() == ""
            )
            if standalone:
                start_match = _START_MARKER_RE.fullmatch(comment)
                end_match = _END_MARKER_RE.fullmatch(comment)
                if start_match and start_match.group(1) in SECTION_ORDER and open_section is None:
                    open_section = start_match.group(1)
                    open_start = line_start
                    open_body_start = length if nl == -1 else nl + 1
                elif open_section is not None and end_match and open_section == end_match.group(1):
                    end_pos = length if nl == -1 else nl + 1
                    spans.append(
                        _ManagedSpan(
                            section_id=open_section,
                            start=open_start,
                            end=end_pos,
                            body=text[open_body_start:line_start],
                        )
                    )
                    open_section = None
            pos = token_end
            continue
        pos += 1
    return spans


def _iter_blocks(text: str) -> list[_CssBlock]:
    """Scan rule blocks at the current scope, keeping selector start free of stray comments."""
    blocks: list[_CssBlock] = []
    pos = 0
    length = len(text)
    selector_start: int | None = None

    while pos < length:
        ch = text[pos]
        if text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            pos = length if end == -1 else end + 2
            continue
        if ch in ('"', "'"):
            if selector_start is None:
                selector_start = pos
            pos = _skip_css_string(text, pos)
            continue
        if ch.isspace():
            pos += 1
            continue
        if ch == ";":
            # Property declaration at nested scope ends; reset selector tracking.
            selector_start = None
            pos += 1
            continue
        if ch == "{":
            start = pos if selector_start is None else selector_start
            selector_raw = text[start:pos]
            brace_open = pos
            depth = 1
            pos += 1
            while pos < length and depth > 0:
                if text.startswith("/*", pos):
                    end = text.find("*/", pos + 2)
                    pos = length if end == -1 else end + 2
                    continue
                if text[pos] in ('"', "'"):
                    pos = _skip_css_string(text, pos)
                    continue
                if text[pos] == "{":
                    depth += 1
                elif text[pos] == "}":
                    depth -= 1
                pos += 1
            if depth == 0:
                blocks.append(
                    _CssBlock(
                        start=start,
                        end=pos,
                        selector=_normalize_selector(selector_raw),
                        body=text[brace_open + 1 : pos - 1],
                    )
                )
            selector_start = None
            continue
        if selector_start is None:
            selector_start = pos
        pos += 1
    return blocks


def _extract_prop(body: str, prop: str) -> str | None:
    match = re.search(_PROP_RE.format(prop=re.escape(prop)), body, re.IGNORECASE)
    return match.group(1).strip() if match else None


def _extract_px(body: str, prop: str) -> int | None:
    val = _extract_prop(body, prop)
    if not val:
        return None
    match = _PX_RE.search(val)
    return int(match.group(1)) if match else None


def _is_tabs_offset_block(sel: str, body: str) -> bool:
    if sel == ":root, zen-workspace":
        return "--zen-tabs-top-offset" in body
    if sel == "zen-workspace":
        return "flex-direction: column" in body and "justify-content: flex-start" in body
    if sel == "zen-workspace .workspace-arrowscrollbox":
        return "--zen-tabs-top-offset" in body
    if sel == "zen-workspace .zen-workspace-empty-space":
        return "display: none" in body
    return False


def _classify_block(block: _CssBlock) -> str | None:
    sel = block.selector
    if sel in (".toolbarbutton-1", "toolbar button, .toolbarbutton-1"):
        return "toolbar_color"
    if sel in ("#PanelUI-menu-button", "#PanelUI-menu-button .toolbarbutton-icon"):
        return "dropdown_icon" if parse_file_css_url(block.body) else None
    if sel == ".tabbrowser-tab .tab-icon-image":
        return "favicon_size"
    if sel == "#nav-bar-customization-target, #nav-bar-overflow-button, #PanelUI-button":
        return "toolbar_offset"
    if sel == ".titlebar-buttonbox-container":
        return "window_controls_offset"
    if sel.startswith("#zen-essentials-container") and ".tab-icon-stack" in sel:
        return "essentials_icon"
    if sel == "#zen-library-download-list":
        return "hide_library_download_list"
    if sel == "#zen-library-panel":
        return "library_panel"
    if _is_tabs_offset_block(sel, block.body):
        return "tabs_top_offset"
    if ".zen-current-workspace-indicator" in sel:
        return "hide_workspace_indicator"
    if sel == "#zen-create-new-button":
        return "hide_new_tab_button"
    if sel == "#zen-workspaces-button":
        return "hide_workspace_switcher"
    if sel == ".zen-sidebar-media-player":
        return "hide_sidebar_media_player"
    if ".tab-throbber-sleeping" in sel:
        return "hide_sleeping_tab_icon"
    return None


def _apply_block_to_config(
    config: CssSectionConfig, section_id: str, block: _CssBlock
) -> CssSectionConfig:
    body = block.body
    sel = block.selector
    if section_id == "toolbar_color":
        color = _extract_prop(body, "color") or _extract_prop(body, "fill") or config.toolbar_color
        return replace(
            config,
            toolbar_color_enabled=True,
            toolbar_color=validate_css_color(color, config.toolbar_color),
            toolbar_include_generic_button="toolbar button" in sel,
        )
    if section_id == "dropdown_icon":
        path_str = parse_file_css_url(body)
        if path_str:
            return replace(config, dropdown_icon_enabled=True, dropdown_icon_path=path_str)
        return config
    if section_id == "favicon_size":
        px = _extract_px(body, "width") or _extract_px(body, "height") or config.favicon_size_px
        return replace(config, favicon_size_enabled=True, favicon_size_px=max(12, min(64, px)))
    if section_id == "toolbar_offset":
        px_opt = _extract_px(body, "top")
        val = config.toolbar_offset_px if px_opt is None else max(-20, min(40, px_opt))
        return replace(config, toolbar_offset_enabled=True, toolbar_offset_px=val)
    if section_id == "window_controls_offset":
        px_opt = _extract_px(body, "top")
        val = config.window_controls_offset_px if px_opt is None else max(-20, min(40, px_opt))
        return replace(config, window_controls_offset_enabled=True, window_controls_offset_px=val)
    if section_id == "essentials_icon":
        px = (
            _extract_px(body, "width")
            or _extract_px(body, "height")
            or config.essentials_icon_size_px
        )
        nth_match = _NTH_CHILD_RE.search(sel)
        idx = int(nth_match.group(1)) if nth_match else None
        return replace(
            config,
            essentials_icon_enabled=True,
            essentials_icon_index=idx,
            essentials_icon_size_px=max(12, min(64, px)),
        )
    if section_id == "hide_library_download_list":
        return replace(config, hide_library_download_list=True)
    if section_id == "library_panel":
        return _parse_library_panel(config, body)
    if section_id == "tabs_top_offset":
        vh_val = _extract_prop(body, "--zen-tabs-top-offset")
        if vh_val:
            match = _VH_RE.search(vh_val)
            if match:
                return replace(
                    config,
                    tabs_top_offset_enabled=True,
                    tabs_top_offset_vh=max(0, min(50, int(match.group(1)))),
                )
        return replace(config, tabs_top_offset_enabled=True)
    if section_id == "hide_workspace_indicator":
        return replace(config, hide_workspace_indicator=True)
    if section_id == "hide_new_tab_button":
        return replace(config, hide_new_tab_button=True)
    if section_id == "hide_workspace_switcher":
        return replace(config, hide_workspace_switcher=True)
    if section_id == "hide_sidebar_media_player":
        return replace(config, hide_sidebar_media_player=True)
    if section_id == "hide_sleeping_tab_icon":
        return replace(config, hide_sleeping_tab_icon=True)
    return config


def _find_nested_block(body: str, selector_fragment: str) -> _CssBlock | None:
    """Recursively locate a nested CSS rule whose normalized selector contains fragment."""
    for block in _iter_blocks(body):
        if selector_fragment in block.selector:
            return block
        found = _find_nested_block(block.body, selector_fragment)
        if found is not None:
            return found
    return None


def _parse_library_panel(config: CssSectionConfig, body: str) -> CssSectionConfig:
    header_block = _find_nested_block(body, "#zen-library-header")
    hide_header = header_block is not None and bool(
        re.search(r"display\s*:\s*none\b", header_block.body, re.IGNORECASE)
    )

    footer_block = _find_nested_block(body, "#zen-library-footer")
    close_side = config.library_close_side
    hide_donate = False
    if footer_block is not None:
        order_match = re.search(r"\border\s*:\s*(-?\d+)", footer_block.body)
        if order_match:
            close_side = "left" if int(order_match.group(1)) < 0 else "right"
        hide_donate = "library-footer-donate-button" in footer_block.body

    tabs_block = _find_nested_block(body, "#zen-library-sidebar-tabs")
    tabs_body = tabs_block.body if tabs_block is not None else ""
    tabs_filter: Literal["downloads_history", "all"] = (
        "downloads_history"
        if 'not([data-section="downloads"], [data-section="history"])' in tabs_body
        else "all"
    )
    tab_label_block = _find_nested_block(tabs_body, "label")
    hide_labels = tab_label_block is not None and bool(
        re.search(r"display\s*:\s*none\b", tab_label_block.body, re.IGNORECASE)
    )
    sprite_px = _extract_px(tabs_body, "--zen-library-sprite-size") or config.library_sprite_size_px

    icon_block = _find_nested_block(body, ".zen-library-tab-icon-image")
    icon_body = icon_block.body if icon_block is not None else body
    fill_val = _extract_prop(icon_body, "--fill") or config.library_icon_fill
    stroke_val = _extract_prop(icon_body, "--stroke") or config.library_icon_stroke
    return replace(
        config,
        library_panel_enabled=True,
        library_hide_header=hide_header,
        library_close_side=cast(Literal["left", "right"], close_side),
        library_hide_donate=hide_donate,
        library_tabs_filter=tabs_filter,
        library_hide_tab_labels=hide_labels,
        library_sprite_size_px=max(10, min(40, sprite_px)),
        library_icon_fill=validate_css_color(fill_val, config.library_icon_fill),
        library_icon_stroke=validate_css_color(stroke_val, config.library_icon_stroke),
    )


def _overlaps_any(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(start < span_end and end > span_start for span_start, span_end in spans)


def parse_user_chrome(text: str, path: Path, *, existed: bool = True) -> CssFileData:
    """Parse userChrome.css into structured config while tracking managed/detected sections."""
    config = CssSectionConfig()
    detected: list[str] = []
    managed: list[str] = []

    managed_entries = _find_managed_spans(text)
    managed_spans = [(m.start, m.end) for m in managed_entries]
    for entry in managed_entries:
        if entry.section_id not in managed:
            managed.append(entry.section_id)
        for block in _iter_blocks(entry.body):
            classified = _classify_block(block) or entry.section_id
            if classified == entry.section_id:
                config = _apply_block_to_config(config, entry.section_id, block)

    for block in _iter_blocks(text):
        if _overlaps_any(block.start, block.end, managed_spans):
            continue
        section_id = _classify_block(block)
        if section_id is None:
            continue
        if section_id not in detected:
            detected.append(section_id)
        if section_id not in managed:
            config = _apply_block_to_config(config, section_id, block)

    return CssFileData(
        path=path,
        existed=existed,
        raw_text=text,
        config=config,
        detected_sections=tuple(detected),
        managed_sections=tuple(managed),
    )


def load_user_chrome(path: Path) -> CssFileData:
    """Load and parse chrome/userChrome.css from disk."""
    if not path.is_file():
        return parse_user_chrome("", path, existed=False)
    return parse_user_chrome(path.read_text(encoding="utf-8", errors="replace"), path, existed=True)


def _render_library_panel(config: CssSectionConfig) -> str:
    order = "-1" if config.library_close_side == "left" else "1"
    margin_prop = "margin-right" if config.library_close_side == "left" else "margin-left"
    sprite_px = _clamp_int(config.library_sprite_size_px, 10, 40, 18)
    fill = validate_css_color(config.library_icon_fill, "rgba(255, 255, 255, 0.1)")
    stroke = validate_css_color(config.library_icon_stroke, "rgba(255, 255, 255, 0.6)")
    parts: list[str] = [
        "#zen-library-panel {",
        "    display: flex !important;",
        "    flex-direction: column !important;",
        "",
        "    & #zen-library-side {",
        "        display: flex !important;",
        "        flex-direction: row !important;",
        "        align-items: center !important;",
        "        height: auto !important;",
        "        min-height: 40px !important;",
        "        min-width: 100% !important;",
        "        width: 100% !important;",
        "        background: none !important;",
        "        box-shadow: none !important;",
        "        padding: 6px 10px !important;",
        "        box-sizing: border-box !important;",
        "        position: relative !important;",
        "        border-bottom: 1px solid color-mix(in srgb, currentColor 8%, transparent) !important;",
    ]
    if config.library_hide_header:
        parts.extend(
            [
                "",
                "        & #zen-library-header {",
                "            display: none !important;",
                "        }",
            ]
        )
    parts.extend(
        [
            "",
            "        & #zen-library-footer {",
            f"            order: {order} !important;",
            "            display: flex !important;",
            "            padding: 0 !important;",
            "            margin: 0 !important;",
            "            background: transparent !important;",
            "            border: none !important;",
            "            box-shadow: none !important;",
        ]
    )
    if config.library_hide_donate:
        parts.extend(
            [
                "",
                "            /* Remove the donate button completely */",
                '            & [data-l10n-id="library-footer-donate-button"],',
                '            & toolbarbutton[image*="heart"],',
                "            & toolbarbutton:last-child:not(:first-child) {",
                "                display: none !important;",
                "            }",
            ]
        )
    parts.extend(
        [
            "",
            "            /* Close library button */",
            "            & .toolbarbutton-1 {",
            "                width: 28px !important;",
            "                height: 28px !important;",
            "                padding: 4px !important;",
            "                margin: 0 !important;",
            "                display: flex !important;",
            "                align-items: center !important;",
            "                justify-content: center !important;",
            "                border-radius: 8px !important;",
            "                cursor: pointer !important;",
            "            }",
            "        }",
            "",
            "        & #zen-library-sidebar-tabs {",
            "            display: flex !important;",
            "            flex-direction: row !important;",
            "            justify-content: center !important;",
            "            align-items: center !important;",
            "            flex: 1 !important;",
            "            gap: 8px !important;",
            "            padding: 0 !important;",
            "            margin: 0 !important;",
            f"            {margin_prop}: 28px !important;",
            "            height: auto !important;",
            "            position: static !important;",
        ]
    )
    if config.library_tabs_filter == "downloads_history":
        parts.extend(
            [
                "",
                "            /* Only keep Downloads and History tabs */",
                '            & .zen-library-tab:not([data-section="downloads"], [data-section="history"]) {',
                "                display: none !important;",
                "            }",
            ]
        )
    parts.extend(
        [
            "",
            "            & .zen-library-tab {",
            f"                --zen-library-sprite-size: {sprite_px}px !important;",
            "                height: 28px !important;",
            "                width: 28px !important;",
            "                padding: 0 !important;",
            "                margin: 0 !important;",
            "                flex-direction: row !important;",
            "                justify-content: center !important;",
            "                align-items: center !important;",
            "                cursor: pointer !important;",
        ]
    )
    if config.library_hide_tab_labels:
        parts.extend(
            [
                "",
                "                & label {",
                "                    display: none !important;",
                "                }",
            ]
        )
    parts.extend(
        [
            "            }",
            "        }",
            "    }",
            "",
            "    & .zen-library-tab-icon-image {",
            f"        --fill: {fill} !important;",
            f"        --stroke: {stroke} !important;",
            "    }",
            "",
            "    & #zen-library-content {",
            "        flex: 1 1 auto !important;",
            "        min-height: 0 !important;",
            "        margin-top: 0 !important;",
            "        overflow: hidden !important;",
            "",
            "        & .zen-library-section {",
            "            max-width: 100% !important;",
            "        }",
            "    }",
            "}",
        ]
    )
    return "\n".join(parts)


def render_section(section_id: str, config: CssSectionConfig) -> str | None:
    """Render CSS body for a single managed section, or None if disabled."""
    if section_id == "toolbar_color" and config.toolbar_color_enabled:
        color = validate_css_color(config.toolbar_color, "#FFFF00")
        sel = (
            "toolbar button,\n.toolbarbutton-1"
            if config.toolbar_include_generic_button
            else ".toolbarbutton-1"
        )
        return f"/* Toolbar button color */\n{sel} {{\n    color: {color} !important;\n    fill: {color} !important;\n}}"
    if (
        section_id == "dropdown_icon"
        and config.dropdown_icon_enabled
        and config.dropdown_icon_path.strip()
    ):
        url = format_file_css_url(config.dropdown_icon_path, quoted=True)
        return (
            "/* Custom settings dropdown icon */\n"
            "#PanelUI-menu-button .toolbarbutton-icon {\n"
            f"    list-style-image: {url} !important;\n"
            "}"
        )
    if section_id == "favicon_size" and config.favicon_size_enabled:
        px = _clamp_int(config.favicon_size_px, 12, 64, 23)
        return (
            "/* Larger tab favicons */\n"
            ".tabbrowser-tab .tab-icon-image {\n"
            f"    width: {px}px !important;\n"
            f"    height: {px}px !important;\n"
            "}"
        )
    if section_id == "toolbar_offset" and config.toolbar_offset_enabled:
        top_px = _clamp_int(config.toolbar_offset_px, -20, 40, 4)
        return (
            "/* Shift top-toolbar items downward */\n"
            "#nav-bar-customization-target,\n"
            "#nav-bar-overflow-button,\n"
            "#PanelUI-button {\n"
            "    position: relative !important;\n"
            f"    top: {top_px}px !important;\n"
            "}"
        )
    if section_id == "window_controls_offset" and config.window_controls_offset_enabled:
        top_px = _clamp_int(config.window_controls_offset_px, -20, 40, 4)
        return (
            "/* Shift window control buttons (min/max/close) downward */\n"
            ".titlebar-buttonbox-container {\n"
            "    position: relative !important;\n"
            f"    top: {top_px}px !important;\n"
            "}"
        )
    if section_id == "essentials_icon" and config.essentials_icon_enabled:
        px = _clamp_int(config.essentials_icon_size_px, 12, 64, 22)
        idx = config.essentials_icon_index
        target = f":nth-child({_clamp_int(idx, 1, 99, 1)})" if idx is not None else ""
        return (
            "/* Essentials tab icon stack size */\n"
            "#zen-essentials-container\n"
            f"> .tabbrowser-tab{target}\n"
            ".tab-icon-stack {\n"
            "    position: relative !important;\n"
            f"    width: {px}px !important;\n"
            f"    height: {px}px !important;\n"
            f"    min-width: {px}px !important;\n"
            f"    min-height: {px}px !important;\n"
            "}"
        )
    if section_id == "hide_library_download_list" and config.hide_library_download_list:
        return (
            "/* Disable the download popup stack when hovering over the Library icon */\n"
            "#zen-library-download-list {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "library_panel" and config.library_panel_enabled:
        return _render_library_panel(config)
    if section_id == "tabs_top_offset" and config.tabs_top_offset_enabled:
        vh = _clamp_int(config.tabs_top_offset_vh, 0, 50, 10)
        return (
            "/* Custom vertical placement for compact tab icons */\n"
            ":root,\n"
            "zen-workspace {\n"
            f"    --zen-tabs-top-offset: {vh}vh;\n"
            "}\n\n"
            "zen-workspace {\n"
            "    display: flex !important;\n"
            "    flex-direction: column !important;\n"
            "    justify-content: flex-start !important;\n"
            "}\n\n"
            "zen-workspace .workspace-arrowscrollbox {\n"
            "    margin-top: var(--zen-tabs-top-offset, 10vh) !important;\n"
            "    margin-bottom: auto !important;\n"
            "    max-height: calc(100% - var(--zen-tabs-top-offset, 10vh)) !important;\n"
            "}\n\n"
            "zen-workspace .zen-workspace-empty-space {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "hide_workspace_indicator" and config.hide_workspace_indicator:
        return (
            "/* Hide the Space selector */\n"
            ".zen-current-workspace-indicator,\n"
            "vbox.zen-workspace-tabs-section.zen-current-workspace-indicator {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "hide_new_tab_button" and config.hide_new_tab_button:
        return (
            "/* Hide the New tab button (plus sign) */\n"
            "#zen-create-new-button {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "hide_workspace_switcher" and config.hide_workspace_switcher:
        return (
            "/* Hide the workspace switcher button */\n"
            "#zen-workspaces-button {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "hide_sidebar_media_player" and config.hide_sidebar_media_player:
        return (
            "/* Hide the sidebar media player */\n"
            ".zen-sidebar-media-player {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "hide_sleeping_tab_icon" and config.hide_sleeping_tab_icon:
        return (
            "/* Hide sleeping tab icon */\n"
            ".tab-throbber-sleeping,\n"
            ".tab-icon-pending[pending] {\n"
            "    display: none !important;\n"
            "}"
        )
    return None


def _extend_start_for_attached_comment(text: str, start: int) -> int:
    """Include a single immediately preceding CSS comment line if it describes the rule."""
    prefix = text[:start].rstrip(" \t")
    if not prefix.endswith("\n"):
        return start
    line_end = len(prefix) - 1
    line_start = prefix.rfind("\n", 0, line_end) + 1
    line = prefix[line_start:line_end].strip()
    if line.startswith("/*") and line.endswith("*/") and "zen-config-gui:" not in line:
        return line_start
    return start


def _remove_spans(text: str, spans: list[tuple[int, int]]) -> str:
    if not spans:
        return text
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    parts: list[str] = []
    cursor = 0
    for start, end in merged:
        parts.append(text[cursor:start])
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


def update_user_chrome(file_data: CssFileData, new_config: CssSectionConfig) -> str:
    """Return updated userChrome.css text adopting matched rules and preserving custom CSS."""
    text = file_data.raw_text
    managed_entries = _find_managed_spans(text)
    managed_spans = [(entry.start, entry.end) for entry in managed_entries]
    spans_to_drop: list[tuple[int, int]] = list(managed_spans)

    for block in _iter_blocks(text):
        if _overlaps_any(block.start, block.end, managed_spans):
            continue
        section_id = _classify_block(block)
        if section_id is not None:
            drop_start = _extend_start_for_attached_comment(text, block.start)
            if not _overlaps_any(drop_start, block.end, managed_spans):
                spans_to_drop.append((drop_start, block.end))
            else:
                spans_to_drop.append((block.start, block.end))

    remainder = _remove_spans(text, spans_to_drop)
    remainder = re.sub(r"\n{3,}", "\n\n", remainder).strip()

    managed_blocks: list[str] = []
    for section_id in SECTION_ORDER:
        rendered = render_section(section_id, new_config)
        if rendered is not None:
            managed_blocks.append(
                f"{section_start_marker(section_id)}\n{rendered}\n{section_end_marker(section_id)}"
            )

    sections_text = "\n\n".join(managed_blocks)
    if remainder and sections_text:
        return f"{remainder}\n\n{sections_text}\n"
    if sections_text:
        return f"{sections_text}\n"
    return f"{remainder}\n" if remainder else ""
