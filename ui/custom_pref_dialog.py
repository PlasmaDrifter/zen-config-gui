"""Dialog for adding or editing an arbitrary about:config user.js preference."""

from __future__ import annotations

from typing import cast

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from core.models import PrefType, PrefValue
from core.prefs_store import parse_pref_input, validate_pref_key


class CustomPrefDialog(QDialog):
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
        self.resize(480, 210)
        self._result: tuple[str, PrefValue] | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        grid = QGridLayout()
        grid.setSpacing(10)
        grid.addWidget(QLabel("Preference key"), 0, 0)
        self._key_edit = QLineEdit(key)
        self._key_edit.setPlaceholderText("e.g. mousewheel.min_line_scroll_amount")
        grid.addWidget(self._key_edit, 0, 1)

        grid.addWidget(QLabel("Type"), 1, 0)
        self._type_combo = QComboBox()
        self._type_combo.addItems(["bool", "int", "str"])
        self._type_combo.setCurrentText(pref_type)
        grid.addWidget(self._type_combo, 1, 1)

        grid.addWidget(QLabel("Value"), 2, 0)
        self._val_edit = QLineEdit(value_text)
        grid.addWidget(self._val_edit, 2, 1)
        layout.addLayout(grid)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn is not None:
            ok_btn.setObjectName("PrimaryButton")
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
