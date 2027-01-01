"""about:config tab with categorized guided controls and searchable custom prefs editor."""

from __future__ import annotations

from typing import cast

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.models import PrefEntry, PrefFileData, PrefSpec, PrefType, PrefValue
from core.pref_catalog import CATEGORY_ORDER, MEMORY_CACHE_PRESET, PREF_BY_KEY, PREF_CATALOG
from core.prefs_store import format_pref_value, parse_pref_input, validate_pref_key


class _CustomPrefDialog(QDialog):
    """Dialog to add or edit an arbitrary about:config user.js preference."""

    def __init__(
        self,
        *,
        key: str = "",
        pref_type: PrefType = "bool",
        value_text: str = "true",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add / Edit Preference")
        self.resize(460, 200)
        self._result: tuple[str, PrefValue] | None = None

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        grid.addWidget(QLabel("Preference key:"), 0, 0)
        self._key_edit = QLineEdit(key)
        self._key_edit.setPlaceholderText("e.g. mousewheel.min_line_scroll_amount")
        grid.addWidget(self._key_edit, 0, 1)

        grid.addWidget(QLabel("Type:"), 1, 0)
        self._type_combo = QComboBox()
        self._type_combo.addItems(["bool", "int", "str"])
        self._type_combo.setCurrentText(pref_type)
        grid.addWidget(self._type_combo, 1, 1)

        grid.addWidget(QLabel("Value:"), 2, 0)
        self._val_edit = QLineEdit(value_text)
        grid.addWidget(self._val_edit, 2, 1)
        layout.addLayout(grid)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate_and_accept(self) -> None:
        try:
            key = validate_pref_key(self._key_edit.text())
            ptype = cast(PrefType, self._type_combo.currentText())
            value = parse_pref_input(self._val_edit.text(), ptype)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Preference", str(exc))
            return
        self._result = (key, value)
        self.accept()

    def result_pref(self) -> tuple[str, PrefValue] | None:
        return self._result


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

        self._pending_updates: dict[str, PrefValue] = {}
        self._pending_removals: set[str] = set()
        self._widgets: dict[str, tuple[QWidget, QLabel, QPushButton]] = {}
        self._suppress = False

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Banners
        self._stylesheet_banner = QFrame()
        self._stylesheet_banner.setObjectName("BannerWarning")
        ss_row = QHBoxLayout(self._stylesheet_banner)
        ss_row.setContentsMargins(10, 8, 10, 8)
        ss_label = QLabel(
            "toolkit.legacyUserProfileCustomizations.stylesheets is not enabled. Zen will ignore userChrome.css until enabled and restarted."
        )
        ss_label.setWordWrap(True)
        ss_row.addWidget(ss_label, stretch=1)
        ss_btn = QPushButton("Enable Stylesheets")
        ss_btn.clicked.connect(
            lambda: self.set_pref_value("toolkit.legacyUserProfileCustomizations.stylesheets", True)
        )
        ss_row.addWidget(ss_btn)
        self._stylesheet_banner.setVisible(False)
        layout.addWidget(self._stylesheet_banner)

        self._dup_banner = QFrame()
        self._dup_banner.setObjectName("BannerInfo")
        dup_row = QHBoxLayout(self._dup_banner)
        dup_row.setContentsMargins(10, 8, 10, 8)
        self._dup_label = QLabel()
        self._dup_label.setTextFormat(Qt.TextFormat.PlainText)
        self._dup_label.setWordWrap(True)
        dup_row.addWidget(self._dup_label, stretch=1)
        self._dedup_cb = QCheckBox("Deduplicate on save")
        self._dedup_cb.setChecked(False)
        self._dedup_cb.toggled.connect(lambda _: self.state_changed.emit())
        dup_row.addWidget(self._dedup_cb)
        self._dup_banner.setVisible(False)
        layout.addWidget(self._dup_banner)

        self._svg_hint_banner = QFrame()
        self._svg_hint_banner.setObjectName("BannerInfo")
        svg_row = QHBoxLayout(self._svg_hint_banner)
        svg_row.setContentsMargins(10, 8, 10, 8)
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
        layout.addWidget(self._svg_hint_banner)

        # Sub-tabs
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_guided_tab(), "Guided Settings")
        self._tabs.addTab(self._build_all_prefs_tab(), "All Preferences / Custom")
        self._tabs.currentChanged.connect(self._on_subtab_changed)
        layout.addWidget(self._tabs, stretch=1)

        footer = QHBoxLayout()
        self._clean_prefs_cb = QCheckBox(
            "Also remove reset keys from prefs.js (stopped profiles only)"
        )
        self._clean_prefs_cb.setChecked(True)
        self._clean_prefs_cb.toggled.connect(lambda _: self.state_changed.emit())
        footer.addWidget(self._clean_prefs_cb)
        footer.addStretch(1)
        layout.addLayout(footer)

    def _build_guided_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setSpacing(10)

        for category in CATEGORY_ORDER:
            specs = [spec for spec in PREF_CATALOG if spec.category == category]
            if not specs:
                continue
            card = QFrame()
            card.setObjectName("Card")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            card_layout.setSpacing(8)

            hdr = QHBoxLayout()
            title = QLabel(category)
            title.setStyleSheet("font-size: 16px; font-weight: 600;")
            hdr.addWidget(title)
            hdr.addStretch(1)
            if category == "Memory & Cache":
                preset_btn = QPushButton("Apply Memory Preset")
                preset_btn.clicked.connect(self._apply_memory_preset)
                hdr.addWidget(preset_btn)
            card_layout.addLayout(hdr)

            for spec in specs:
                card_layout.addLayout(self._build_spec_row(spec))

            vbox.addWidget(card)

        vbox.addStretch(1)
        scroll.setWidget(container)
        return scroll

    def _build_spec_row(self, spec: PrefSpec) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)

        info_col = QVBoxLayout()
        info_col.setSpacing(1)
        label_row = QHBoxLayout()
        label_row.setSpacing(6)
        name_lbl = QLabel(spec.label)
        label_row.addWidget(name_lbl)
        badge = QLabel("default")
        badge.setObjectName("PillInfo")
        label_row.addWidget(badge)
        label_row.addStretch(1)
        info_col.addLayout(label_row)

        key_lbl = QLabel(spec.key)
        key_lbl.setObjectName("KeyBadge")
        info_col.addWidget(key_lbl)

        desc_text = spec.description
        if spec.inverted_bool_label:
            desc_text = f"{desc_text} ({spec.inverted_bool_label})"
        desc_lbl = QLabel(desc_text)
        desc_lbl.setObjectName("MutedLabel")
        desc_lbl.setWordWrap(True)
        info_col.addWidget(desc_lbl)
        row.addLayout(info_col, stretch=1)

        control: QWidget
        if spec.pref_type == "bool":
            cb = QCheckBox("Enabled")
            cb.toggled.connect(lambda checked, k=spec.key: self._on_control_changed(k, checked))
            control = cb
        elif spec.pref_type == "str":
            if spec.choices:
                combo = QComboBox()
                combo.setEditable(True)
                combo.addItems(list(spec.choices))
                combo.setMinimumWidth(160)
                combo.currentTextChanged.connect(
                    lambda val, k=spec.key: self._on_control_changed(k, val.strip())
                )
                control = combo
            else:
                line = QLineEdit()
                line.setMinimumWidth(160)
                line.textChanged.connect(lambda val, k=spec.key: self._on_control_changed(k, val))
                control = line
        else:
            spin = QSpinBox()
            spin.setRange(
                spec.min_val if spec.min_val is not None else -100000,
                spec.max_val if spec.max_val is not None else 10000000,
            )
            spin.setSingleStep(spec.step)
            spin.setMinimumWidth(110)
            spin.valueChanged.connect(lambda val, k=spec.key: self._on_control_changed(k, val))
            control = spin
        row.addWidget(control)

        reset_btn = QPushButton("Reset")
        reset_btn.setToolTip("Remove override from user.js (and prefs.js if stopped and enabled)")
        reset_btn.clicked.connect(lambda _, k=spec.key: self.reset_pref(k))
        row.addWidget(reset_btn)

        self._widgets[spec.key] = (control, badge, reset_btn)
        return row

    def _build_all_prefs_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        controls = QHBoxLayout()
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Filter preferences by key or value...")
        self._search_edit.textChanged.connect(self._refresh_table)
        controls.addWidget(self._search_edit, stretch=1)

        self._source_filter = QComboBox()
        self._source_filter.addItems(
            ["All", "In user.js", "In prefs.js", "Curated", "Pending edits"]
        )
        self._source_filter.currentIndexChanged.connect(self._refresh_table)
        controls.addWidget(self._source_filter)

        add_btn = QPushButton("Add Custom Pref...")
        add_btn.setObjectName("PrimaryButton")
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
            ["Preference Key", "Effective Value", "Type", "Source"]
        )
        self._table.setAlternatingRowColors(True)
        self._table.setWordWrap(False)
        self._table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        vheader = self._table.verticalHeader()
        if vheader is not None:
            vheader.setVisible(False)
        self._table.cellDoubleClicked.connect(lambda *_: self._on_edit_selected())
        header = self._table.horizontalHeader()
        if header is not None:
            header.setMinimumSectionSize(60)
            header.setStretchLastSection(False)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
            self._table.setColumnWidth(1, 260)
            self._table.setColumnWidth(2, 72)
            self._table.setColumnWidth(3, 185)
        layout.addWidget(self._table, stretch=1)
        return widget

    def focus_search(self) -> None:
        """Switch to All Preferences sub-tab and focus the search filter input."""
        self._tabs.setCurrentIndex(1)
        self._search_edit.setFocus()
        self._search_edit.selectAll()

    def _on_subtab_changed(self, index: int) -> None:
        if index == 1:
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
        """Return the effective value considering pending edits, user.js, and prefs.js."""
        if key in self._pending_removals:
            return None
        if key in self._pending_updates:
            return self._pending_updates[key]
        return self.baseline_value(key)

    def baseline_value(self, key: str) -> PrefValue | None:
        """Return the loaded on-disk value (user.js winning over prefs.js) without pending edits."""
        uj_entry = self._uj_map.get(key)
        if uj_entry is not None:
            return uj_entry.value
        pj_entry = self._pj_map.get(key)
        if pj_entry is not None:
            return pj_entry.value
        return None

    def baseline_map(self) -> dict[str, PrefValue]:
        """Return combined loaded on-disk values for staged diff summaries."""
        merged: dict[str, PrefValue] = {k: e.value for k, e in self._pj_map.items()}
        for k, e in self._uj_map.items():
            merged[k] = e.value
        return merged

    def duplicate_keys(self) -> tuple[str, ...]:
        """Return duplicate keys detected in user.js when dedup is enabled."""
        if self._user_js is not None and self._dedup_cb.isChecked():
            return self._user_js.duplicates
        return ()

    def stylesheets_enabled(self) -> bool:
        """Return True if toolkit.legacyUserProfileCustomizations.stylesheets resolves True."""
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
        """Return all effective curated + user.js prefs for copying to another profile."""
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
        if self._tabs.currentIndex() == 1:
            self._refresh_table()
        self.state_changed.emit()

    def _source_label(self, key: str) -> tuple[str, bool]:
        in_uj = key in self._uj_map
        in_pj = key in self._pj_map
        if key in self._pending_removals:
            return "pending reset", True
        if key in self._pending_updates:
            return "pending edit", False
        if in_uj and in_pj and self._uj_map[key].value != self._pj_map[key].value:
            return "drift (user.js != prefs.js)", True
        if in_uj and in_pj:
            return "user.js + prefs.js", False
        if in_uj:
            return "user.js", False
        if in_pj:
            return "prefs.js", False
        return "default", False

    def _refresh_single_badge(self, key: str) -> None:
        bundle = self._widgets.get(key)
        if bundle is None:
            return
        _, badge, reset_btn = bundle
        label, warn = self._source_label(key)
        badge.setText(label)
        badge.setObjectName("PillDrift" if warn else "PillInfo")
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
                if isinstance(control, QCheckBox):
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
        if self._tabs.currentIndex() == 1:
            self._refresh_table()

    @staticmethod
    def _truncate_display(text: str, limit: int = 120) -> str:
        if len(text) <= limit:
            return text
        return f"{text[:limit]}..."

    def _refresh_table(self) -> None:
        query = self._search_edit.text().strip().lower()
        filt = self._source_filter.currentText()
        all_keys = sorted(
            set(self._uj_map)
            | set(self._pj_map)
            | set(PREF_BY_KEY)
            | set(self._pending_updates)
            | set(self._pending_removals)
        )

        rows: list[tuple[str, str, str, str]] = []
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
            src, _ = self._source_label(key)
            rows.append((key, raw_val_text, ptype, src))

        self._table.setUpdatesEnabled(False)
        self._table.blockSignals(True)
        try:
            self._table.setRowCount(len(rows))
            for idx, (key, raw_val_text, ptype, src) in enumerate(rows):
                key_item = QTableWidgetItem(key)
                key_item.setData(Qt.ItemDataRole.UserRole, key)
                key_item.setToolTip(key)
                self._table.setItem(idx, 0, key_item)

                display_val = self._truncate_display(raw_val_text, 120)
                val_item = QTableWidgetItem(display_val)
                if len(raw_val_text) > 120:
                    val_item.setToolTip(self._truncate_display(raw_val_text, 400))
                self._table.setItem(idx, 1, val_item)
                self._table.setItem(idx, 2, QTableWidgetItem(ptype))
                self._table.setItem(idx, 3, QTableWidgetItem(src))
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
        dlg = _CustomPrefDialog(parent=self)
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
        dlg = _CustomPrefDialog(key=key, pref_type=ptype, value_text=val_text, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        res = dlg.result_pref()
        if res is not None:
            self.set_pref_value(res[0], res[1])

    def _on_remove_selected(self) -> None:
        key = self._selected_table_key()
        if key is not None:
            self.reset_pref(key)
