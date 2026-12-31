"""Dark theme palette and QSS stylesheet matching Zen companion tools."""

from __future__ import annotations

THEME: dict[str, str] = {
    "bg": "#161618",
    "surface": "#202024",
    "surface_alt": "#26262b",
    "surface_deep": "#111113",
    "border": "#2f2f35",
    "border_strong": "#3a3a42",
    "text": "#f0eee9",
    "text_bright": "#f7f5f0",
    "text_muted": "#9a9791",
    "text_dim": "#6e6c67",
    "accent": "#f76f53",
    "accent_hover": "#ff8166",
    "accent_pressed": "#e05a3e",
    "accent_soft_bg": "#3a231e",
    "accent_soft_fg": "#ff9c87",
    "accent_soft_border": "#6e3529",
    "green_soft_bg": "#1a2a21",
    "green_soft_fg": "#86efac",
    "green_soft_border": "#2f6f44",
    "blue_soft_bg": "#182436",
    "blue_soft_fg": "#93c5fd",
    "blue_soft_border": "#2b4d78",
    "amber_soft_bg": "#332512",
    "amber_soft_fg": "#fcd34d",
    "amber_soft_border": "#7c5315",
    "red_soft_bg": "#361c1d",
    "red_soft_fg": "#fca5a5",
    "red_soft_border": "#7f2d2f",
}


def build_stylesheet() -> str:
    """Return the application-wide QSS stylesheet."""
    t = THEME
    return f"""
    QMainWindow, QDialog {{
        background-color: {t["bg"]};
        color: {t["text"]};
    }}
    QWidget {{
        color: {t["text"]};
        font-size: 14px;
    }}
    QLabel#TitleLabel {{
        color: {t["text_bright"]};
        font-size: 17px;
        font-weight: 600;
    }}
    QLabel#MutedLabel {{
        color: {t["text_muted"]};
        font-size: 13px;
    }}
    QLabel#KeyBadge {{
        color: {t["text_muted"]};
        font-family: monospace;
        font-size: 13px;
    }}
    QFrame#Card {{
        background-color: {t["surface"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
    }}
    QFrame#BannerWarning {{
        background-color: {t["amber_soft_bg"]};
        border: 1px solid {t["amber_soft_border"]};
        border-radius: 6px;
    }}
    QFrame#BannerInfo {{
        background-color: {t["blue_soft_bg"]};
        border: 1px solid {t["blue_soft_border"]};
        border-radius: 6px;
    }}
    QFrame#BannerSuccess {{
        background-color: {t["green_soft_bg"]};
        border: 1px solid {t["green_soft_border"]};
        border-radius: 6px;
    }}
    QLabel#PillRunning {{
        background-color: {t["amber_soft_bg"]};
        color: {t["amber_soft_fg"]};
        border: 1px solid {t["amber_soft_border"]};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#PillStopped {{
        background-color: {t["green_soft_bg"]};
        color: {t["green_soft_fg"]};
        border: 1px solid {t["green_soft_border"]};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#PillInfo {{
        background-color: {t["blue_soft_bg"]};
        color: {t["blue_soft_fg"]};
        border: 1px solid {t["blue_soft_border"]};
        border-radius: 8px;
        padding: 2px 8px;
        font-size: 12px;
    }}
    QLabel#PillDrift {{
        background-color: {t["red_soft_bg"]};
        color: {t["red_soft_fg"]};
        border: 1px solid {t["red_soft_border"]};
        border-radius: 8px;
        padding: 2px 8px;
        font-size: 12px;
    }}
    QPushButton {{
        background-color: {t["surface_alt"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 6px;
        padding: 6px 12px;
        color: {t["text"]};
    }}
    QPushButton:hover {{
        background-color: #2f2f36;
        border-color: #4a4a55;
    }}
    QPushButton:pressed {{
        background-color: #1b1b1f;
    }}
    QPushButton:disabled {{
        color: {t["text_dim"]};
        background-color: {t["surface"]};
        border-color: {t["border"]};
    }}
    QPushButton#PrimaryButton {{
        background-color: {t["accent"]};
        border-color: {t["accent"]};
        color: #161618;
        font-weight: 600;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {t["accent_hover"]};
        border-color: {t["accent_hover"]};
    }}
    QPushButton#PrimaryButton:pressed {{
        background-color: {t["accent_pressed"]};
        border-color: {t["accent_pressed"]};
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: {t["surface_alt"]};
        border-color: {t["border"]};
        color: {t["text_dim"]};
    }}
    QComboBox, QLineEdit, QSpinBox {{
        background-color: {t["surface_deep"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 6px;
        padding: 5px 8px;
        color: {t["text"]};
    }}
    QComboBox:focus, QLineEdit:focus, QSpinBox:focus, QPlainTextEdit:focus {{
        border-color: {t["accent"]};
    }}
    QComboBox QAbstractItemView {{
        background-color: {t["surface_alt"]};
        border: 1px solid {t["border_strong"]};
        selection-background-color: {t["accent_soft_bg"]};
        selection-color: {t["text_bright"]};
    }}
    QPlainTextEdit {{
        background-color: {t["surface_deep"]};
        border: 1px solid {t["border"]};
        border-radius: 6px;
        color: {t["text"]};
        font-family: monospace;
        font-size: 14px;
    }}
    QTabWidget::pane {{
        border: 1px solid {t["border"]};
        border-radius: 6px;
        background-color: {t["bg"]};
    }}
    QTabBar::tab {{
        background-color: {t["surface"]};
        border: 1px solid {t["border"]};
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        padding: 8px 16px;
        margin-right: 3px;
        font-size: 14px;
        font-weight: 500;
        color: {t["text_muted"]};
    }}
    QTabBar::tab:selected {{
        background-color: {t["surface_alt"]};
        color: {t["text_bright"]};
        border-color: {t["border_strong"]};
    }}
    QTableWidget {{
        background-color: {t["surface_deep"]};
        border: 1px solid {t["border"]};
        border-radius: 6px;
        gridline-color: {t["border"]};
        alternate-background-color: #151518;
        font-size: 14px;
    }}
    QHeaderView::section {{
        background-color: {t["surface_alt"]};
        color: {t["text_muted"]};
        border: none;
        border-bottom: 1px solid {t["border_strong"]};
        border-right: 1px solid {t["border"]};
        padding: 7px 9px;
        font-size: 14px;
        font-weight: 600;
    }}
    QScrollArea {{
        border: none;
        background-color: {t["bg"]};
    }}
    QScrollArea > QWidget > QWidget {{
        background-color: {t["bg"]};
    }}
    QTableCornerButton::section {{
        background-color: {t["surface_alt"]};
        border: none;
        border-bottom: 1px solid {t["border_strong"]};
        border-right: 1px solid {t["border"]};
    }}
    QTableWidget::item:selected {{
        background-color: {t["accent_soft_bg"]};
        color: {t["text_bright"]};
    }}
    QScrollBar:vertical {{
        background: {t["bg"]};
        width: 10px;
    }}
    QScrollBar::handle:vertical {{
        background: {t["border_strong"]};
        border-radius: 5px;
        min-height: 24px;
    }}
    QCheckBox {{
        spacing: 8px;
    }}
    """
