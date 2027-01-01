"""about:config workspace with flat hairline section pages and searchable custom prefs table."""

from __future__ import annotations

import re
from collections.abc import Callable

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.models import PrefEntry, PrefFileData, PrefSpec, PrefType, PrefValue
from core.pref_catalog import MEMORY_CACHE_PRESET, PREF_BY_KEY, PREF_CATALOG
from core.prefs_store import format_pref_value, validate_pref_key
from ui.custom_pref_dialog import CustomPrefDialog
from ui.theme import THEME, fit_spinbox_width, make_mono_font
from ui.toggle_switch import ToggleSwitch

_UNIT_SUFFIX_RE = re.compile(r"\s+\((px|ms|%|KB)\)$")
_FRAME_KEYS = (
    "zen.theme.content-element-separation",
    "zen.theme.border-radius",
    "zen.view.use-single-toolbar",
    "toolkit.legacyUserProfileCustomizations.stylesheets",
)

_SECTION_CATEGORIES: dict[str, tuple[str, ...]] = {
    "layout": ("Stylesheets", "Layout & Borders"),
    "scrolling": ("Scrolling",),
    "tabs": ("Tabs & Folders",),
    "urlbar": ("URL Bar",),
    "compact": ("Compact Mode",),
    "glance_media": ("Glance", "Media & Icons", "Animations & Misc"),
    "transparency": ("Transparency & Performance",),
    "memory": ("Memory & Cache",),
}


def _split_label_unit(label: str) -> tuple[str, str]:
    match = _UNIT_SUFFIX_RE.search(label)
    if not match:
        return label, ""
    return label[: match.start()], match.group(1)


_SOURCE_TEXT_COLORS: dict[str, str] = {
    "ChipUser": THEME["blue_soft_fg"],
    "ChipUserPrefs": THEME["blue_soft_fg"],
    "ChipPrefs": THEME["blue_soft_fg"],
    "ChipPending": THEME["blue_soft_fg"],
    "ChipDrift": THEME["red_soft_fg"],
    "ChipDefault": THEME["text_dim"],
}


class AboutConfigTab(QWidget):
    """Manages curated and arbitrary about:config preferences backed by user.js/prefs.js."""

    state_changed = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._user_js: PrefFileData | None = None
        self._prefs_js: PrefFileData | None = None
        self._uj_map: dict[str, PrefEntry] = {}
        self._pj_map: dict[str, PrefEntry] = {}
        self._is_running = False
        self._favicon_size_hint_px = 0
        self._search_query = ""
        self._current_section = "layout"

        self._pending_updates: dict[str, PrefValue] = {}
        self._pending_removals: set[str] = set()
        self._widgets: dict[str, tuple[QWidget, QLabel, QPushButton]] = {}
        self._page_indices: dict[str, int] = {}
        self._suppress = False

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Inline status banners (shown only when relevant)
        banner_box = QVBoxLayout()
        banner_box.setContentsMargins(0, 12, 0, 0)
        banner_box.setSpacing(8)
        self._stylesheet_banner = self._make_banner(
            "BannerWarning",
            "toolkit.legacyUserProfileCustomizations.stylesheets is disabled. Zen will ignore userChrome.css until enabled and restarted.",
            action_text="Enable Stylesheets",
            on_action=lambda: self.set_pref_value(
                "toolkit.legacyUserProfileCustomizations.stylesheets", True
            ),
        )
        banner_box.addWidget(self._stylesheet_banner)

        self._dup_banner = QFrame()
        self._dup_banner.setObjectName("BannerInfo")
        dup_row = QHBoxLayout(self._dup_banner)
        dup_row.setContentsMargins(12, 8, 12, 8)
        self._dup_label = QLabel()
        self._dup_label.setTextFormat(Qt.TextFormat.PlainText)
        self._dup_label.setWordWrap(True)
        dup_row.addWidget(self._dup_label, stretch=1)
        self._dedup_cb = QCheckBox("Deduplicate on save")
        self._dedup_cb.setChecked(False)
        self._dedup_cb.toggled.connect(lambda _: self.state_changed.emit())
        dup_row.addWidget(self._dedup_cb)
        self._dup_banner.setVisible(False)
        banner_box.addWidget(self._dup_banner)

        self._svg_hint_banner = QFrame()
        self._svg_hint_banner.setObjectName("BannerInfo")
        svg_row = QHBoxLayout(self._svg_hint_banner)
        svg_row.setContentsMargins(12, 8, 12, 8)
        self._svg_hint_label = QLabel()
        self._svg_hint_label.setTextFormat(Qt.TextFormat.PlainText)
        self._svg_hint_label.setWordWrap(True)
        svg_row.addWidget(self._svg_hint_label, stretch=1)
        svg_btn = QPushButton("Set remoteSVGIconDecoding = false")
        svg_btn.clicked.connect(
            lambda: self.set_pref_value("browser.tabs.remoteSVGIconDecoding", False)
        )
        svg_row.addWidget(svg_btn)
        self._svg_hint_banner.setVisible(False)
        banner_box.addWidget(self._svg_hint_banner)
        layout.addLayout(banner_box)

        self._stack = QStackedWidget()
        for section_id, categories in _SECTION_CATEGORIES.items():
            page = self._build_section_page(section_id, categories)
            self._page_indices[section_id] = self._stack.addWidget(page)
        self._page_indices["all"] = self._stack.addWidget(self._build_all_prefs_page())
        layout.addWidget(self._stack, stretch=1)

        footer_row = QFrame()
        footer_row.setObjectName("FooterOptionRow")
        footer = QHBoxLayout(footer_row)
        footer.setContentsMargins(4, 10, 4, 10)
        self._clean_prefs_cb = QCheckBox(
            "Also remove reset keys from prefs.js (stopped profiles only)"
        )
        self._clean_prefs_cb.setChecked(True)
        self._clean_prefs_cb.toggled.connect(lambda _: self.state_changed.emit())
        footer.addWidget(self._clean_prefs_cb)
        footer.addStretch(1)
        layout.addWidget(footer_row)

    @staticmethod
    def _make_banner(
        object_name: str,
        text: str,
        *,
        action_text: str,
        on_action: Callable[[], object],
    ) -> QFrame:
        frame = QFrame()
        frame.setObjectName(object_name)
        row = QHBoxLayout(frame)
        row.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        row.addWidget(lbl, stretch=1)
        btn = QPushButton(action_text)
        btn.clicked.connect(on_action)
        row.addWidget(btn)
        frame.setVisible(False)
        return frame

    def _build_section_header(self, title: str, *, action_btn: QPushButton | None = None) -> QFrame:
        head = QFrame()
        head.setObjectName("SectionHeaderRow")
        row = QHBoxLayout(head)
        row.setContentsMargins(2, 18, 2, 8)
        lbl = QLabel(title.upper())
        lbl.setObjectName("SectionHeading")
        row.addWidget(lbl)
        row.addStretch(1)
        if action_btn is not None:
            row.addWidget(action_btn)
        return head

    def _build_section_page(self, section_id: str, categories: tuple[str, ...]) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(0, 0, 8, 18)
        vbox.setSpacing(0)

        if section_id == "layout":
            frame_specs = [PREF_BY_KEY[k] for k in _FRAME_KEYS if k in PREF_BY_KEY]
            other_specs = [
                spec
                for spec in PREF_CATALOG
                if spec.category in categories and spec.key not in _FRAME_KEYS
            ]
            vbox.addWidget(self._build_section_header("Frame & Toolbar"))
            for spec in frame_specs:
                vbox.addWidget(self._build_spec_row(spec))
            if other_specs:
                vbox.addWidget(self._build_section_header("Appearance & Troubleshooting"))
                for spec in other_specs:
                    vbox.addWidget(self._build_spec_row(spec))
        else:
            for category in categories:
                specs = [spec for spec in PREF_CATALOG if spec.category == category]
                if not specs:
                    continue
                action_btn: QPushButton | None = None
                if category == "Memory & Cache":
                    action_btn = QPushButton("Apply Memory Preset")
                    action_btn.clicked.connect(self._apply_memory_preset)
                vbox.addWidget(self._build_section_header(category, action_btn=action_btn))
                for spec in specs:
                    vbox.addWidget(self._build_spec_row(spec))

        vbox.addStretch(1)
        scroll.setWidget(container)
        return scroll

    def _build_spec_row(self, spec: PrefSpec) -> QFrame:
        row_frame = QFrame()
        row_frame.setObjectName("SettingRow")
        row = QHBoxLayout(row_frame)
        row.setContentsMargins(4, 14, 4, 14)
        row.setSpacing(16)

        clean_label, unit = _split_label_unit(spec.label)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        name_lbl = QLabel(clean_label)
        name_lbl.setObjectName("RowTitle")
        info_col.addWidget(name_lbl)

        key_row = QHBoxLayout()
        key_row.setContentsMargins(0, 0, 0, 0)
        key_row.setSpacing(8)
        key_lbl = QLabel(spec.key)
        key_lbl.setObjectName("KeyBadge")
        key_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        key_lbl.setCursor(Qt.CursorShape.IBeamCursor)
        key_row.addWidget(key_lbl)
        copy_btn = QPushButton("Copy")
        copy_btn.setObjectName("CopyKeyButton")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setToolTip(f"Copy {spec.key} to clipboard")
        copy_btn.clicked.connect(lambda _=False, k=spec.key, b=copy_btn: self._copy_pref_key(k, b))
        key_row.addWidget(copy_btn)
        key_row.addStretch(1)
        info_col.addLayout(key_row)

        desc_text = spec.description
        if spec.inverted_bool_label:
            desc_text = f"{desc_text} ({spec.inverted_bool_label})"
        desc_lbl = QLabel(desc_text)
        desc_lbl.setObjectName("RowDesc")
        desc_lbl.setWordWrap(True)
        info_col.addWidget(desc_lbl)
        row.addLayout(info_col, stretch=1)

        chip_wrap = QWidget()
        chip_wrap.setFixedWidth(210)
        chip_layout = QHBoxLayout(chip_wrap)
        chip_layout.setContentsMargins(0, 0, 0, 0)
        chip_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        badge = QLabel("default")
        badge.setObjectName("ChipDefault")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chip_layout.addWidget(badge)
        row.addWidget(chip_wrap)

        ctrl_wrap = QWidget()
        ctrl_wrap.setFixedWidth(196)
        ctrl_layout = QHBoxLayout(ctrl_wrap)
        ctrl_layout.setContentsMargins(0, 0, 0, 0)

        control: QWidget
        if spec.pref_type == "bool":
            ctrl_layout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            sw = ToggleSwitch()
            sw.setAccessibleName(clean_label)
            sw.toggled.connect(lambda checked, k=spec.key: self._on_control_changed(k, checked))
            control = sw
            ctrl_layout.addWidget(control)
        elif spec.pref_type == "str":
            if spec.choices:
                combo = QComboBox()
                combo.setEditable(True)
                combo.addItems(list(spec.choices))
                combo.currentTextChanged.connect(
                    lambda val, k=spec.key: self._on_control_changed(k, val.strip())
                )
                control = combo
            else:
                line = QLineEdit()
                line.textChanged.connect(lambda val, k=spec.key: self._on_control_changed(k, val))
                control = line
            ctrl_layout.addWidget(control)
        else:
            spin = QSpinBox()
            spin.setRange(
                spec.min_val if spec.min_val is not None else -100000,
                spec.max_val if spec.max_val is not None else 10000000,
            )
            spin.setSingleStep(spec.step)
            spin.setAlignment(Qt.AlignmentFlag.AlignRight)
            if unit:
                spin.setSuffix(f" {unit}")
            fit_spinbox_width(spin)
            spin.valueChanged.connect(lambda val, k=spec.key: self._on_control_changed(k, val))
            control = spin
            ctrl_layout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            ctrl_layout.addWidget(control)
        row.addWidget(ctrl_wrap)

        reset_btn = QPushButton("Reset")
        reset_btn.setObjectName("ResetButton")
        reset_btn.setFixedWidth(78)
        reset_btn.setToolTip("Remove override from user.js (and prefs.js if stopped and enabled)")
        reset_btn.clicked.connect(lambda _, k=spec.key: self.reset_pref(k))
        row.addWidget(reset_btn)

        self._widgets[spec.key] = (control, badge, reset_btn)
        return row_frame

    def _build_all_prefs_page(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(12)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        filter_lbl = QLabel("Source")
        filter_lbl.setObjectName("MutedLabel")
        controls.addWidget(filter_lbl)

        self._source_filter = QComboBox()
        self._source_filter.setFixedWidth(160)
        self._source_filter.addItems(
            ["All", "In user.js", "In prefs.js", "Curated", "Pending edits"]
        )
        self._source_filter.currentIndexChanged.connect(self._refresh_table)
        controls.addWidget(self._source_filter)

        self._count_label = QLabel("")
        self._count_label.setObjectName("KeyBadge")
        controls.addWidget(self._count_label)
        controls.addStretch(1)

        add_btn = QPushButton("Add Custom Pref...")
        add_btn.clicked.connect(self._on_add_custom)
        controls.addWidget(add_btn)

        edit_btn = QPushButton("Edit Selected")
        edit_btn.clicked.connect(self._on_edit_selected)
        controls.addWidget(edit_btn)

        remove_btn = QPushButton("Remove / Reset Selected")
        remove_btn.clicked.connect(self._on_remove_selected)
        controls.addWidget(remove_btn)
        layout.addLayout(controls)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(
            ["PREFERENCE KEY", "EFFECTIVE VALUE", "TYPE", "SOURCE"]
        )
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.setWordWrap(False)
        self._table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        vheader = self._table.verticalHeader()
        if vheader is not None:
            vheader.setVisible(False)
            vheader.setDefaultSectionSize(40)
        self._table.cellDoubleClicked.connect(lambda *_: self._on_edit_selected())
        header = self._table.horizontalHeader()
        if header is not None:
            header.setMinimumSectionSize(60)
            header.setStretchLastSection(False)
            header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
            self._table.setColumnWidth(1, 260)
            self._table.setColumnWidth(2, 76)
            self._table.setColumnWidth(3, 225)
        layout.addWidget(self._table, stretch=1)
        return widget

    def set_section(self, section_id: str) -> None:
        """Switch visible preference category page or All Preferences table."""
        idx = self._page_indices.get(section_id)
        if idx is None:
            return
        self._current_section = section_id
        self._stack.setCurrentIndex(idx)
        if section_id == "all":
            self._refresh_table()

    def current_section(self) -> str:
        return self._current_section

    def set_search_query(self, query: str) -> None:
        """Update the All Preferences filter text from the workspace header search input."""
        self._search_query = query
        if self._current_section == "all":
            self._refresh_table()

    def load_data(
        self,
        user_js: PrefFileData,
        prefs_js: PrefFileData,
        *,
        is_running: bool,
    ) -> None:
        """Load profile preference files and clear pending edits."""
        self._user_js = user_js
        self._prefs_js = prefs_js
        self._uj_map = user_js.as_map()
        self._pj_map = prefs_js.as_map()
        self._is_running = is_running
        self._pending_updates.clear()
        self._pending_removals.clear()
        self._clean_prefs_cb.setEnabled(not is_running)
        self._refresh_all()

    def set_favicon_size_hint(self, favicon_px: int) -> None:
        """Update the cross-tab hint for browser.tabs.remoteSVGIconDecoding."""
        self._favicon_size_hint_px = favicon_px
        self._refresh_banners()

    def set_pref_value(self, key: str, value: PrefValue) -> None:
        """Stage a preference update programmatically."""
        try:
            clean_key = validate_pref_key(key)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Preference Key", str(exc))
            return
        self._pending_removals.discard(clean_key)
        self._pending_updates[clean_key] = value
        self._refresh_all()
        self.state_changed.emit()

    def reset_pref(self, key: str) -> None:
        """Stage removal/reset for a preference key."""
        try:
            clean_key = validate_pref_key(key)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Preference Key", str(exc))
            return
        self._pending_updates.pop(clean_key, None)
        self._pending_removals.add(clean_key)
        self._refresh_all()
        self.state_changed.emit()

    def effective_value(self, key: str) -> PrefValue | None:
        if key in self._pending_removals:
            return None
        if key in self._pending_updates:
            return self._pending_updates[key]
        return self.baseline_value(key)

    def baseline_value(self, key: str) -> PrefValue | None:
        uj_entry = self._uj_map.get(key)
        if uj_entry is not None:
            return uj_entry.value
        pj_entry = self._pj_map.get(key)
        if pj_entry is not None:
            return pj_entry.value
        return None

    def baseline_map(self) -> dict[str, PrefValue]:
        merged: dict[str, PrefValue] = {k: e.value for k, e in self._pj_map.items()}
        for k, e in self._uj_map.items():
            merged[k] = e.value
        return merged

    def duplicate_keys(self) -> tuple[str, ...]:
        if self._user_js is not None and self._dedup_cb.isChecked():
            return self._user_js.duplicates
        return ()

    def stylesheets_enabled(self) -> bool:
        return self.effective_value("toolkit.legacyUserProfileCustomizations.stylesheets") is True

    def pending_updates(self) -> dict[str, PrefValue]:
        return dict(self._pending_updates)

    def pending_removals(self) -> set[str]:
        return set(self._pending_removals)

    def deduplicate_enabled(self) -> bool:
        return self._dedup_cb.isChecked()

    def should_clean_prefs_js(self) -> bool:
        return (not self._is_running) and self._clean_prefs_cb.isChecked()

    def has_pending_changes(self) -> bool:
        has_dups = (
            self._user_js is not None
            and bool(self._user_js.duplicates)
            and self._dedup_cb.isChecked()
        )
        return bool(self._pending_updates or self._pending_removals or has_dups)

    def pending_change_count(self) -> int:
        count = len(self._pending_updates) + len(self._pending_removals)
        if self._user_js is not None and self._user_js.duplicates and self._dedup_cb.isChecked():
            count += len(self._user_js.duplicates)
        return count

    def managed_effective_prefs(self) -> dict[str, PrefValue]:
        result: dict[str, PrefValue] = {}
        for key, entry in self._uj_map.items():
            if key not in self._pending_removals:
                result[key] = entry.value
        result.update(self._pending_updates)
        return result

    def _apply_memory_preset(self) -> None:
        for key, value in MEMORY_CACHE_PRESET.items():
            self._pending_removals.discard(key)
            self._pending_updates[key] = value
        self._refresh_all()
        self.state_changed.emit()

    def _on_control_changed(self, key: str, value: PrefValue) -> None:
        if self._suppress:
            return
        self._pending_removals.discard(key)
        self._pending_updates[key] = value
        self._refresh_single_badge(key)
        self._refresh_banners()
        if self._current_section == "all":
            self._refresh_table()
        self.state_changed.emit()

    def _source_info(self, key: str) -> tuple[str, str, str]:
        in_uj = key in self._uj_map
        in_pj = key in self._pj_map
        if key in self._pending_removals:
            return "pending reset", "ChipDrift", "Staged for reset/removal on Apply"
        if key in self._pending_updates:
            return "pending edit", "ChipPending", "Staged in-memory edit waiting for Apply"
        if in_uj and in_pj and self._uj_map[key].value != self._pj_map[key].value:
            return "drift", "ChipDrift", "drift (user.js != prefs.js)"
        if in_uj and in_pj:
            return "user.js + prefs.js", "ChipUserPrefs", "Present in both user.js and prefs.js"
        if in_uj:
            return "user.js", "ChipUser", "Enforced on startup via user.js"
        if in_pj:
            return "prefs.js", "ChipPrefs", "Stored in runtime prefs.js"
        return "default", "ChipDefault", "Browser default (unset in user.js and prefs.js)"

    def _refresh_single_badge(self, key: str) -> None:
        bundle = self._widgets.get(key)
        if bundle is None:
            return
        _, badge, reset_btn = bundle
        label, obj_name, tooltip = self._source_info(key)
        badge.setText(label)
        badge.setObjectName(obj_name)
        badge.setToolTip(tooltip)
        style = badge.style()
        if style is not None:
            style.unpolish(badge)
            style.polish(badge)
        in_uj = key in self._uj_map
        in_pj = key in self._pj_map
        reset_btn.setEnabled(in_uj or in_pj or key in self._pending_updates)

    def _refresh_banners(self) -> None:
        self._stylesheet_banner.setVisible(not self.stylesheets_enabled())
        if self._user_js is not None and self._user_js.duplicates:
            dup_list = ", ".join(self._user_js.duplicates)
            self._dup_label.setText(f"Duplicate entries detected in user.js: {dup_list}")
            self._dup_banner.setVisible(True)
        else:
            self._dup_banner.setVisible(False)

        remote_svg = self.effective_value("browser.tabs.remoteSVGIconDecoding")
        show_svg_hint = self._favicon_size_hint_px >= 24 and remote_svg is not False
        if show_svg_hint:
            self._svg_hint_label.setText(
                f"Tab favicon size is {self._favicon_size_hint_px}px. Setting browser.tabs.remoteSVGIconDecoding to false keeps SVG icons sharp."
            )
        self._svg_hint_banner.setVisible(show_svg_hint)

    def _refresh_all(self) -> None:
        self._suppress = True
        try:
            for spec in PREF_CATALOG:
                bundle = self._widgets.get(spec.key)
                if bundle is None:
                    continue
                control, _, _ = bundle
                eff = self.effective_value(spec.key)
                display_val = spec.default_value if eff is None else eff
                if isinstance(control, ToggleSwitch):
                    control.setChecked(bool(display_val))
                elif isinstance(control, QComboBox):
                    control.setCurrentText(str(display_val) if display_val is not None else "")
                elif isinstance(control, QLineEdit):
                    control.setText(str(display_val) if display_val is not None else "")
                elif isinstance(control, QSpinBox):
                    try:
                        control.setValue(int(display_val) if display_val is not None else 0)
                    except (TypeError, ValueError):
                        control.setValue(0)
                self._refresh_single_badge(spec.key)
        finally:
            self._suppress = False
        self._refresh_banners()
        if self._current_section == "all":
            self._refresh_table()

    @staticmethod
    def _truncate_display(text: str, limit: int = 120) -> str:
        return text if len(text) <= limit else f"{text[:limit]}..."

    def _refresh_table(self) -> None:
        query = self._search_query.strip().lower()
        filt = self._source_filter.currentText()
        all_keys = sorted(
            set(self._uj_map)
            | set(self._pj_map)
            | set(PREF_BY_KEY)
            | set(self._pending_updates)
            | set(self._pending_removals)
        )

        rows: list[tuple[str, str, str, str, str]] = []
        for key in all_keys:
            if filt == "In user.js" and key not in self._uj_map:
                continue
            if filt == "In prefs.js" and key not in self._pj_map:
                continue
            if filt == "Curated" and key not in PREF_BY_KEY:
                continue
            if (
                filt == "Pending edits"
                and key not in self._pending_updates
                and key not in self._pending_removals
            ):
                continue

            eff = self.effective_value(key)
            if query:
                val_str = format_pref_value(eff) if eff is not None else ""
                if query not in key.lower() and query not in val_str.lower():
                    continue
            raw_val_text = "(unset / default)" if eff is None else format_pref_value(eff)
            ptype: str = (
                "bool"
                if isinstance(eff, bool)
                else "int"
                if isinstance(eff, int)
                else "str"
                if isinstance(eff, str)
                else PREF_BY_KEY[key].pref_type
                if key in PREF_BY_KEY
                else "-"
            )
            label, chip_name, tip = self._source_info(key)
            src_label = "drift (user.js != prefs.js)" if tip.startswith("drift") else label
            rows.append((key, raw_val_text, ptype, src_label, chip_name))

        mono_font = make_mono_font(11.0)
        self._count_label.setText(f"{len(rows)} entries")
        self._table.setUpdatesEnabled(False)
        self._table.blockSignals(True)
        try:
            self._table.setRowCount(len(rows))
            for idx, (key, raw_val_text, ptype, src_label, chip_name) in enumerate(rows):
                key_item = QTableWidgetItem(key)
                key_item.setData(Qt.ItemDataRole.UserRole, key)
                key_item.setToolTip(key)
                key_item.setFont(mono_font)
                self._table.setItem(idx, 0, key_item)

                display_val = self._truncate_display(raw_val_text, 120)
                val_item = QTableWidgetItem(display_val)
                val_item.setFont(mono_font)
                if len(raw_val_text) > 120:
                    val_item.setToolTip(self._truncate_display(raw_val_text, 400))
                self._table.setItem(idx, 1, val_item)
                type_item = QTableWidgetItem(ptype)
                type_item.setFont(mono_font)
                type_item.setForeground(QColor(THEME["text_muted"]))
                self._table.setItem(idx, 2, type_item)
                src_item = QTableWidgetItem(src_label)
                src_item.setFont(mono_font)
                src_item.setForeground(
                    QColor(_SOURCE_TEXT_COLORS.get(chip_name, THEME["text_dim"]))
                )
                self._table.setItem(idx, 3, src_item)
        finally:
            self._table.blockSignals(False)
            self._table.setUpdatesEnabled(True)

    def _selected_table_key(self) -> str | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        item = self._table.item(row, 0)
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return str(data) if data else None

    def _on_add_custom(self) -> None:
        dlg = CustomPrefDialog(parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        res = dlg.result_pref()
        if res is not None:
            self.set_pref_value(res[0], res[1])

    def _on_edit_selected(self) -> None:
        key = self._selected_table_key()
        if key is None:
            return
        eff = self.effective_value(key)
        ptype: PrefType = (
            "bool"
            if isinstance(eff, bool)
            else "int"
            if isinstance(eff, int)
            else "str"
            if isinstance(eff, str)
            else PREF_BY_KEY[key].pref_type
            if key in PREF_BY_KEY
            else "str"
        )
        val_text = (
            "true"
            if eff is True
            else "false"
            if eff is False
            else str(eff)
            if eff is not None
            else ""
        )
        dlg = CustomPrefDialog(key=key, pref_type=ptype, value_text=val_text, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        res = dlg.result_pref()
        if res is not None:
            self.set_pref_value(res[0], res[1])

    def _copy_pref_key(self, key: str, btn: QPushButton) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(key)
        btn.setText("Copied")
        timer = QTimer(btn)
        timer.setSingleShot(True)

        def _reset() -> None:
            btn.setText("Copy")
            timer.deleteLater()

        timer.timeout.connect(_reset)
        timer.start(1400)

    def _on_remove_selected(self) -> None:
        key = self._selected_table_key()
        if key is not None:
            self.reset_pref(key)
