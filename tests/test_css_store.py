"""Tests for core.css_store and core.css_catalog."""

from __future__ import annotations

from pathlib import Path

from core.css_catalog import format_file_css_url, parse_file_css_url, validate_css_color
from core.css_store import parse_user_chrome, update_user_chrome
from core.models import CssSectionConfig

SYNTHETIC_DEFAULT_CSS = """
/* Custom unrelated user rule */
#my-custom-rule {
    border: 2px solid green !important;
}

.toolbarbutton-1 {
    color: #FFFF00 !important;
    fill: #FFFF00 !important;
}
/* Larger tab favicons */
.tabbrowser-tab .tab-icon-image {
    width: 30px !important;
    height: 30px !important;
}
/* Shift top-toolbar items downward */
#nav-bar-customization-target,
#nav-bar-overflow-button,
#PanelUI-button {
    position: relative !important;
    top: 4px !important;
}
/* Shift window control buttons (min/max/close) downward */
.titlebar-buttonbox-container {
    position: relative !important;
    top: 4px !important;
}
#zen-essentials-container
> .tabbrowser-tab:nth-child(1)
.tab-icon-stack {
    width: 22px !important;
    height: 22px !important;
    min-width: 22px !important;
    min-height: 22px !important;
}
#zen-library-download-list {
    display: none !important;
}
#zen-library-panel {
    display: flex !important;
    & #zen-library-side {
        & #zen-library-header {
            display: none !important;
        }
        & #zen-library-footer {
            order: 1 !important;
            & [data-l10n-id="library-footer-donate-button"] {
                display: none !important;
            }
        }
        & #zen-library-sidebar-tabs {
            & .zen-library-tab:not([data-section="downloads"], [data-section="history"]) {
                display: none !important;
            }
            & .zen-library-tab {
                --zen-library-sprite-size: 18px !important;
                & label {
                    display: none !important;
                }
            }
        }
    }
    & .zen-library-tab-icon-image {
        --fill: rgba(255, 255, 255, 0.1) !important;
        --stroke: rgba(255, 255, 255, 0.6) !important;
    }
}
:root,
zen-workspace {
    --zen-tabs-top-offset: 12vh;
}
zen-workspace {
    display: flex !important;
}
zen-workspace .workspace-arrowscrollbox {
    margin-top: var(--zen-tabs-top-offset, 10vh) !important;
}
zen-workspace .zen-workspace-empty-space {
    display: none !important;
}
"""


def test_parse_adopts_default_style_rules(tmp_path: Path) -> None:
    parsed = parse_user_chrome(SYNTHETIC_DEFAULT_CSS, tmp_path / "userChrome.css")
    cfg = parsed.config
    assert cfg.toolbar_color_enabled is True
    assert cfg.toolbar_color == "#FFFF00"
    assert cfg.favicon_size_enabled is True
    assert cfg.favicon_size_px == 30
    assert cfg.toolbar_offset_px == 4
    assert cfg.window_controls_offset_px == 4
    assert cfg.essentials_icon_enabled is True
    assert cfg.essentials_icon_index == 1
    assert cfg.essentials_icon_size_px == 22
    assert cfg.hide_library_download_list is True
    assert cfg.library_panel_enabled is True
    assert cfg.library_close_side == "right"
    assert cfg.library_hide_header is True
    assert cfg.library_hide_donate is True
    assert cfg.library_tabs_filter == "downloads_history"
    assert cfg.library_hide_tab_labels is True
    assert cfg.library_sprite_size_px == 18
    assert cfg.tabs_top_offset_enabled is True
    assert cfg.tabs_top_offset_vh == 12


def test_update_replaces_adopted_rules_without_duplication(tmp_path: Path) -> None:
    parsed = parse_user_chrome(SYNTHETIC_DEFAULT_CSS, tmp_path / "userChrome.css")
    updated_cfg = CssSectionConfig(
        toolbar_color_enabled=True,
        toolbar_color="#00FFAA",
        favicon_size_enabled=True,
        favicon_size_px=24,
        library_panel_enabled=True,
        library_close_side="left",
        hide_workspace_indicator=True,
        hide_new_tab_button=True,
        hide_workspace_switcher=True,
        hide_sidebar_media_player=True,
        hide_sleeping_tab_icon=True,
    )
    output = update_user_chrome(parsed, updated_cfg)
    assert "#my-custom-rule" in output
    assert output.count(".tabbrowser-tab .tab-icon-image") == 1
    assert output.count("#zen-library-panel {") == 1
    assert "order: -1 !important;" in output
    assert "margin-right: 28px !important;" in output
    assert "width: 24px !important;" in output
    assert "#zen-create-new-button" in output
    assert ".tab-throbber-sleeping" in output

    reparsed = parse_user_chrome(output, tmp_path / "userChrome.css")
    assert reparsed.detected_sections == ()
    assert reparsed.config == updated_cfg
    assert update_user_chrome(reparsed, updated_cfg) == output


def test_file_css_url_round_trip_with_spaces(tmp_path: Path) -> None:
    icon = tmp_path / "my icons" / "settings icon.svg"
    icon.parent.mkdir(parents=True)
    icon.write_text("<svg/>", encoding="utf-8")

    css_url = format_file_css_url(str(icon), quoted=True)
    assert css_url.startswith('url("file://')
    assert "%20" in css_url
    assert parse_file_css_url(css_url) == str(icon.resolve())

    bare = format_file_css_url(str(icon), quoted=False)
    assert bare.startswith("url(file://")
    assert parse_file_css_url(bare) == str(icon.resolve())


def test_validate_css_color_blocks_injection() -> None:
    assert validate_css_color("#ff00aa", "#FFFFFF") == "#ff00aa"
    assert validate_css_color("#12345", "#FFFFFF") == "#FFFFFF"
    assert validate_css_color("rgba(255, 255, 255, 0.5)", "#FFFFFF") == "rgba(255, 255, 255, 0.5)"
    assert validate_css_color("rgba(10, 20, 30, 1.0)", "#FFFFFF") == "rgba(10, 20, 30, 1.0)"
    assert validate_css_color("red; background: url(x)", "#FFFFFF") == "#FFFFFF"


def test_parse_file_css_url_rejects_remote_and_nul() -> None:
    assert parse_file_css_url('url("file://attacker.example/etc/icon.svg")') == ""
    assert parse_file_css_url('url("file:///tmp/a%00b.svg")') == ""


def test_preserves_header_comments_and_unrelated_rules(tmp_path: Path) -> None:
    css = (
        "/* Global file header comment */\n\n"
        "#PanelUI-menu-button .toolbarbutton-icon {\n"
        '    list-style-image: url("chrome://browser/skin/menu.svg") !important;\n'
        "}\n\n"
        "zen-workspace {\n"
        "    background: #112233 !important;\n"
        "}\n\n"
        ".toolbarbutton-1 {\n"
        "    color: #00FF00 !important;\n"
        "}\n\n"
        "/* Note before managed block */\n"
        "/* >>> zen-config-gui:start:favicon_size >>> */\n"
        ".tabbrowser-tab .tab-icon-image { width: 20px !important; height: 20px !important; }\n"
        "/* <<< zen-config-gui:end:favicon_size <<< */\n"
    )
    parsed = parse_user_chrome(css, tmp_path / "userChrome.css")
    assert parsed.config.dropdown_icon_enabled is False
    assert parsed.config.tabs_top_offset_enabled is False
    updated = update_user_chrome(parsed, parsed.config)
    assert "/* Global file header comment */" in updated
    assert "chrome://browser/skin/menu.svg" in updated
    assert "background: #112233 !important;" in updated
    assert "/* Note before managed block */" in updated


def test_library_panel_scopes_header_and_footer_checks(tmp_path: Path) -> None:
    css = (
        "#zen-library-panel {\n"
        "    & #zen-library-side {\n"
        "        order: -1 !important;\n"
        "        & #zen-library-header { flex: 1 !important; }\n"
        "        & #zen-library-footer { display: none !important; order: 1 !important; }\n"
        "    }\n"
        "}\n"
    )
    parsed = parse_user_chrome(css, tmp_path / "userChrome.css")
    assert parsed.config.library_hide_header is False
    assert parsed.config.library_close_side == "right"


def test_community_urlbar_and_tabs_round_trip(tmp_path: Path) -> None:
    empty = parse_user_chrome("", tmp_path / "userChrome.css", existed=False)
    cfg = CssSectionConfig(
        hide_urlbar_containers=True,
        urlbar_blur_enabled=True,
        urlbar_blur_px=12,
        urlbar_brightness_pct=65,
        urlbar_solid_bg=True,
        hide_tab_audio_overlay=True,
        tab_row_height_enabled=True,
        tab_row_height_px=48,
        essentials_active_bg_enabled=True,
        essentials_active_bg_color="rgba(255, 200, 0, 0.25)",
    )
    rendered = update_user_chrome(empty, cfg)
    assert "blur(12px) brightness(65%)" in rendered
    assert "var(--urlbar-box-bgcolor)" in rendered
    assert ".tab-audio-button" in rendered
    assert "height: 48px !important;" in rendered
    assert "rgba(255, 200, 0, 0.25)" in rendered

    reparsed = parse_user_chrome(rendered, tmp_path / "userChrome.css")
    assert reparsed.config == cfg
    assert update_user_chrome(reparsed, cfg) == rendered
