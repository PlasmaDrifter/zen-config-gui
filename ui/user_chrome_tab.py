"""userChrome.css tab with guided visual controls and icon file:// URI helper."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import cast

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.css_catalog import SECTION_LABELS, format_file_css_url, validate_css_color
from core.models import CloseSide, CssFileData, CssSectionConfig, LibraryTabsFilter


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
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        # Banners
        self._ss_banner = QFrame()
        self._ss_banner.setObjectName("BannerWarning")
        ss_row = QHBoxLayout(self._ss_banner)
        ss_row.setContentsMargins(10, 8, 10, 8)
        ss_lbl = QLabel(
            "Stylesheets are currently disabled in about:config for this profile. userChrome.css rules will not load until enabled."
        )
        ss_lbl.setWordWrap(True)
        ss_row.addWidget(ss_lbl, stretch=1)
        ss_btn = QPushButton("Enable Stylesheets")
        ss_btn.clicked.connect(self.enable_stylesheets_requested.emit)
        ss_row.addWidget(ss_btn)
        self._ss_banner.setVisible(False)
        outer.addWidget(self._ss_banner)

        self._adopt_banner = QFrame()
        self._adopt_banner.setObjectName("BannerInfo")
        adopt_row = QHBoxLayout(self._adopt_banner)
        adopt_row.setContentsMargins(10, 8, 10, 8)
        self._adopt_label = QLabel()
        self._adopt_label.setTextFormat(Qt.TextFormat.PlainText)
        self._adopt_label.setWordWrap(True)
        adopt_row.addWidget(self._adopt_label, stretch=1)
        self._adopt_banner.setVisible(False)
        outer.addWidget(self._adopt_banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        vbox = QVBoxLayout(content)
        vbox.setSpacing(10)

        vbox.addWidget(self._build_toolbar_icons_card())
        vbox.addWidget(self._build_offsets_card())
        vbox.addWidget(self._build_urlbar_tabs_card())
        vbox.addWidget(self._build_library_card())
        vbox.addWidget(self._build_hide_elements_card())
        vbox.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

    @staticmethod
    def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("Card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-size: 16px; font-weight: 600;")
        layout.addWidget(lbl)
        return frame, layout

    def _build_toolbar_icons_card(self) -> QFrame:
        card, layout = self._card("Toolbar & Icons")

        # Toolbar button color
        row1 = QHBoxLayout()
        self._tb_color_cb = QCheckBox("Toolbar button color (.toolbarbutton-1)")
        self._tb_color_cb.toggled.connect(self._on_widget_change)
        row1.addWidget(self._tb_color_cb)
        self._tb_color_edit = QLineEdit("#FFFF00")
        self._tb_color_edit.setMaximumWidth(110)
        self._tb_color_edit.textChanged.connect(self._on_widget_change)
        row1.addWidget(self._tb_color_edit)
        self._tb_swatch = QPushButton("Pick...")
        self._tb_swatch.clicked.connect(lambda: self._pick_color(self._tb_color_edit))
        row1.addWidget(self._tb_swatch)
        self._tb_generic_cb = QCheckBox("Include generic 'toolbar button'")
        self._tb_generic_cb.toggled.connect(self._on_widget_change)
        row1.addWidget(self._tb_generic_cb)
        row1.addStretch(1)
        layout.addLayout(row1)

        # Tab favicon size
        row2 = QHBoxLayout()
        self._favicon_cb = QCheckBox("Tab favicon size (.tabbrowser-tab .tab-icon-image)")
        self._favicon_cb.toggled.connect(self._on_widget_change)
        row2.addWidget(self._favicon_cb)
        self._favicon_spin = QSpinBox()
        self._favicon_spin.setRange(12, 64)
        self._favicon_spin.setSuffix(" px")
        self._favicon_spin.valueChanged.connect(self._on_widget_change)
        row2.addWidget(self._favicon_spin)
        self._svg_btn = QPushButton("Fix sharp SVG (remoteSVGIconDecoding=false)")
        self._svg_btn.clicked.connect(self.disable_remote_svg_requested.emit)
        self._svg_btn.setVisible(False)
        row2.addWidget(self._svg_btn)
        row2.addStretch(1)
        layout.addLayout(row2)

        # Essentials tab icon stack
        row3 = QHBoxLayout()
        self._essentials_cb = QCheckBox("Essentials tab icon stack size")
        self._essentials_cb.toggled.connect(self._on_widget_change)
        row3.addWidget(self._essentials_cb)
        row3.addWidget(QLabel("Target:"))
        self._essentials_target = QComboBox()
        self._essentials_target.addItem("All essentials", None)
        for idx in range(1, 13):
            self._essentials_target.addItem(f"Tab #{idx}", idx)
        self._essentials_target.currentIndexChanged.connect(self._on_widget_change)
        row3.addWidget(self._essentials_target)
        self._essentials_spin = QSpinBox()
        self._essentials_spin.setRange(12, 64)
        self._essentials_spin.setSuffix(" px")
        self._essentials_spin.valueChanged.connect(self._on_widget_change)
        row3.addWidget(self._essentials_spin)
        row3.addStretch(1)
        layout.addLayout(row3)

        # Settings dropdown icon URL helper + optional CSS rule
        icon_box = QVBoxLayout()
        icon_row = QHBoxLayout()
        self._dropdown_cb = QCheckBox("Apply settings dropdown icon via userChrome.css")
        self._dropdown_cb.toggled.connect(self._on_widget_change)
        icon_row.addWidget(self._dropdown_cb)
        icon_row.addStretch(1)
        icon_box.addLayout(icon_row)

        picker_row = QHBoxLayout()
        self._icon_preview = QLabel("No icon")
        self._icon_preview.setFixedSize(32, 32)
        self._icon_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_preview.setStyleSheet(
            "border: 1px solid #3a3a42; border-radius: 4px; font-size: 9px;"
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
        icon_box.addLayout(picker_row)

        self._icon_url_preview = QLabel("")
        self._icon_url_preview.setTextFormat(Qt.TextFormat.PlainText)
        self._icon_url_preview.setObjectName("KeyBadge")
        self._icon_url_preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        icon_box.addWidget(self._icon_url_preview)
        layout.addLayout(icon_box)
        return card

    def _build_offsets_card(self) -> QFrame:
        card, layout = self._card("Offsets & Spacing")
        grid = QGridLayout()

        self._tb_offset_cb = QCheckBox("Shift top-toolbar items downward")
        self._tb_offset_cb.toggled.connect(self._on_widget_change)
        self._tb_offset_spin = QSpinBox()
        self._tb_offset_spin.setRange(-20, 40)
        self._tb_offset_spin.setSuffix(" px")
        self._tb_offset_spin.valueChanged.connect(self._on_widget_change)
        grid.addWidget(self._tb_offset_cb, 0, 0)
        grid.addWidget(self._tb_offset_spin, 0, 1)

        self._win_offset_cb = QCheckBox("Shift window controls (min/max/close) downward")
        self._win_offset_cb.toggled.connect(self._on_widget_change)
        self._win_offset_spin = QSpinBox()
        self._win_offset_spin.setRange(-20, 40)
        self._win_offset_spin.setSuffix(" px")
        self._win_offset_spin.valueChanged.connect(self._on_widget_change)
        grid.addWidget(self._win_offset_cb, 1, 0)
        grid.addWidget(self._win_offset_spin, 1, 1)

        self._tabs_top_cb = QCheckBox("Compact tab strip vertical offset (--zen-tabs-top-offset)")
        self._tabs_top_cb.toggled.connect(self._on_widget_change)
        self._tabs_top_spin = QSpinBox()
        self._tabs_top_spin.setRange(0, 50)
        self._tabs_top_spin.setSuffix(" vh")
        self._tabs_top_spin.valueChanged.connect(self._on_widget_change)
        grid.addWidget(self._tabs_top_cb, 2, 0)
        grid.addWidget(self._tabs_top_spin, 2, 1)

        grid.setColumnStretch(0, 1)
        layout.addLayout(grid)
        return card

    def _build_library_card(self) -> QFrame:
        card, layout = self._card("Library Panel")
        self._lib_dl_cb = QCheckBox("Disable download popup stack on Library icon hover")
        self._lib_dl_cb.toggled.connect(self._on_widget_change)
        layout.addWidget(self._lib_dl_cb)

        self._lib_panel_cb = QCheckBox(
            "Enable compact horizontal Library panel (#zen-library-panel)"
        )
        self._lib_panel_cb.toggled.connect(self._on_widget_change)
        layout.addWidget(self._lib_panel_cb)

        self._lib_sub = QWidget()
        sub = QGridLayout(self._lib_sub)
        sub.setContentsMargins(20, 0, 0, 0)

        self._lib_hide_header_cb = QCheckBox("Hide library header")
        self._lib_hide_header_cb.toggled.connect(self._on_widget_change)
        self._lib_hide_donate_cb = QCheckBox("Hide donate button")
        self._lib_hide_donate_cb.toggled.connect(self._on_widget_change)
        self._lib_hide_labels_cb = QCheckBox("Hide tab labels (icons only)")
        self._lib_hide_labels_cb.toggled.connect(self._on_widget_change)
        sub.addWidget(self._lib_hide_header_cb, 0, 0)
        sub.addWidget(self._lib_hide_donate_cb, 0, 1)
        sub.addWidget(self._lib_hide_labels_cb, 1, 0)

        side_row = QHBoxLayout()
        side_row.addWidget(QLabel("Close button side:"))
        self._lib_side_combo = QComboBox()
        self._lib_side_combo.addItem("Left (order: -1)", "left")
        self._lib_side_combo.addItem("Right (order: 1)", "right")
        self._lib_side_combo.currentIndexChanged.connect(self._on_widget_change)
        side_row.addWidget(self._lib_side_combo)
        sub.addLayout(side_row, 1, 1)

        tabs_row = QHBoxLayout()
        tabs_row.addWidget(QLabel("Visible tabs:"))
        self._lib_tabs_combo = QComboBox()
        self._lib_tabs_combo.addItem("Downloads & History only", "downloads_history")
        self._lib_tabs_combo.addItem("All tabs", "all")
        self._lib_tabs_combo.currentIndexChanged.connect(self._on_widget_change)
        tabs_row.addWidget(self._lib_tabs_combo)
        sub.addLayout(tabs_row, 2, 0)

        sprite_row = QHBoxLayout()
        sprite_row.addWidget(QLabel("Icon sprite size:"))
        self._lib_sprite_spin = QSpinBox()
        self._lib_sprite_spin.setRange(10, 40)
        self._lib_sprite_spin.setSuffix(" px")
        self._lib_sprite_spin.valueChanged.connect(self._on_widget_change)
        sprite_row.addWidget(self._lib_sprite_spin)
        sub.addLayout(sprite_row, 2, 1)

        fill_row = QHBoxLayout()
        fill_row.addWidget(QLabel("Icon --fill:"))
        self._lib_fill_edit = QLineEdit()
        self._lib_fill_edit.textChanged.connect(self._on_widget_change)
        fill_row.addWidget(self._lib_fill_edit)
        fill_btn = QPushButton("Pick")
        fill_btn.clicked.connect(lambda: self._pick_color(self._lib_fill_edit, allow_alpha=True))
        fill_row.addWidget(fill_btn)
        sub.addLayout(fill_row, 3, 0)

        stroke_row = QHBoxLayout()
        stroke_row.addWidget(QLabel("Icon --stroke:"))
        self._lib_stroke_edit = QLineEdit()
        self._lib_stroke_edit.textChanged.connect(self._on_widget_change)
        stroke_row.addWidget(self._lib_stroke_edit)
        stroke_btn = QPushButton("Pick")
        stroke_btn.clicked.connect(
            lambda: self._pick_color(self._lib_stroke_edit, allow_alpha=True)
        )
        stroke_row.addWidget(stroke_btn)
        sub.addLayout(stroke_row, 3, 1)

        layout.addWidget(self._lib_sub)
        return card

    def _build_urlbar_tabs_card(self) -> QFrame:
        card, layout = self._card("URL Bar & Tabs (Community Tweaks)")
        grid = QGridLayout()

        self._hide_containers_cb = QCheckBox("Hide container indicators in URL bar")
        self._urlbar_solid_cb = QCheckBox("Solid (non-transparent) URL bar background")
        self._hide_audio_cb = QCheckBox("Hide tab mute / audio overlay")
        for cb in (self._hide_containers_cb, self._urlbar_solid_cb, self._hide_audio_cb):
            cb.toggled.connect(self._on_widget_change)
        grid.addWidget(self._hide_containers_cb, 0, 0)
        grid.addWidget(self._urlbar_solid_cb, 0, 1)
        grid.addWidget(self._hide_audio_cb, 1, 0)

        blur_row = QHBoxLayout()
        self._urlbar_blur_cb = QCheckBox("Floating URL bar blur")
        self._urlbar_blur_cb.toggled.connect(self._on_widget_change)
        blur_row.addWidget(self._urlbar_blur_cb)
        self._urlbar_blur_spin = QSpinBox()
        self._urlbar_blur_spin.setRange(0, 40)
        self._urlbar_blur_spin.setSuffix(" px")
        self._urlbar_blur_spin.valueChanged.connect(self._on_widget_change)
        blur_row.addWidget(self._urlbar_blur_spin)
        blur_row.addWidget(QLabel("Bright:"))
        self._urlbar_bright_spin = QSpinBox()
        self._urlbar_bright_spin.setRange(20, 100)
        self._urlbar_bright_spin.setSuffix(" %")
        self._urlbar_bright_spin.valueChanged.connect(self._on_widget_change)
        blur_row.addWidget(self._urlbar_bright_spin)
        blur_row.addStretch(1)
        grid.addLayout(blur_row, 2, 0, 1, 2)

        height_row = QHBoxLayout()
        self._tab_height_cb = QCheckBox("Custom tab row height")
        self._tab_height_cb.toggled.connect(self._on_widget_change)
        height_row.addWidget(self._tab_height_cb)
        self._tab_height_spin = QSpinBox()
        self._tab_height_spin.setRange(20, 80)
        self._tab_height_spin.setSuffix(" px")
        self._tab_height_spin.valueChanged.connect(self._on_widget_change)
        height_row.addWidget(self._tab_height_spin)
        height_row.addStretch(1)
        grid.addLayout(height_row, 3, 0)

        ess_bg_row = QHBoxLayout()
        self._ess_bg_cb = QCheckBox("Active Essentials highlight:")
        self._ess_bg_cb.toggled.connect(self._on_widget_change)
        ess_bg_row.addWidget(self._ess_bg_cb)
        self._ess_bg_edit = QLineEdit()
        self._ess_bg_edit.setMaximumWidth(170)
        self._ess_bg_edit.textChanged.connect(self._on_widget_change)
        ess_bg_row.addWidget(self._ess_bg_edit)
        ess_bg_btn = QPushButton("Pick")
        ess_bg_btn.clicked.connect(lambda: self._pick_color(self._ess_bg_edit, allow_alpha=True))
        ess_bg_row.addWidget(ess_bg_btn)
        ess_bg_row.addStretch(1)
        grid.addLayout(ess_bg_row, 3, 1)

        layout.addLayout(grid)
        return card

    def _build_hide_elements_card(self) -> QFrame:
        card, layout = self._card("Hide Extra Sidebar & Tab Elements")
        grid = QGridLayout()
        self._hide_ws_ind_cb = QCheckBox("Hide Space / workspace indicator")
        self._hide_new_tab_cb = QCheckBox("Hide New Tab (+) button")
        self._hide_ws_sw_cb = QCheckBox("Hide workspace switcher button")
        self._hide_media_cb = QCheckBox("Hide sidebar media player")
        self._hide_sleep_cb = QCheckBox("Hide sleeping tab icon")
        for cb in (
            self._hide_ws_ind_cb,
            self._hide_new_tab_cb,
            self._hide_ws_sw_cb,
            self._hide_media_cb,
            self._hide_sleep_cb,
        ):
            cb.toggled.connect(self._on_widget_change)

        grid.addWidget(self._hide_ws_ind_cb, 0, 0)
        grid.addWidget(self._hide_new_tab_cb, 0, 1)
        grid.addWidget(self._hide_ws_sw_cb, 1, 0)
        grid.addWidget(self._hide_media_cb, 1, 1)
        grid.addWidget(self._hide_sleep_cb, 2, 0)
        layout.addLayout(grid)
        return card

    def load_data(self, file_data: CssFileData) -> None:
        """Populate all CSS controls from parsed userChrome.css data."""
        self._file_data = file_data
        self._config = file_data.config
        self._apply_config_to_widgets(self._config)
        if file_data.detected_sections:
            names = ", ".join(SECTION_LABELS.get(s, s) for s in file_data.detected_sections)
            self._adopt_label.setText(
                f"Detected {len(file_data.detected_sections)} existing unmarked rule(s) that will be adopted cleanly into managed blocks on save (no duplication): {names}"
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
        if self._file_data is None:
            return False
        return self._config != self._file_data.config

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
            side_idx = self._lib_side_combo.findData(cfg.library_close_side)
            self._lib_side_combo.setCurrentIndex(max(0, side_idx))
            tabs_idx = self._lib_tabs_combo.findData(cfg.library_tabs_filter)
            self._lib_tabs_combo.setCurrentIndex(max(0, tabs_idx))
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
            text_color = "#161618" if color.lightness() > 140 else "#f0eee9"
            self._tb_swatch.setStyleSheet(
                f"background-color: {color.name()}; color: {text_color}; border: 1px solid #3a3a42; border-radius: 6px; padding: 6px 12px;"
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
                            26,
                            26,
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
            if alpha >= 1.0:
                target.setText(chosen.name().upper())
            else:
                target.setText(f"rgba({chosen.red()}, {chosen.green()}, {chosen.blue()}, {alpha})")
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
