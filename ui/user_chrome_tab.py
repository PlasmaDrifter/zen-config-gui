"""userChrome.css workspace with hairline section pages and icon file:// URI helper."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import cast

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.css_catalog import SECTION_LABELS, format_file_css_url, validate_css_color
from core.models import CloseSide, CssFileData, CssSectionConfig, LibraryTabsFilter
from ui.theme import THEME
from ui.toggle_switch import ToggleSwitch


class UserChromeTab(QWidget):
    """Guided editor for all curated and live-profile userChrome.css sections."""

    config_changed = pyqtSignal()
    enable_stylesheets_requested = pyqtSignal()
    disable_remote_svg_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._file_data: CssFileData | None = None
        self._config = CssSectionConfig()
        self._suppress = False
        self._page_indices: dict[str, int] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        banner_box = QVBoxLayout()
        banner_box.setContentsMargins(0, 12, 0, 0)
        banner_box.setSpacing(8)

        self._ss_banner = QFrame()
        self._ss_banner.setObjectName("BannerWarning")
        ss_row = QHBoxLayout(self._ss_banner)
        ss_row.setContentsMargins(12, 8, 12, 8)
        ss_lbl = QLabel(
            "Stylesheets are currently disabled in about:config for this profile. "
            "userChrome.css rules will not load until enabled."
        )
        ss_lbl.setWordWrap(True)
        ss_row.addWidget(ss_lbl, stretch=1)
        ss_btn = QPushButton("Enable Stylesheets")
        ss_btn.clicked.connect(self.enable_stylesheets_requested.emit)
        ss_row.addWidget(ss_btn)
        self._ss_banner.setVisible(False)
        banner_box.addWidget(self._ss_banner)

        self._adopt_banner = QFrame()
        self._adopt_banner.setObjectName("BannerInfo")
        adopt_row = QHBoxLayout(self._adopt_banner)
        adopt_row.setContentsMargins(12, 8, 12, 8)
        self._adopt_label = QLabel()
        self._adopt_label.setTextFormat(Qt.TextFormat.PlainText)
        self._adopt_label.setWordWrap(True)
        adopt_row.addWidget(self._adopt_label, stretch=1)
        self._adopt_banner.setVisible(False)
        banner_box.addWidget(self._adopt_banner)
        outer.addLayout(banner_box)

        self._stack = QStackedWidget()
        pages = (
            ("css_toolbar", self._build_toolbar_icons_page()),
            ("css_urlbar", self._build_urlbar_tabs_page()),
            ("css_library", self._build_library_page()),
            ("css_visibility", self._build_visibility_offsets_page()),
        )
        for sid, widget in pages:
            self._page_indices[sid] = self._stack.addWidget(widget)
        outer.addWidget(self._stack, stretch=1)

    def _toggle(self) -> ToggleSwitch:
        sw = ToggleSwitch()
        sw.toggled.connect(self._on_widget_change)
        return sw

    def _spin(self, low: int, high: int, suffix: str, width: int = 116) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setSuffix(suffix)
        spin.setFixedWidth(width)
        spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        spin.valueChanged.connect(self._on_widget_change)
        return spin

    def _color_pair(
        self, default: str = "", *, width: int = 200, allow_alpha: bool = True
    ) -> tuple[QLineEdit, QPushButton]:
        edit = QLineEdit(default)
        edit.setFixedWidth(width)
        edit.textChanged.connect(self._on_widget_change)
        btn = QPushButton("Pick")
        btn.setFixedWidth(68)
        btn.clicked.connect(lambda: self._pick_color(edit, allow_alpha=allow_alpha))
        return edit, btn

    @staticmethod
    def _page_vbox() -> QVBoxLayout:
        vbox = QVBoxLayout()
        vbox.setContentsMargins(0, 0, 8, 18)
        vbox.setSpacing(0)
        return vbox

    @staticmethod
    def _wrap_scroll(builder_layout: QVBoxLayout) -> QScrollArea:
        builder_layout.addStretch(1)
        container = QWidget()
        container.setLayout(builder_layout)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(container)
        return scroll

    @staticmethod
    def _section_header(title: str) -> QFrame:
        head = QFrame()
        head.setObjectName("SectionHeaderRow")
        row = QHBoxLayout(head)
        row.setContentsMargins(2, 18, 2, 8)
        lbl = QLabel(title.upper())
        lbl.setObjectName("SectionHeading")
        row.addWidget(lbl)
        row.addStretch(1)
        return head

    @staticmethod
    def _row(title: str, meta: str, *controls: QWidget, indent: int = 4) -> QFrame:
        frame = QFrame()
        frame.setObjectName("SettingRow")
        row = QHBoxLayout(frame)
        row.setContentsMargins(indent, 13, 4, 13)
        row.setSpacing(14)

        info = QVBoxLayout()
        info.setSpacing(2)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("RowTitle")
        info.addWidget(title_lbl)
        if meta:
            meta_lbl = QLabel(meta)
            meta_lbl.setObjectName("KeyBadge")
            meta_lbl.setWordWrap(True)
            info.addWidget(meta_lbl)
        row.addLayout(info, stretch=1)
        for ctrl in controls:
            if isinstance(ctrl, ToggleSwitch) and not ctrl.accessibleName():
                ctrl.setAccessibleName(title)
            row.addWidget(ctrl)
        return frame

    def _build_toolbar_icons_page(self) -> QScrollArea:
        vbox = self._page_vbox()
        vbox.addWidget(self._section_header("Toolbar & Favicons"))

        self._tb_color_cb = self._toggle()
        self._tb_color_edit, self._tb_swatch = self._color_pair(
            "#FFFF00", width=116, allow_alpha=False
        )
        vbox.addWidget(
            self._row(
                "Toolbar button color",
                ".toolbarbutton-1 color override",
                self._tb_color_edit,
                self._tb_swatch,
                self._tb_color_cb,
            )
        )

        self._tb_generic_cb = self._toggle()
        vbox.addWidget(
            self._row(
                "Include generic 'toolbar button' selector",
                "Extends color rule beyond .toolbarbutton-1",
                self._tb_generic_cb,
                indent=24,
            )
        )

        self._favicon_cb = self._toggle()
        self._favicon_spin = self._spin(12, 64, " px")
        self._svg_btn = QPushButton("Fix sharp SVG")
        self._svg_btn.setToolTip("Set browser.tabs.remoteSVGIconDecoding = false")
        self._svg_btn.clicked.connect(self.disable_remote_svg_requested.emit)
        self._svg_btn.setVisible(False)
        vbox.addWidget(
            self._row(
                "Tab favicon size",
                ".tabbrowser-tab .tab-icon-image width & height",
                self._svg_btn,
                self._favicon_spin,
                self._favicon_cb,
            )
        )

        self._essentials_cb = self._toggle()
        self._essentials_target = QComboBox()
        self._essentials_target.setFixedWidth(150)
        self._essentials_target.addItem("All essentials", None)
        for idx in range(1, 13):
            self._essentials_target.addItem(f"Tab #{idx}", idx)
        self._essentials_target.currentIndexChanged.connect(self._on_widget_change)
        self._essentials_spin = self._spin(12, 64, " px")
        vbox.addWidget(
            self._row(
                "Essentials tab icon stack size",
                "Targets all Essentials or a specific tab index",
                self._essentials_target,
                self._essentials_spin,
                self._essentials_cb,
            )
        )

        vbox.addWidget(self._section_header("Settings Dropdown Icon"))
        self._dropdown_cb = self._toggle()
        vbox.addWidget(
            self._row(
                "Apply settings dropdown icon via userChrome.css",
                "Writes a local url(file://...) rule into userChrome.css",
                self._dropdown_cb,
            )
        )

        picker_frame = QFrame()
        picker_frame.setObjectName("SettingRow")
        picker_outer = QVBoxLayout(picker_frame)
        picker_outer.setContentsMargins(4, 13, 4, 13)
        picker_outer.setSpacing(8)
        picker_row = QHBoxLayout()
        picker_row.setSpacing(10)

        self._icon_preview = QLabel("No icon")
        self._icon_preview.setFixedSize(36, 36)
        self._icon_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_preview.setStyleSheet(
            f"border: 1px solid {THEME['border_strong']}; border-radius: 6px; "
            f"background: {THEME['control_bg']}; color: {THEME['text_dim']}; font-size: 9px;"
        )
        picker_row.addWidget(self._icon_preview)
        self._icon_path_edit = QLineEdit()
        self._icon_path_edit.setPlaceholderText(
            "Pick an SVG/PNG/ICO file to format as url(file://...)"
        )
        self._icon_path_edit.textChanged.connect(self._on_widget_change)
        picker_row.addWidget(self._icon_path_edit, stretch=1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_icon)
        picker_row.addWidget(browse_btn)
        copy_btn = QPushButton("Copy URL (Zen Mod)")
        copy_btn.clicked.connect(self._copy_icon_url)
        picker_row.addWidget(copy_btn)
        picker_outer.addLayout(picker_row)

        self._icon_url_preview = QLabel("")
        self._icon_url_preview.setTextFormat(Qt.TextFormat.PlainText)
        self._icon_url_preview.setObjectName("KeyBadge")
        self._icon_url_preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        picker_outer.addWidget(self._icon_url_preview)
        vbox.addWidget(picker_frame)
        return self._wrap_scroll(vbox)

    def _build_urlbar_tabs_page(self) -> QScrollArea:
        vbox = self._page_vbox()
        vbox.addWidget(self._section_header("URL Bar"))
        self._hide_containers_cb = self._toggle()
        vbox.addWidget(
            self._row(
                "Hide container indicators in URL bar",
                "Removes container badge labels inside the address bar",
                self._hide_containers_cb,
            )
        )
        self._urlbar_solid_cb = self._toggle()
        vbox.addWidget(
            self._row(
                "Solid (non-transparent) URL bar background",
                "Disables see-through background on expanded address bar",
                self._urlbar_solid_cb,
            )
        )
        self._urlbar_blur_cb = self._toggle()
        self._urlbar_blur_spin = self._spin(0, 40, " px", width=106)
        self._urlbar_bright_spin = self._spin(20, 100, " %", width=106)
        vbox.addWidget(
            self._row(
                "Floating URL bar backdrop blur & brightness",
                "backdrop-filter: blur(...) brightness(...)",
                self._urlbar_blur_spin,
                self._urlbar_bright_spin,
                self._urlbar_blur_cb,
            )
        )

        vbox.addWidget(self._section_header("Tabs & Essentials"))
        self._hide_audio_cb = self._toggle()
        vbox.addWidget(
            self._row(
                "Hide tab mute / audio overlay",
                "Keeps tab icons uncluttered during audio playback",
                self._hide_audio_cb,
            )
        )
        self._tab_height_cb = self._toggle()
        self._tab_height_spin = self._spin(20, 80, " px")
        vbox.addWidget(
            self._row(
                "Custom tab row height",
                "Overrides vertical sidebar tab row height",
                self._tab_height_spin,
                self._tab_height_cb,
            )
        )
        self._ess_bg_cb = self._toggle()
        self._ess_bg_edit, ess_bg_btn = self._color_pair()
        vbox.addWidget(
            self._row(
                "Active Essentials highlight color",
                "Hex or rgba(...) background for the selected Essential tab",
                self._ess_bg_edit,
                ess_bg_btn,
                self._ess_bg_cb,
            )
        )
        return self._wrap_scroll(vbox)

    def _build_library_page(self) -> QScrollArea:
        vbox = self._page_vbox()
        vbox.addWidget(self._section_header("Library Panel Layout"))
        self._lib_dl_cb = self._toggle()
        vbox.addWidget(
            self._row(
                "Disable download popup stack on Library icon hover",
                "Prevents hover preview stack over the Library button",
                self._lib_dl_cb,
            )
        )
        self._lib_panel_cb = self._toggle()
        vbox.addWidget(
            self._row(
                "Enable compact horizontal Library panel",
                "#zen-library-panel layout tweaks and options below",
                self._lib_panel_cb,
            )
        )

        self._lib_sub = QWidget()
        sub = QVBoxLayout(self._lib_sub)
        sub.setContentsMargins(0, 0, 0, 0)
        sub.setSpacing(0)

        self._lib_hide_header_cb = self._toggle()
        self._lib_hide_donate_cb = self._toggle()
        self._lib_hide_labels_cb = self._toggle()
        for title, meta, sw in (
            ("Hide library header", "Removes #zen-library-header bar", self._lib_hide_header_cb),
            (
                "Hide donate button",
                "Hides donation link inside Library footer",
                self._lib_hide_donate_cb,
            ),
            (
                "Hide tab labels (icons only)",
                "Shows compact icon strip without text captions",
                self._lib_hide_labels_cb,
            ),
        ):
            sub.addWidget(self._row(title, meta, sw, indent=24))

        self._lib_side_combo = QComboBox()
        self._lib_side_combo.setFixedWidth(196)
        self._lib_side_combo.addItem("Left (order: -1)", "left")
        self._lib_side_combo.addItem("Right (order: 1)", "right")
        self._lib_side_combo.currentIndexChanged.connect(self._on_widget_change)
        sub.addWidget(
            self._row(
                "Close button side",
                "Flexbox order of the panel close control",
                self._lib_side_combo,
                indent=24,
            )
        )

        self._lib_tabs_combo = QComboBox()
        self._lib_tabs_combo.setFixedWidth(250)
        self._lib_tabs_combo.addItem("Downloads & History only", "downloads_history")
        self._lib_tabs_combo.addItem("All tabs", "all")
        self._lib_tabs_combo.currentIndexChanged.connect(self._on_widget_change)
        sub.addWidget(
            self._row(
                "Visible Library tabs",
                "Controls which section tabs stay visible",
                self._lib_tabs_combo,
                indent=24,
            )
        )

        self._lib_sprite_spin = self._spin(10, 40, " px")
        sub.addWidget(
            self._row(
                "Icon sprite size",
                "Width and height of SVG icons inside the compact panel",
                self._lib_sprite_spin,
                indent=24,
            )
        )

        self._lib_fill_edit, fill_btn = self._color_pair()
        sub.addWidget(
            self._row(
                "Icon --fill",
                "CSS custom property for Library SVG fill color",
                self._lib_fill_edit,
                fill_btn,
                indent=24,
            )
        )
        self._lib_stroke_edit, stroke_btn = self._color_pair()
        sub.addWidget(
            self._row(
                "Icon --stroke",
                "CSS custom property for Library SVG stroke color",
                self._lib_stroke_edit,
                stroke_btn,
                indent=24,
            )
        )

        vbox.addWidget(self._lib_sub)
        return self._wrap_scroll(vbox)

    def _build_visibility_offsets_page(self) -> QScrollArea:
        vbox = self._page_vbox()
        vbox.addWidget(self._section_header("Offsets & Spacing"))
        self._tb_offset_cb = self._toggle()
        self._tb_offset_spin = self._spin(-20, 40, " px")
        self._win_offset_cb = self._toggle()
        self._win_offset_spin = self._spin(-20, 40, " px")
        self._tabs_top_cb = self._toggle()
        self._tabs_top_spin = self._spin(0, 50, " vh")
        for title, meta, spin, sw in (
            (
                "Shift top-toolbar items downward",
                "Vertical pixel offset for top toolbar items",
                self._tb_offset_spin,
                self._tb_offset_cb,
            ),
            (
                "Shift window controls downward",
                "Vertical offset for min / max / close buttons",
                self._win_offset_spin,
                self._win_offset_cb,
            ),
            (
                "Compact tab strip vertical offset",
                "--zen-tabs-top-offset viewport height percentage",
                self._tabs_top_spin,
                self._tabs_top_cb,
            ),
        ):
            vbox.addWidget(self._row(title, meta, spin, sw))

        vbox.addWidget(self._section_header("Hidden Sidebar & Tab Elements"))
        self._hide_ws_ind_cb = self._toggle()
        self._hide_new_tab_cb = self._toggle()
        self._hide_ws_sw_cb = self._toggle()
        self._hide_media_cb = self._toggle()
        self._hide_sleep_cb = self._toggle()
        for title, meta, sw in (
            (
                "Hide Space / workspace indicator",
                "Removes the active workspace header above tabs",
                self._hide_ws_ind_cb,
            ),
            (
                "Hide New Tab (+) button",
                "Removes the New Tab row from the sidebar strip",
                self._hide_new_tab_cb,
            ),
            (
                "Hide workspace switcher button",
                "Removes workspace switcher icons at sidebar bottom",
                self._hide_ws_sw_cb,
            ),
            (
                "Hide sidebar media player",
                "Suppresses the floating media playback widget via CSS",
                self._hide_media_cb,
            ),
            (
                "Hide sleeping tab icon",
                "Removes the sleeping/discarded overlay indicator on tabs",
                self._hide_sleep_cb,
            ),
        ):
            vbox.addWidget(self._row(title, meta, sw))
        return self._wrap_scroll(vbox)

    def set_section(self, section_id: str) -> None:
        idx = self._page_indices.get(section_id)
        if idx is not None:
            self._stack.setCurrentIndex(idx)

    def load_data(self, file_data: CssFileData) -> None:
        """Populate all CSS controls from parsed userChrome.css data."""
        self._file_data = file_data
        self._config = file_data.config
        self._apply_config_to_widgets(self._config)
        if file_data.detected_sections:
            names = ", ".join(SECTION_LABELS.get(s, s) for s in file_data.detected_sections)
            self._adopt_label.setText(
                f"Detected {len(file_data.detected_sections)} existing unmarked rule(s) "
                f"that will be adopted cleanly into managed blocks on save (no duplication): {names}"
            )
            self._adopt_banner.setVisible(True)
        else:
            self._adopt_banner.setVisible(False)

    def set_status_hints(
        self, *, stylesheets_enabled: bool, remote_svg_decoding: bool | None
    ) -> None:
        """Update warning banners tied to about:config flags."""
        self._ss_banner.setVisible(not stylesheets_enabled)
        need_svg_fix = (
            self._config.favicon_size_enabled
            and self._config.favicon_size_px >= 24
            and remote_svg_decoding is not False
        )
        self._svg_btn.setVisible(need_svg_fix)

    def current_config(self) -> CssSectionConfig:
        return self._config

    def file_data(self) -> CssFileData | None:
        return self._file_data

    def has_pending_changes(self) -> bool:
        return self._file_data is not None and self._config != self._file_data.config

    def _apply_config_to_widgets(self, cfg: CssSectionConfig) -> None:
        self._suppress = True
        try:
            self._tb_color_cb.setChecked(cfg.toolbar_color_enabled)
            self._tb_color_edit.setText(cfg.toolbar_color)
            self._tb_generic_cb.setChecked(cfg.toolbar_include_generic_button)
            self._favicon_cb.setChecked(cfg.favicon_size_enabled)
            self._favicon_spin.setValue(cfg.favicon_size_px)
            self._essentials_cb.setChecked(cfg.essentials_icon_enabled)
            idx_pos = self._essentials_target.findData(cfg.essentials_icon_index)
            self._essentials_target.setCurrentIndex(max(0, idx_pos))
            self._essentials_spin.setValue(cfg.essentials_icon_size_px)
            self._dropdown_cb.setChecked(cfg.dropdown_icon_enabled)
            self._icon_path_edit.setText(cfg.dropdown_icon_path)
            self._tb_offset_cb.setChecked(cfg.toolbar_offset_enabled)
            self._tb_offset_spin.setValue(cfg.toolbar_offset_px)
            self._win_offset_cb.setChecked(cfg.window_controls_offset_enabled)
            self._win_offset_spin.setValue(cfg.window_controls_offset_px)
            self._tabs_top_cb.setChecked(cfg.tabs_top_offset_enabled)
            self._tabs_top_spin.setValue(cfg.tabs_top_offset_vh)
            self._lib_dl_cb.setChecked(cfg.hide_library_download_list)
            self._lib_panel_cb.setChecked(cfg.library_panel_enabled)
            self._lib_hide_header_cb.setChecked(cfg.library_hide_header)
            self._lib_hide_donate_cb.setChecked(cfg.library_hide_donate)
            self._lib_hide_labels_cb.setChecked(cfg.library_hide_tab_labels)
            self._lib_side_combo.setCurrentIndex(
                max(0, self._lib_side_combo.findData(cfg.library_close_side))
            )
            self._lib_tabs_combo.setCurrentIndex(
                max(0, self._lib_tabs_combo.findData(cfg.library_tabs_filter))
            )
            self._lib_sprite_spin.setValue(cfg.library_sprite_size_px)
            self._lib_fill_edit.setText(cfg.library_icon_fill)
            self._lib_stroke_edit.setText(cfg.library_icon_stroke)
            self._lib_sub.setEnabled(cfg.library_panel_enabled)
            self._hide_ws_ind_cb.setChecked(cfg.hide_workspace_indicator)
            self._hide_new_tab_cb.setChecked(cfg.hide_new_tab_button)
            self._hide_ws_sw_cb.setChecked(cfg.hide_workspace_switcher)
            self._hide_media_cb.setChecked(cfg.hide_sidebar_media_player)
            self._hide_sleep_cb.setChecked(cfg.hide_sleeping_tab_icon)
            self._hide_containers_cb.setChecked(cfg.hide_urlbar_containers)
            self._urlbar_blur_cb.setChecked(cfg.urlbar_blur_enabled)
            self._urlbar_blur_spin.setValue(cfg.urlbar_blur_px)
            self._urlbar_bright_spin.setValue(cfg.urlbar_brightness_pct)
            self._urlbar_solid_cb.setChecked(cfg.urlbar_solid_bg)
            self._hide_audio_cb.setChecked(cfg.hide_tab_audio_overlay)
            self._tab_height_cb.setChecked(cfg.tab_row_height_enabled)
            self._tab_height_spin.setValue(cfg.tab_row_height_px)
            self._ess_bg_cb.setChecked(cfg.essentials_active_bg_enabled)
            self._ess_bg_edit.setText(cfg.essentials_active_bg_color)
        finally:
            self._suppress = False
        self._update_color_swatch()
        self._update_icon_preview()

    def _on_widget_change(self) -> None:
        if self._suppress:
            return
        self._lib_sub.setEnabled(self._lib_panel_cb.isChecked())
        tb_color = validate_css_color(self._tb_color_edit.text(), self._config.toolbar_color)
        fill = validate_css_color(self._lib_fill_edit.text(), self._config.library_icon_fill)
        stroke = validate_css_color(self._lib_stroke_edit.text(), self._config.library_icon_stroke)
        ess_bg = validate_css_color(
            self._ess_bg_edit.text(), self._config.essentials_active_bg_color
        )
        ess_data = self._essentials_target.currentData()
        ess_index = int(ess_data) if isinstance(ess_data, int) else None
        side = cast(CloseSide, str(self._lib_side_combo.currentData() or "left"))
        tabs_filter = cast(
            LibraryTabsFilter, str(self._lib_tabs_combo.currentData() or "downloads_history")
        )
        self._config = replace(
            self._config,
            toolbar_color_enabled=self._tb_color_cb.isChecked(),
            toolbar_color=tb_color,
            toolbar_include_generic_button=self._tb_generic_cb.isChecked(),
            dropdown_icon_enabled=self._dropdown_cb.isChecked(),
            dropdown_icon_path=self._icon_path_edit.text().strip(),
            favicon_size_enabled=self._favicon_cb.isChecked(),
            favicon_size_px=self._favicon_spin.value(),
            toolbar_offset_enabled=self._tb_offset_cb.isChecked(),
            toolbar_offset_px=self._tb_offset_spin.value(),
            window_controls_offset_enabled=self._win_offset_cb.isChecked(),
            window_controls_offset_px=self._win_offset_spin.value(),
            essentials_icon_enabled=self._essentials_cb.isChecked(),
            essentials_icon_index=ess_index,
            essentials_icon_size_px=self._essentials_spin.value(),
            hide_library_download_list=self._lib_dl_cb.isChecked(),
            library_panel_enabled=self._lib_panel_cb.isChecked(),
            library_hide_header=self._lib_hide_header_cb.isChecked(),
            library_close_side=side,
            library_hide_donate=self._lib_hide_donate_cb.isChecked(),
            library_tabs_filter=tabs_filter,
            library_hide_tab_labels=self._lib_hide_labels_cb.isChecked(),
            library_sprite_size_px=self._lib_sprite_spin.value(),
            library_icon_fill=fill,
            library_icon_stroke=stroke,
            tabs_top_offset_enabled=self._tabs_top_cb.isChecked(),
            tabs_top_offset_vh=self._tabs_top_spin.value(),
            hide_workspace_indicator=self._hide_ws_ind_cb.isChecked(),
            hide_new_tab_button=self._hide_new_tab_cb.isChecked(),
            hide_workspace_switcher=self._hide_ws_sw_cb.isChecked(),
            hide_sidebar_media_player=self._hide_media_cb.isChecked(),
            hide_sleeping_tab_icon=self._hide_sleep_cb.isChecked(),
            hide_urlbar_containers=self._hide_containers_cb.isChecked(),
            urlbar_blur_enabled=self._urlbar_blur_cb.isChecked(),
            urlbar_blur_px=self._urlbar_blur_spin.value(),
            urlbar_brightness_pct=self._urlbar_bright_spin.value(),
            urlbar_solid_bg=self._urlbar_solid_cb.isChecked(),
            hide_tab_audio_overlay=self._hide_audio_cb.isChecked(),
            tab_row_height_enabled=self._tab_height_cb.isChecked(),
            tab_row_height_px=self._tab_height_spin.value(),
            essentials_active_bg_enabled=self._ess_bg_cb.isChecked(),
            essentials_active_bg_color=ess_bg,
        )
        self._update_color_swatch()
        self._update_icon_preview()
        self.config_changed.emit()

    def _update_color_swatch(self) -> None:
        color = QColor(self._tb_color_edit.text().strip())
        if color.isValid():
            text_color = THEME["accent_ink"] if color.lightness() > 140 else THEME["text_bright"]
            self._tb_swatch.setStyleSheet(
                f"background-color: {color.name()}; color: {text_color}; "
                f"border: 1px solid {THEME['border_strong']}; border-radius: 6px; padding: 6px 10px;"
            )
        else:
            self._tb_swatch.setStyleSheet("")

    def _update_icon_preview(self) -> None:
        raw_path = self._icon_path_edit.text().strip()
        if not raw_path:
            self._icon_preview.setPixmap(QPixmap())
            self._icon_preview.setText("No icon")
            self._icon_url_preview.setText("")
            return
        candidate = Path(raw_path).expanduser()
        try:
            formatted = format_file_css_url(str(candidate), quoted=False)
        except (OSError, ValueError):
            formatted = ""
        self._icon_url_preview.setText(formatted)
        if candidate.is_file() and not candidate.is_symlink():
            try:
                size_bytes = candidate.stat().st_size
            except OSError:
                size_bytes = -1
            if 0 <= size_bytes <= 2 * 1024 * 1024:
                pm = QPixmap(str(candidate))
                if not pm.isNull():
                    self._icon_preview.setPixmap(
                        pm.scaled(
                            28,
                            28,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                    return
        self._icon_preview.setPixmap(QPixmap())
        self._icon_preview.setText("Missing")

    def _pick_color(self, target: QLineEdit, *, allow_alpha: bool = False) -> None:
        initial = QColor(target.text().strip())
        if not initial.isValid():
            initial = QColor("#FFFF00")
        chosen = (
            QColorDialog.getColor(
                initial, self, "Choose Color", QColorDialog.ColorDialogOption.ShowAlphaChannel
            )
            if allow_alpha
            else QColorDialog.getColor(initial, self, "Choose Color")
        )
        if not chosen.isValid():
            return
        if allow_alpha and chosen.alpha() < 255:
            alpha = round(chosen.alpha() / 255.0, 2)
            target.setText(
                chosen.name().upper()
                if alpha >= 1.0
                else f"rgba({chosen.red()}, {chosen.green()}, {chosen.blue()}, {alpha})"
            )
        else:
            target.setText(chosen.name().upper())

    def _browse_icon(self) -> None:
        start_dir = str(Path.home())
        current = self._icon_path_edit.text().strip()
        if current and Path(current).expanduser().parent.is_dir():
            start_dir = str(Path(current).expanduser().parent)
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Settings Dropdown Icon",
            start_dir,
            "Images (*.svg *.png *.ico *.webp *.jpg);;All Files (*)",
        )
        if path:
            self._icon_path_edit.setText(path)

    def _copy_icon_url(self) -> None:
        raw_path = self._icon_path_edit.text().strip()
        if not raw_path:
            return
        try:
            css_url = format_file_css_url(raw_path, quoted=False)
        except (OSError, ValueError) as exc:
            self._icon_url_preview.setText(f"Invalid path: {exc}")
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(css_url)
            self._icon_url_preview.setText(f"Copied: {css_url}")
