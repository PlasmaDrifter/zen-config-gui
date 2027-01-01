"""Deterministic CSS section renderers for managed userChrome.css blocks."""

from __future__ import annotations

from core.css_catalog import format_file_css_url, validate_css_color
from core.models import CssSectionConfig


def clamp_int(value: int, low: int, high: int, fallback: int) -> int:
    """Return value clamped to [low, high], rejecting booleans and non-ints."""
    if isinstance(value, bool) or not isinstance(value, int):
        return fallback
    return max(low, min(high, value))


def _render_library_panel(config: CssSectionConfig) -> str:
    order = "-1" if config.library_close_side == "left" else "1"
    margin_prop = "margin-right" if config.library_close_side == "left" else "margin-left"
    sprite_px = clamp_int(config.library_sprite_size_px, 10, 40, 18)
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
        return (
            f"/* Toolbar button color */\n{sel} {{\n"
            f"    color: {color} !important;\n"
            f"    fill: {color} !important;\n}}"
        )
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
        px = clamp_int(config.favicon_size_px, 12, 64, 23)
        return (
            "/* Larger tab favicons */\n"
            ".tabbrowser-tab .tab-icon-image {\n"
            f"    width: {px}px !important;\n"
            f"    height: {px}px !important;\n"
            "}"
        )
    if section_id == "toolbar_offset" and config.toolbar_offset_enabled:
        top_px = clamp_int(config.toolbar_offset_px, -20, 40, 4)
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
        top_px = clamp_int(config.window_controls_offset_px, -20, 40, 4)
        return (
            "/* Shift window control buttons (min/max/close) downward */\n"
            ".titlebar-buttonbox-container {\n"
            "    position: relative !important;\n"
            f"    top: {top_px}px !important;\n"
            "}"
        )
    if section_id == "essentials_icon" and config.essentials_icon_enabled:
        px = clamp_int(config.essentials_icon_size_px, 12, 64, 22)
        idx = config.essentials_icon_index
        target = f":nth-child({clamp_int(idx, 1, 99, 1)})" if idx is not None else ""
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
        vh = clamp_int(config.tabs_top_offset_vh, 0, 50, 10)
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
    return _render_extra_section(section_id, config)


def _render_extra_section(section_id: str, config: CssSectionConfig) -> str | None:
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
    if section_id == "hide_urlbar_containers" and config.hide_urlbar_containers:
        return (
            "/* Hide container indicators in the URL bar */\n"
            "#urlbar #userContext-label,\n"
            "#urlbar #userContext-indicator,\n"
            "#urlbar #userContext-icons {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "urlbar_blur" and config.urlbar_blur_enabled:
        blur_px = clamp_int(config.urlbar_blur_px, 0, 40, 10)
        bright_pct = clamp_int(config.urlbar_brightness_pct, 20, 100, 70)
        return (
            "/* Floating URL bar background blur */\n"
            '#browser:has(#urlbar[open][zen-floating-urlbar="true"]) .browserContainer {\n'
            "    pointer-events: none;\n"
            f"    filter: blur({blur_px}px) brightness({bright_pct}%) saturate(50%) opacity(70%) !important;\n"
            "}\n\n"
            "#browser .browserContainer {\n"
            "    transition: all 0.2s ease-in-out !important;\n"
            "}"
        )
    if section_id == "urlbar_solid_bg" and config.urlbar_solid_bg:
        return (
            "/* Remove excessive transparency from URL bar background */\n"
            "#urlbar-background {\n"
            "    background: var(--urlbar-box-bgcolor) !important;\n"
            "}\n\n"
            "#urlbar[open] > .urlbarView > .urlbarView-body-outer > .urlbarView-body-inner {\n"
            "    border-top: none !important;\n"
            "}"
        )
    if section_id == "hide_tab_audio_overlay" and config.hide_tab_audio_overlay:
        return (
            "/* Hide tab mute / audio overlay */\n"
            ".tab-audio-button,\n"
            ".tab-icon-overlay[muted],\n"
            ".tab-icon-overlay[soundplaying] {\n"
            "    display: none !important;\n"
            "}"
        )
    if section_id == "tab_row_height" and config.tab_row_height_enabled:
        px = clamp_int(config.tab_row_height_px, 20, 80, 40)
        return (
            "/* Custom tab row height */\n"
            ".zen-workspace-pinned-tabs-section .tab-stack,\n"
            ".zen-workspace-normal-tabs-section .tab-stack {\n"
            f"    height: {px}px !important;\n"
            "}"
        )
    if section_id == "essentials_active_bg" and config.essentials_active_bg_enabled:
        color = validate_css_color(config.essentials_active_bg_color, "rgba(255, 255, 255, 0.2)")
        return (
            "/* Active Essentials highlight background */\n"
            "#zen-essentials-container .tabbrowser-tab[selected] .tab-stack .tab-background::before {\n"
            f"    background-color: {color} !important;\n"
            "}"
        )
    return None
