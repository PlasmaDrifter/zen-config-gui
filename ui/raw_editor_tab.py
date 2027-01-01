"""Raw user.js and userChrome.css editors with lightweight syntax highlighting."""

from __future__ import annotations

import re

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ui.theme import THEME


class _SimpleConfigHighlighter(QSyntaxHighlighter):
    """Highlights comments, strings, markers, colors, and !important."""

    def __init__(self, doc: QTextDocument, mode: str) -> None:
        super().__init__(doc)
        self._rules: list[tuple[re.Pattern[str], QTextCharFormat]] = []
        comment_fmt = self._fmt(THEME["text_dim"])
        marker_fmt = self._fmt(THEME["accent"], bold=True)
        string_fmt = self._fmt(THEME["green_soft_fg"])
        keyword_fmt = self._fmt(THEME["blue_soft_fg"], bold=True)
        important_fmt = self._fmt(THEME["amber_soft_fg"], bold=True)

        if mode == "js":
            self._rules.extend(
                [
                    (re.compile(r"\buser_pref\b|\btrue\b|\bfalse\b"), keyword_fmt),
                    (re.compile(r'"(?:\\.|[^"\\])*"'), string_fmt),
                    (re.compile(r"//[^\n]*"), comment_fmt),
                    (re.compile(r"// (?:>>>|<<<) zen-config-gui:[^\n]*"), marker_fmt),
                ]
            )
        else:
            self._rules.extend(
                [
                    (re.compile(r"![Ii][Mm][Pp][Oo][Rr][Tt][Aa][Nn][Tt]"), important_fmt),
                    (re.compile(r"#[0-9A-Fa-f]{3,8}\b"), keyword_fmt),
                    (re.compile(r'"(?:\\.|[^"\\])*"'), string_fmt),
                    (re.compile(r"/\*.*?\*/"), comment_fmt),
                    (re.compile(r"/\* (?:>>>|<<<) zen-config-gui:.*?\*/"), marker_fmt),
                ]
            )

    @staticmethod
    def _fmt(color_hex: str, *, bold: bool = False) -> QTextCharFormat:
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color_hex))
        if bold:
            fmt.setFontWeight(QFont.Weight.Bold)
        return fmt

    def highlightBlock(self, text: str | None) -> None:
        if not text:
            return
        for pattern, fmt in self._rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class RawEditorTab(QWidget):
    """Tabbed raw text editors for user.js and chrome/userChrome.css."""

    raw_state_changed = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._suppress_signals = False
        self._user_js_override = False
        self._css_override = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 14, 0, 12)
        layout.setSpacing(12)

        self._banner = QFrame()
        self._banner.setObjectName("BannerInfo")
        banner_layout = QHBoxLayout(self._banner)
        banner_layout.setContentsMargins(12, 8, 12, 8)
        self._status_label = QLabel(
            "Showing live preview from guided controls. Typing here switches that file to raw override mode."
        )
        self._status_label.setWordWrap(True)
        banner_layout.addWidget(self._status_label, stretch=1)
        self._reset_btn = QPushButton("Discard Raw Overrides")
        self._reset_btn.clicked.connect(self.clear_overrides)
        self._reset_btn.setEnabled(False)
        banner_layout.addWidget(self._reset_btn)
        layout.addWidget(self._banner)

        self._highlighters: list[_SimpleConfigHighlighter] = []
        tabs = QTabWidget()
        self._user_js_edit = QPlainTextEdit()
        self._user_js_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        js_doc = self._user_js_edit.document()
        if js_doc is not None:
            self._highlighters.append(_SimpleConfigHighlighter(js_doc, "js"))
        self._user_js_edit.textChanged.connect(self._on_user_js_edited)
        tabs.addTab(self._user_js_edit, "user.js")

        self._css_edit = QPlainTextEdit()
        self._css_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        css_doc = self._css_edit.document()
        if css_doc is not None:
            self._highlighters.append(_SimpleConfigHighlighter(css_doc, "css"))
        self._css_edit.textChanged.connect(self._on_css_edited)
        tabs.addTab(self._css_edit, "chrome/userChrome.css")

        layout.addWidget(tabs, stretch=1)

    def _on_user_js_edited(self) -> None:
        if self._suppress_signals:
            return
        self._user_js_override = True
        self._update_banner()
        self.raw_state_changed.emit()

    def _on_css_edited(self) -> None:
        if self._suppress_signals:
            return
        self._css_override = True
        self._update_banner()
        self.raw_state_changed.emit()

    def _update_banner(self) -> None:
        active: list[str] = []
        if self._user_js_override:
            active.append("user.js")
        if self._css_override:
            active.append("chrome/userChrome.css")
        if active:
            self._banner.setObjectName("BannerWarning")
            self._status_label.setText(
                f"Raw override active for: {', '.join(active)}. Saving writes the exact editor contents."
            )
            self._reset_btn.setEnabled(True)
        else:
            self._banner.setObjectName("BannerInfo")
            self._status_label.setText(
                "Showing live preview from guided controls. Typing here switches that file to raw override mode."
            )
            self._reset_btn.setEnabled(False)
        style = self._banner.style()
        if style is not None:
            style.unpolish(self._banner)
            style.polish(self._banner)

    def sync_previews(self, user_js_text: str, css_text: str, *, force: bool = False) -> None:
        """Update editor previews unless the user has manually edited that buffer."""
        self._suppress_signals = True
        try:
            if force or not self._user_js_override:
                self._user_js_edit.setPlainText(user_js_text)
                if force:
                    self._user_js_override = False
            if force or not self._css_override:
                self._css_edit.setPlainText(css_text)
                if force:
                    self._css_override = False
        finally:
            self._suppress_signals = False
        self._update_banner()

    def clear_overrides(self) -> None:
        """Clear manual raw overrides and request a refresh from guided controls."""
        self._user_js_override = False
        self._css_override = False
        self._update_banner()
        self.raw_state_changed.emit()

    def has_user_js_override(self) -> bool:
        return self._user_js_override

    def has_css_override(self) -> bool:
        return self._css_override

    def user_js_text(self) -> str:
        return self._user_js_edit.toPlainText()

    def css_text(self) -> str:
        return self._css_edit.toPlainText()
