"""Staged pending-changes summary pane showing old -> new values before saving."""

from __future__ import annotations

from collections.abc import Mapping, Set
from dataclasses import dataclass, fields

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.models import CssSectionConfig, PrefValue
from core.prefs_store import format_pref_value
from ui.theme import THEME, make_mono_font

_CSS_FIELD_LABELS: dict[str, str] = {
    "toolbar_color_enabled": "Toolbar button color enabled",
    "toolbar_color": "Toolbar button color",
    "toolbar_include_generic_button": "Include generic 'toolbar button'",
    "dropdown_icon_enabled": "Dropdown icon CSS rule enabled",
    "dropdown_icon_path": "Dropdown icon file path",
    "favicon_size_enabled": "Tab favicon size enabled",
    "favicon_size_px": "Tab favicon size (px)",
    "toolbar_offset_enabled": "Top toolbar offset enabled",
    "toolbar_offset_px": "Top toolbar offset (px)",
    "window_controls_offset_enabled": "Window controls offset enabled",
    "window_controls_offset_px": "Window controls offset (px)",
    "essentials_icon_enabled": "Essentials icon stack enabled",
    "essentials_icon_index": "Essentials target tab index",
    "essentials_icon_size_px": "Essentials icon size (px)",
    "hide_library_download_list": "Hide Library download popup",
    "library_panel_enabled": "Compact Library panel enabled",
    "library_hide_header": "Library: hide header",
    "library_close_side": "Library: close button side",
    "library_hide_donate": "Library: hide donate button",
    "library_tabs_filter": "Library: visible tabs",
    "library_hide_tab_labels": "Library: hide tab labels",
    "library_sprite_size_px": "Library: icon sprite size (px)",
    "library_icon_fill": "Library: icon --fill",
    "library_icon_stroke": "Library: icon --stroke",
    "tabs_top_offset_enabled": "Compact tabs top offset enabled",
    "tabs_top_offset_vh": "Compact tabs top offset (vh)",
    "hide_workspace_indicator": "Hide workspace indicator",
    "hide_new_tab_button": "Hide New Tab (+) button",
    "hide_workspace_switcher": "Hide workspace switcher",
    "hide_sidebar_media_player": "Hide sidebar media player",
    "hide_sleeping_tab_icon": "Hide sleeping tab icon",
    "hide_urlbar_containers": "Hide container info in URL bar",
    "urlbar_blur_enabled": "Floating URL bar blur enabled",
    "urlbar_blur_px": "Floating URL bar blur (px)",
    "urlbar_brightness_pct": "Floating URL bar brightness (%)",
    "urlbar_solid_bg": "Solid URL bar background",
    "hide_tab_audio_overlay": "Hide tab mute / audio overlay",
    "tab_row_height_enabled": "Custom tab row height enabled",
    "tab_row_height_px": "Custom tab row height (px)",
    "essentials_active_bg_enabled": "Active Essentials highlight enabled",
    "essentials_active_bg_color": "Active Essentials highlight color",
}


@dataclass(frozen=True)
class PendingRow:
    """Single row representing a staged change not yet written to disk."""

    area: str
    setting: str
    before: str
    after: str


def _fmt_display(value: object) -> str:
    if value is None:
        return "(unset / default)"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return value if len(value) <= 120 else f"{value[:120]}..."
    return str(value)


def build_pending_rows(
    *,
    baseline_prefs: Mapping[str, PrefValue],
    pending_updates: Mapping[str, PrefValue],
    pending_removals: Set[str],
    deduplicate_keys: tuple[str, ...],
    clean_prefs_js: bool,
    raw_user_js_override: bool,
    css_before: CssSectionConfig | None,
    css_after: CssSectionConfig,
    raw_css_override: bool,
) -> tuple[PendingRow, ...]:
    """Compute a structured old -> new table of all staged in-memory edits."""
    rows: list[PendingRow] = []

    if raw_user_js_override:
        rows.append(
            PendingRow(
                area="user.js (raw)",
                setting="Manual raw editor override",
                before="(disk contents)",
                after="(exact editor contents)",
            )
        )
    else:
        for key in sorted(pending_updates):
            old_val = baseline_prefs.get(key)
            new_val = pending_updates[key]
            old_text = (
                "(unset / default)" if old_val is None else _fmt_display(format_pref_value(old_val))
            )
            new_text = _fmt_display(format_pref_value(new_val))
            rows.append(PendingRow(area="user.js", setting=key, before=old_text, after=new_text))

        reset_area = "user.js + prefs.js" if clean_prefs_js else "user.js"
        for key in sorted(pending_removals):
            old_val = baseline_prefs.get(key)
            old_text = (
                "(unset / default)" if old_val is None else _fmt_display(format_pref_value(old_val))
            )
            rows.append(
                PendingRow(
                    area=reset_area,
                    setting=key,
                    before=old_text,
                    after="(reset / remove)",
                )
            )

        if deduplicate_keys:
            rows.append(
                PendingRow(
                    area="user.js",
                    setting="Deduplicate repeated keys",
                    before=", ".join(deduplicate_keys),
                    after="(keep last entry only)",
                )
            )

    if raw_css_override:
        rows.append(
            PendingRow(
                area="userChrome.css (raw)",
                setting="Manual raw editor override",
                before="(disk contents)",
                after="(exact editor contents)",
            )
        )
    elif css_before is not None and css_before != css_after:
        for field in fields(CssSectionConfig):
            old_css_val = getattr(css_before, field.name)
            new_css_val = getattr(css_after, field.name)
            if old_css_val != new_css_val:
                label = _CSS_FIELD_LABELS.get(field.name, field.name)
                rows.append(
                    PendingRow(
                        area="chrome/userChrome.css",
                        setting=label,
                        before=_fmt_display(old_css_val),
                        after=_fmt_display(new_css_val),
                    )
                )

    return tuple(rows)


class PendingChangesTab(QWidget):
    """Displays staged edits before they are written to disk."""

    revert_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._mono_font = make_mono_font(11.0)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(12)

        summary_row = QHBoxLayout()
        summary_row.setContentsMargins(2, 0, 2, 0)
        self._summary_label = QLabel(
            "No staged changes. Edit settings in about:config or userChrome.css to preview them here."
        )
        self._summary_label.setObjectName("MutedLabel")
        self._summary_label.setTextFormat(Qt.TextFormat.PlainText)
        self._summary_label.setWordWrap(True)
        summary_row.addWidget(self._summary_label, stretch=1)

        self._revert_btn = QPushButton("Revert All")
        self._revert_btn.setEnabled(False)
        self._revert_btn.clicked.connect(self.revert_requested.emit)
        summary_row.addWidget(self._revert_btn)
        layout.addLayout(summary_row)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(
            ["TARGET FILE", "SETTING", "CURRENT (ON DISK)", "STAGED (PENDING)"]
        )
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.setWordWrap(False)
        self._table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        vheader = self._table.verticalHeader()
        if vheader is not None:
            vheader.setVisible(False)
            vheader.setDefaultSectionSize(42)
        header = self._table.horizontalHeader()
        if header is not None:
            header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
            self._table.setColumnWidth(0, 240)
            self._table.setColumnWidth(2, 230)
            self._table.setColumnWidth(3, 230)
        layout.addWidget(self._table, stretch=1)

    def set_rows(self, rows: tuple[PendingRow, ...]) -> None:
        """Populate the staged-changes table and update summary controls."""
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(len(rows))
            for idx, row in enumerate(rows):
                area_item = QTableWidgetItem(row.area)
                area_item.setFont(self._mono_font)
                area_item.setForeground(QColor(THEME["blue_soft_fg"]))
                self._table.setItem(idx, 0, area_item)

                self._table.setItem(idx, 1, QTableWidgetItem(row.setting))

                before_item = QTableWidgetItem(row.before)
                before_item.setFont(self._mono_font)
                before_item.setForeground(QColor(THEME["text_muted"]))
                self._table.setItem(idx, 2, before_item)

                after_item = QTableWidgetItem(row.after)
                after_item.setFont(self._mono_font)
                after_item.setForeground(QColor(THEME["accent_soft_fg"]))
                self._table.setItem(idx, 3, after_item)
        finally:
            self._table.setUpdatesEnabled(True)

        has_rows = bool(rows)
        self._revert_btn.setEnabled(has_rows)
        if has_rows:
            self._summary_label.setText(
                f"{len(rows)} staged change(s) waiting in memory. Use Review Diff & Apply below to commit."
            )
        else:
            self._summary_label.setText(
                "No staged changes. Edit settings in about:config or userChrome.css to preview them here."
            )

    def row_count(self) -> int:
        return self._table.rowCount()
