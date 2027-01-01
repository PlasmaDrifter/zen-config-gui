"""Anodized Spec dark palette and QSS stylesheet for Zen Config GUI."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QFont, QFontMetrics
from PyQt6.QtWidgets import QSpinBox

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def _asset_url(filename: str) -> str:
    path = _ASSETS_DIR / filename
    if not path.is_file():
        return ""
    posix = path.as_posix().replace('"', "")
    return f'url("{posix}")'


THEME: dict[str, str] = {
    "bg": "#121417",
    "rail": "#1b1e22",
    "bottom_bar": "#171a1e",
    "surface": "#14171a",
    "surface_alt": "#20242a",
    "active_nav": "#262b31",
    "surface_deep": "#181b1f",
    "control_bg": "#191d22",
    "hairline": "#1f242a",
    "hairline_section": "#23282e",
    "border": "#2b3036",
    "border_mid": "#30363e",
    "border_strong": "#343a42",
    "border_hover": "#464e59",
    "switch_off": "#31373f",
    "switch_knob": "#f8fafc",
    "text": "#e6e8eb",
    "text_bright": "#f3f4f6",
    "text_row_title": "#eef0f2",
    "text_nav": "#b5bcc4",
    "text_muted": "#949ca6",
    "text_section": "#9aa3ad",
    "text_dim": "#858e98",
    "text_disabled": "#6b737d",
    "accent": "#f07c41",
    "accent_hover": "#f58e59",
    "accent_pressed": "#d86931",
    "accent_ink": "#121417",
    "accent_soft_bg": "#2b1d16",
    "accent_soft_fg": "#f7a97e",
    "accent_soft_border": "#7c4123",
    "green_soft_bg": "#17271d",
    "green_soft_fg": "#8bd4a3",
    "green_soft_border": "#3f6a4d",
    "blue_soft_bg": "#1f2a36",
    "blue_soft_fg": "#9bc3e8",
    "blue_soft_border": "#31485f",
    "amber_soft_bg": "#2b1f14",
    "amber_soft_fg": "#f7b279",
    "amber_soft_border": "#7c4c23",
    "red_soft_bg": "#311a1b",
    "red_soft_fg": "#f5a3a6",
    "red_soft_border": "#783437",
    "header_gold": "#f0b35c",
    "header_gold_line": "#5a4325",
}

UI_FONT_FAMILY = '"Inter", "Cantarell", "Noto Sans", "Segoe UI", system-ui, sans-serif'
MONO_FONT_FAMILY = '"JetBrains Mono", "DejaVu Sans Mono", "Liberation Mono", monospace'
MONO_FONT_FAMILIES: tuple[str, ...] = (
    "JetBrains Mono",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "monospace",
)


def make_mono_font(
    point_size: float = 11.0, *, weight: QFont.Weight = QFont.Weight.Normal
) -> QFont:
    """Create a monospace QFont preserving the full fallback chain."""
    font = QFont()
    font.setFamilies(list(MONO_FONT_FAMILIES))
    font.setPointSizeF(point_size)
    font.setWeight(weight)
    return font


def fit_spinbox_width(spin: QSpinBox) -> int:
    """Size a spinbox compactly to fit its widest possible value and suffix."""
    lo_text = f"{spin.minimum()}{spin.suffix()}"
    hi_text = f"{spin.maximum()}{spin.suffix()}"
    widest = lo_text if len(lo_text) >= len(hi_text) else hi_text
    mono_px = make_mono_font()
    mono_px.setPixelSize(15)
    text_w = QFontMetrics(mono_px).horizontalAdvance(widest)
    # 8px left pad + 22px right pad + 20px stepper area + borders/internal margin
    width = max(84, text_w + 68)
    spin.setFixedWidth(width)
    return width


def build_stylesheet() -> str:
    """Return the application-wide Anodized Spec QSS stylesheet."""
    t = THEME
    check_url = _asset_url("check-dark.svg")
    down_url = _asset_url("chevron-down.svg")
    up_url = _asset_url("chevron-up.svg")
    check_img = f"image: {check_url};" if check_url else ""
    down_img = f"image: {down_url};" if down_url else ""
    up_img = f"image: {up_url};" if up_url else ""
    return f"""
    QMainWindow, QDialog {{
        background-color: {t["bg"]};
        color: {t["text"]};
        font-family: {UI_FONT_FAMILY};
    }}
    QWidget {{
        color: {t["text"]};
        font-family: {UI_FONT_FAMILY};
        font-size: 15px;
    }}
    QFrame#SidebarRail {{
        background-color: {t["rail"]};
        border: none;
        border-right: 1px solid {t["border"]};
    }}
    QFrame#RailBrand {{
        background-color: transparent;
        border: none;
        border-bottom: 1px solid {t["border"]};
    }}
    QLabel#BrandName {{
        color: {t["text_bright"]};
        font-size: 17px;
        font-weight: 600;
    }}
    QFrame#ProfileBox {{
        background-color: {t["surface"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
    }}
    QLabel#ProfileLabel {{
        color: {t["text_muted"]};
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 0.6px;
    }}
    QFrame#NavGroupHeader {{
        background-color: transparent;
        border: none;
        border-bottom: 1px solid {t["header_gold_line"]};
    }}
    QLabel#NavGroupLabel {{
        color: {t["header_gold"]};
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 1.1px;
    }}
    QFrame#RailFoot {{
        background-color: transparent;
        border: none;
        border-top: 1px solid {t["border"]};
    }}
    QFrame#WorkspaceHeader {{
        background-color: {t["bg"]};
        border: none;
        border-bottom: 1px solid {t["active_nav"]};
    }}
    QLabel#PageTitle {{
        color: {t["text_bright"]};
        font-size: 28px;
        font-weight: 600;
    }}
    QLabel#PageSubtitle {{
        color: {t["text_muted"]};
        font-size: 15px;
    }}
    QLabel#TitleLabel {{
        color: {t["text_bright"]};
        font-size: 18px;
        font-weight: 600;
    }}
    QLabel#MutedLabel {{
        color: {t["text_muted"]};
        font-size: 15px;
    }}
    QLabel#RowTitle {{
        color: {t["text_row_title"]};
        font-size: 16px;
        font-weight: 500;
    }}
    QLabel#RowDesc {{
        color: {t["text_dim"]};
        font-size: 14px;
    }}
    QLabel#KeyBadge {{
        color: {t["text_dim"]};
        font-family: {MONO_FONT_FAMILY};
        font-size: 14px;
    }}
    QFrame#SectionHeaderRow {{
        background-color: transparent;
        border: none;
        border-bottom: 1px solid {t["header_gold_line"]};
    }}
    QLabel#SectionHeading {{
        color: {t["header_gold"]};
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1.0px;
    }}
    QFrame#SettingRow {{
        background-color: transparent;
        border: none;
        border-bottom: 1px solid {t["hairline"]};
    }}
    QFrame#FooterOptionRow {{
        background-color: transparent;
        border: none;
        border-top: 1px solid {t["hairline"]};
    }}
    QFrame#ActionBar {{
        background-color: {t["bottom_bar"]};
        border: none;
        border-top: 1px solid {t["border"]};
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
        background-color: {t["accent_soft_bg"]};
        color: {t["accent_soft_fg"]};
        border: 1px solid {t["accent_soft_border"]};
        border-radius: 10px;
        padding: 2px 8px;
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#PillStopped {{
        background-color: {t["green_soft_bg"]};
        color: {t["green_soft_fg"]};
        border: 1px solid {t["green_soft_border"]};
        border-radius: 10px;
        padding: 2px 8px;
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#PillInfo {{
        background-color: {t["blue_soft_bg"]};
        color: {t["blue_soft_fg"]};
        border: 1px solid {t["blue_soft_border"]};
        border-radius: 4px;
        padding: 2px 8px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
    }}
    QLabel#PillDrift {{
        background-color: {t["red_soft_bg"]};
        color: {t["red_soft_fg"]};
        border: 1px solid {t["red_soft_border"]};
        border-radius: 4px;
        padding: 2px 8px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#ChipDefault {{
        background-color: transparent;
        color: {t["text_muted"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 4px;
        padding: 3px 10px;
        min-width: 78px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
    }}
    QLabel#ChipPrefs {{
        background-color: {t["blue_soft_bg"]};
        color: {t["blue_soft_fg"]};
        border: 1px solid {t["blue_soft_border"]};
        border-radius: 4px;
        padding: 3px 10px;
        min-width: 78px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
    }}
    QLabel#ChipUser {{
        background-color: {t["blue_soft_bg"]};
        color: {t["blue_soft_fg"]};
        border: 1px solid {t["blue_soft_border"]};
        border-radius: 4px;
        padding: 3px 10px;
        min-width: 78px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
    }}
    QLabel#ChipUserPrefs {{
        background-color: {t["blue_soft_bg"]};
        color: {t["blue_soft_fg"]};
        border: 1px solid {t["blue_soft_border"]};
        border-radius: 4px;
        padding: 3px 10px;
        min-width: 78px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
    }}
    QLabel#ChipPending {{
        background-color: {t["blue_soft_bg"]};
        color: {t["text_bright"]};
        border: 1px solid {t["blue_soft_fg"]};
        border-radius: 4px;
        padding: 3px 10px;
        min-width: 78px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
    }}
    QLabel#ChipDrift {{
        background-color: {t["red_soft_bg"]};
        color: {t["red_soft_fg"]};
        border: 1px solid {t["red_soft_border"]};
        border-radius: 4px;
        padding: 3px 10px;
        min-width: 78px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#DirtyText {{
        color: {t["text"]};
        font-size: 15px;
    }}
    QLabel#DirtyTextClean {{
        color: {t["text_muted"]};
        font-size: 15px;
    }}
    QPushButton {{
        background-color: {t["surface_alt"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 6px;
        padding: 7px 14px;
        color: {t["text"]};
        font-size: 15px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: {t["active_nav"]};
        border-color: {t["border_hover"]};
    }}
    QPushButton:pressed {{
        background-color: {t["surface"]};
    }}
    QPushButton:focus {{
        border-color: #667382;
    }}
    QPushButton#SecondaryAccentButton {{
        background-color: {t["accent_soft_bg"]};
        border: 1px solid {t["accent_soft_border"]};
        color: {t["accent_soft_fg"]};
        font-weight: 600;
        padding: 7px 14px;
    }}
    QPushButton#SecondaryAccentButton:hover {{
        background-color: #36241b;
        border-color: {t["accent"]};
        color: {t["text_bright"]};
    }}
    QPushButton#SecondaryAccentButton:pressed {{
        background-color: {t["surface"]};
    }}
    QPushButton:disabled {{
        color: {t["text_disabled"]};
        background-color: transparent;
        border-color: {t["border"]};
    }}
    QPushButton#RailButton {{
        background-color: {t["surface_alt"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 6px;
        padding: 6px 6px;
        font-size: 13px;
        font-weight: 500;
        color: {t["text"]};
    }}
    QPushButton#RailButton:hover {{
        background-color: {t["active_nav"]};
        border-color: {t["border_hover"]};
    }}
    QPushButton#RailButton:pressed {{
        background-color: {t["surface"]};
    }}
    QPushButton#ResetButton {{
        background-color: transparent;
        border: 1px solid {t["border"]};
        border-radius: 5px;
        padding: 5px 8px;
        font-size: 13px;
        color: {t["text_muted"]};
    }}
    QPushButton#CopyKeyButton {{
        background-color: transparent;
        border: 1px solid {t["active_nav"]};
        border-radius: 4px;
        padding: 1px 8px;
        font-size: 12px;
        font-weight: 500;
        color: {t["text_muted"]};
    }}
    QPushButton#CopyKeyButton:hover {{
        background-color: {t["surface_alt"]};
        border-color: {t["border_hover"]};
        color: {t["text_bright"]};
    }}
    QPushButton#CopyKeyButton:pressed {{
        background-color: {t["surface"]};
    }}
    QPushButton#ResetButton:hover {{
        background-color: {t["surface_alt"]};
        border-color: {t["border_hover"]};
        color: {t["text_bright"]};
    }}
    QPushButton#ResetButton:disabled {{
        color: #525a63;
        border-color: #1c2026;
        background-color: transparent;
    }}
    QPushButton#PrimaryButton {{
        background-color: {t["accent"]};
        border: 1px solid {t["accent"]};
        color: {t["accent_ink"]};
        font-weight: 600;
        padding: 7px 16px;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {t["accent_hover"]};
        border-color: {t["accent_hover"]};
    }}
    QPushButton#PrimaryButton:pressed {{
        background-color: {t["accent_pressed"]};
        border-color: {t["accent_pressed"]};
    }}
    QPushButton#PrimaryButton:focus {{
        border: 1px solid {t["text_bright"]};
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: {t["surface_alt"]};
        border-color: {t["border"]};
        color: {t["text_disabled"]};
    }}
    QLineEdit#QuickSearch {{
        background-color: {t["surface_deep"]};
        border: 1px solid {t["border_mid"]};
        border-radius: 6px;
        padding: 7px 12px;
        color: {t["text"]};
        font-size: 15px;
    }}
    QLineEdit#QuickSearch:focus {{
        border-color: #667382;
    }}
    QComboBox, QLineEdit, QSpinBox {{
        background-color: {t["control_bg"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 6px;
        padding: 6px 10px;
        color: {t["text_row_title"]};
        font-size: 15px;
    }}
    QComboBox {{
        padding-right: 26px;
    }}
    QSpinBox {{
        font-family: {MONO_FONT_FAMILY};
        padding: 4px 8px;
        padding-right: 22px;
    }}
    QSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 20px;
        border-left: 1px solid {t["border"]};
        border-top-right-radius: 5px;
        background-color: transparent;
    }}
    QSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 20px;
        border-left: 1px solid {t["border"]};
        border-bottom-right-radius: 5px;
        background-color: transparent;
    }}
    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background-color: {t["active_nav"]};
    }}
    QSpinBox::up-arrow {{
        {up_img}
        width: 9px;
        height: 9px;
    }}
    QSpinBox::down-arrow {{
        {down_img}
        width: 9px;
        height: 9px;
    }}
    QComboBox:hover, QLineEdit:hover, QSpinBox:hover {{
        border-color: {t["border_hover"]};
    }}
    QComboBox:focus, QLineEdit:focus, QSpinBox:focus, QPlainTextEdit:focus {{
        border-color: #667382;
    }}
    QComboBox:disabled, QLineEdit:disabled, QSpinBox:disabled {{
        color: {t["text_disabled"]};
        background-color: {t["surface"]};
        border-color: {t["hairline"]};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        border: none;
        width: 24px;
    }}
    QComboBox::down-arrow {{
        {down_img}
        width: 11px;
        height: 11px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {t["rail"]};
        border: 1px solid {t["border_strong"]};
        color: {t["text"]};
        selection-background-color: {t["active_nav"]};
        selection-color: {t["text_bright"]};
        outline: none;
    }}
    QPlainTextEdit {{
        background-color: {t["control_bg"]};
        border: 1px solid {t["border"]};
        border-radius: 6px;
        color: {t["text"]};
        font-family: {MONO_FONT_FAMILY};
        font-size: 15px;
        selection-background-color: {t["accent_soft_bg"]};
        selection-color: {t["text_bright"]};
    }}
    QTabWidget::pane {{
        border: none;
        border-top: 1px solid {t["active_nav"]};
        background-color: {t["bg"]};
    }}
    QTabBar::tab {{
        background-color: transparent;
        border: none;
        border-bottom: 2px solid transparent;
        padding: 8px 16px;
        margin-right: 4px;
        font-size: 15px;
        font-weight: 500;
        color: {t["text_muted"]};
    }}
    QTabBar::tab:hover {{
        color: {t["text"]};
    }}
    QTabBar::tab:selected {{
        color: {t["text_bright"]};
        border-bottom: 2px solid {t["accent"]};
        font-weight: 600;
    }}
    QTableWidget {{
        background-color: {t["bg"]};
        alternate-background-color: #16191d;
        border: none;
        border-top: 1px solid {t["active_nav"]};
        gridline-color: {t["hairline"]};
        font-size: 15px;
        selection-background-color: {t["active_nav"]};
        selection-color: {t["text_bright"]};
    }}
    QTableWidget::item {{
        padding: 6px 8px;
        border-bottom: 1px solid {t["hairline"]};
    }}
    QTableWidget::item:selected {{
        background-color: {t["active_nav"]};
        color: {t["text_bright"]};
    }}
    QHeaderView::section {{
        background-color: {t["bg"]};
        color: {t["text_section"]};
        border: none;
        border-bottom: 1px solid {t["active_nav"]};
        padding: 8px 8px;
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 0.5px;
    }}
    QTableCornerButton::section {{
        background-color: {t["bg"]};
        border: none;
        border-bottom: 1px solid {t["active_nav"]};
    }}
    QListWidget {{
        background-color: {t["control_bg"]};
        border: 1px solid {t["border"]};
        border-radius: 6px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 15px;
        outline: none;
    }}
    QListWidget::item {{
        padding: 8px 10px;
        border-bottom: 1px solid {t["hairline"]};
    }}
    QListWidget::item:selected {{
        background-color: {t["active_nav"]};
        color: {t["text_bright"]};
    }}
    QScrollArea {{
        border: none;
        background-color: {t["bg"]};
    }}
    QScrollArea > QWidget > QWidget {{
        background-color: {t["bg"]};
    }}
    QScrollArea#RailScroll {{
        border: none;
        background-color: {t["rail"]};
    }}
    QScrollArea#RailScroll > QWidget > QWidget {{
        background-color: {t["rail"]};
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {t["border_strong"]};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {t["border_hover"]};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background: {t["border_strong"]};
        border-radius: 4px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {t["border_hover"]};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}
    QCheckBox {{
        spacing: 8px;
        color: {t["text"]};
        font-size: 15px;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1px solid {t["border_strong"]};
        background-color: {t["control_bg"]};
    }}
    QCheckBox::indicator:hover {{
        border-color: {t["border_hover"]};
    }}
    QCheckBox::indicator:checked {{
        background-color: {t["accent"]};
        border-color: {t["accent"]};
        {check_img}
    }}
    QCheckBox::indicator:disabled {{
        background-color: {t["surface"]};
        border-color: {t["hairline"]};
    }}
    """
