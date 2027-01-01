"""Persistent 264px left sidebar rail matching the Anodized Spec layout."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPaintEvent, QPen
from PyQt6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ui.theme import THEME, make_mono_font


@dataclass(frozen=True)
class NavSection:
    """Metadata describing a sidebar navigation destination."""

    section_id: str
    group: str
    label: str
    title: str
    subtitle: str
    workspace: str


NAV_SECTIONS: tuple[NavSection, ...] = (
    NavSection(
        section_id="layout",
        group="about:config",
        label="Layout & Borders",
        title="Layout & Borders",
        subtitle="Staged changes remain in memory until you review the diff and apply.",
        workspace="about",
    ),
    NavSection(
        section_id="scrolling",
        group="about:config",
        label="Scrolling",
        title="Scrolling",
        subtitle="Mousewheel step sizes, multipliers, and spring-physics smooth scrolling.",
        workspace="about",
    ),
    NavSection(
        section_id="tabs",
        group="about:config",
        label="Tabs & Folders",
        title="Tabs & Folders",
        subtitle="Tab insertion, close focus, unloaded icons, and folder behavior.",
        workspace="about",
    ),
    NavSection(
        section_id="urlbar",
        group="about:config",
        label="URL Bar",
        title="URL Bar",
        subtitle="New-tab overlay behavior and floating URL bar mode.",
        workspace="about",
    ),
    NavSection(
        section_id="compact",
        group="about:config",
        label="Compact Mode",
        title="Compact Mode",
        subtitle="Auto-hide startup state, sidebar tinting, and hover edge offsets.",
        workspace="about",
    ),
    NavSection(
        section_id="glance_media",
        group="about:config",
        label="Glance & Media",
        title="Glance & Media",
        subtitle="Glance activation modifiers, tab media controls, SVG icons, and animations.",
        workspace="about",
    ),
    NavSection(
        section_id="transparency",
        group="about:config",
        label="Transparency & Perf",
        title="Transparency & Performance",
        subtitle="Linux compositor transparency and GPU backdrop-filter rendering.",
        workspace="about",
    ),
    NavSection(
        section_id="memory",
        group="about:config",
        label="Memory & Cache",
        title="Memory & Cache",
        subtitle="Disk/RAM cache caps, sessionstore write interval, and process limits.",
        workspace="about",
    ),
    NavSection(
        section_id="all",
        group="about:config",
        label="All Preferences",
        title="All Preferences",
        subtitle="Search, inspect, add, edit, or reset any user.js or prefs.js entry.",
        workspace="about",
    ),
    NavSection(
        section_id="css_toolbar",
        group="Stylesheets",
        label="Toolbar & Icons",
        title="Toolbar & Icons",
        subtitle="userChrome.css rules for toolbar color, favicons, essentials, and dropdown icon URL.",
        workspace="chrome",
    ),
    NavSection(
        section_id="css_urlbar",
        group="Stylesheets",
        label="URL Bar & Tabs",
        title="URL Bar & Tabs",
        subtitle="Community userChrome.css tweaks for blur, solid bar fill, tab height, and highlights.",
        workspace="chrome",
    ),
    NavSection(
        section_id="css_library",
        group="Stylesheets",
        label="Library Panel",
        title="Library Panel",
        subtitle="Compact horizontal Library panel layout, visible tabs, and SVG sprite colors.",
        workspace="chrome",
    ),
    NavSection(
        section_id="css_visibility",
        group="Stylesheets",
        label="Visibility & Offsets",
        title="Visibility & Offsets",
        subtitle="Vertical toolbar/window offsets and toggles to hide extra sidebar elements.",
        workspace="chrome",
    ),
    NavSection(
        section_id="pending",
        group="Workspace",
        label="Pending Changes",
        title="Pending Changes",
        subtitle="Review every staged in-memory change before generating the unified diff.",
        workspace="pending",
    ),
    NavSection(
        section_id="raw",
        group="Workspace",
        label="Raw Files",
        title="Raw Files",
        subtitle="Inspect live-generated output or switch a file to manual raw override mode.",
        workspace="raw",
    ),
    NavSection(
        section_id="profiles",
        group="Workspace",
        label="Profiles (ini)",
        title="Profiles (profiles.ini)",
        subtitle="Set default profile, rename entries, repoint moved folders, and check stale installs.",
        workspace="profiles",
    ),
)

NAV_SECTION_BY_ID: dict[str, NavSection] = {s.section_id: s for s in NAV_SECTIONS}
_GROUP_ORDER: tuple[str, ...] = ("about:config", "Stylesheets", "Workspace")


class _BrandMark(QWidget):
    """24x24 rounded amber brand square matching the Anodized Spec mark."""

    def __init__(self, icon_path: Path | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(24, 24)
        self._icon = (
            QIcon(str(icon_path)) if icon_path is not None and icon_path.is_file() else None
        )

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        del a0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._icon is not None and not self._icon.isNull():
            self._icon.paint(painter, 0, 0, 24, 24)
            painter.end()
            return
        pen = QPen(QColor(THEME["accent"]), 2.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(1.0, 1.0, 22.0, 22.0), 6.0, 6.0)
        font = QFont(self.font())
        font.setPointSizeF(10.0)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(QRectF(0.0, 0.0, 24.0, 24.0), int(Qt.AlignmentFlag.AlignCenter), "Z")
        painter.end()


class NavItemButton(QAbstractButton):
    """Flat checkable navigation item with painted active dot or live amber count."""

    def __init__(self, section: NavSection, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.section_id = section.section_id
        self.setText(section.label)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedHeight(29)
        self._badge_count = 0

    def set_badge_count(self, count: int) -> None:
        if self._badge_count != count:
            self._badge_count = count
            self.update()

    def badge_count(self) -> int:
        return self._badge_count

    def sizeHint(self) -> QSize:
        return QSize(224, 29)

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        del a0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
        checked = self.isChecked()
        hovered = self.underMouse()

        if checked:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME["active_nav"]))
            painter.drawRoundedRect(rect, 6.0, 6.0)
        elif hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME["surface_alt"]))
            painter.drawRoundedRect(rect, 6.0, 6.0)

        if self.hasFocus():
            painter.setPen(QPen(QColor(THEME["accent"]), 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 6.0, 6.0)

        text_color = QColor(
            THEME["text_bright"] if checked else THEME["text"] if hovered else THEME["text_nav"]
        )
        font = QFont(self.font())
        font.setPointSizeF(11.0)
        font.setWeight(QFont.Weight.DemiBold if checked else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(text_color)
        right_reserve = 36.0 if self._badge_count > 0 else 22.0
        painter.drawText(
            QRectF(14.0, 0.0, float(self.width()) - 14.0 - right_reserve, float(self.height())),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self.text(),
        )

        if self._badge_count > 0:
            mono = make_mono_font(10.5, weight=QFont.Weight.DemiBold)
            painter.setFont(mono)
            painter.setPen(QColor(THEME["accent"]))
            painter.drawText(
                QRectF(float(self.width()) - 42.0, 0.0, 32.0, float(self.height())),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                str(self._badge_count),
            )
        elif checked:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME["accent"]))
            dot_x = float(self.width() - 16)
            dot_y = float((self.height() - 6) / 2.0)
            painter.drawEllipse(QRectF(dot_x, dot_y, 6.0, 6.0))
        painter.end()


def abbreviate_home_path(path: Path) -> str:
    """Format a path compactly using ~ when inside the current user's home."""
    home = Path.home()
    try:
        rel = path.relative_to(home)
        return "~" if str(rel) == "." else f"~/{rel}"
    except ValueError:
        return str(path)


class SidebarRail(QFrame):
    """Full-height left navigation rail with brand, active profile box, nav groups, and footer."""

    section_selected = pyqtSignal(str)
    root_browse_requested = pyqtSignal()
    refresh_requested = pyqtSignal()
    open_folder_requested = pyqtSignal()
    backups_requested = pyqtSignal()
    copy_requested = pyqtSignal()
    launch_requested = pyqtSignal()

    def __init__(self, app_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SidebarRail")
        self.setFixedWidth(276)
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, NavItemButton] = {}
        self._build_ui(app_name)

    def _build_ui(self, app_name: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # Brand
        brand = QFrame()
        brand.setObjectName("RailBrand")
        brand_row = QHBoxLayout(brand)
        brand_row.setContentsMargins(6, 2, 6, 10)
        brand_row.setSpacing(10)
        icon_file = Path(__file__).resolve().parent.parent / "assets" / "zen-config-gui.svg"
        brand_row.addWidget(_BrandMark(icon_file if icon_file.is_file() else None))
        brand_name = QLabel(app_name)
        brand_name.setObjectName("BrandName")
        brand_row.addWidget(brand_name)
        brand_row.addStretch(1)
        root.addWidget(brand)

        # Active Profile Box
        profile_box = QFrame()
        profile_box.setObjectName("ProfileBox")
        pb = QVBoxLayout(profile_box)
        pb.setContentsMargins(10, 8, 10, 8)
        pb.setSpacing(6)

        pb_top = QHBoxLayout()
        pb_top.setSpacing(6)
        pb_lbl = QLabel("ACTIVE PROFILE")
        pb_lbl.setObjectName("ProfileLabel")
        pb_top.addWidget(pb_lbl)
        pb_top.addStretch(1)
        self.status_pill = QLabel("No profile")
        self.status_pill.setObjectName("PillInfo")
        self.status_pill.setTextFormat(Qt.TextFormat.PlainText)
        pb_top.addWidget(self.status_pill)
        pb.addLayout(pb_top)

        self.profile_combo = QComboBox()
        self.profile_combo.setToolTip("Select Zen Browser profile")
        pb.addWidget(self.profile_combo)

        root_row = QHBoxLayout()
        root_row.setSpacing(6)
        self.root_combo = QComboBox()
        self.root_combo.setToolTip("Select Zen root folder containing profiles.ini")
        root_row.addWidget(self.root_combo, stretch=1)
        browse_btn = QPushButton("...")
        browse_btn.setObjectName("RailButton")
        browse_btn.setFixedSize(32, 30)
        browse_btn.setToolTip("Browse for a folder containing profiles.ini")
        browse_btn.clicked.connect(self.root_browse_requested.emit)
        root_row.addWidget(browse_btn)
        pb.addLayout(root_row)

        quick_row = QHBoxLayout()
        quick_row.setSpacing(6)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("RailButton")
        refresh_btn.clicked.connect(self.refresh_requested.emit)
        quick_row.addWidget(refresh_btn)
        open_btn = QPushButton("Open Folder")
        open_btn.setObjectName("RailButton")
        open_btn.clicked.connect(self.open_folder_requested.emit)
        quick_row.addWidget(open_btn)
        pb.addLayout(quick_row)
        root.addWidget(profile_box)

        # Scrollable nav groups
        scroll = QScrollArea()
        scroll.setObjectName("RailScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_container = QWidget()
        nav_layout = QVBoxLayout(nav_container)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(12)

        for group_idx, group_name in enumerate(_GROUP_ORDER):
            group_box = QVBoxLayout()
            group_box.setSpacing(2)
            head_frame = QFrame()
            head_frame.setObjectName("NavGroupHeader")
            head_row = QHBoxLayout(head_frame)
            top_pad = 2 if group_idx == 0 else 6
            head_row.setContentsMargins(6, top_pad, 6, 4)
            head = QLabel(group_name.upper())
            head.setObjectName("NavGroupLabel")
            head_row.addWidget(head)
            head_row.addStretch(1)
            group_box.addWidget(head_frame)
            for section in NAV_SECTIONS:
                if section.group != group_name:
                    continue
                btn = NavItemButton(section)
                btn.clicked.connect(
                    lambda _=False, sid=section.section_id: self.section_selected.emit(sid)
                )
                self._nav_group.addButton(btn)
                self._nav_buttons[section.section_id] = btn
                group_box.addWidget(btn)
            nav_layout.addLayout(group_box)

        nav_layout.addStretch(1)
        scroll.setWidget(nav_container)
        root.addWidget(scroll, stretch=1)

        # Footer buttons
        foot = QFrame()
        foot.setObjectName("RailFoot")
        foot_row = QHBoxLayout(foot)
        foot_row.setContentsMargins(0, 10, 0, 0)
        foot_row.setSpacing(6)

        self.backups_btn = QPushButton("Backups")
        self.backups_btn.setObjectName("RailButton")
        self.backups_btn.setToolTip("View, create, or restore config backups")
        self.backups_btn.clicked.connect(self.backups_requested.emit)

        copy_btn = QPushButton("Copy To")
        copy_btn.setObjectName("RailButton")
        copy_btn.setToolTip("Copy managed settings to another profile")
        copy_btn.clicked.connect(self.copy_requested.emit)

        launch_btn = QPushButton("Launch")
        launch_btn.setObjectName("RailButton")
        launch_btn.setToolTip("Launch this Zen Browser profile")
        launch_btn.clicked.connect(self.launch_requested.emit)

        for foot_btn in (self.backups_btn, copy_btn, launch_btn):
            foot_row.addWidget(foot_btn, stretch=1)
        root.addWidget(foot)

        self.select_section("layout")

    def select_section(self, section_id: str) -> None:
        btn = self._nav_buttons.get(section_id)
        if btn is not None:
            btn.setChecked(True)

    def current_section(self) -> str:
        for sid, btn in self._nav_buttons.items():
            if btn.isChecked():
                return sid
        return "layout"

    def set_pending_count(self, count: int) -> None:
        btn = self._nav_buttons.get("pending")
        if btn is not None:
            btn.set_badge_count(count)

    def pending_count(self) -> int:
        btn = self._nav_buttons.get("pending")
        return btn.badge_count() if btn is not None else 0

    def nav_label(self, section_id: str) -> str:
        btn = self._nav_buttons.get(section_id)
        if btn is None:
            return ""
        count = btn.badge_count()
        return f"{btn.text()} ({count})" if count > 0 else btn.text()
