"""Schematic live PyQt6 visual preview for Zen Browser userChrome.css, Compact Mode, and mods."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.css_catalog import validate_css_color
from core.models import CssSectionConfig
from core.zen_mods import ZenModsSummary
from ui.theme import THEME


@dataclass(frozen=True)
class PreviewState:
    """Combined visual and numeric inputs from userChrome.css, about:config, and Zen Mods."""

    css: CssSectionConfig
    use_single_toolbar: bool = False
    content_separation_px: int = 8
    mediacontrols_enabled: bool = True
    remote_svg_decoding: bool | None = None
    stylesheets_enabled: bool = True
    compact_enabled: bool = False
    compact_hide_toolbar: bool = False
    compact_hide_tabbar: bool = True
    compact_color_sidebar: bool = True
    compact_edge_h_px: int = 0
    compact_edge_v_px: int = 0
    scroll_min_line: int | None = None
    scroll_multiplier_y: int | None = None
    disk_cache_enabled: bool | None = None
    memory_cache_enabled: bool | None = None
    sessionstore_interval_ms: int | None = None
    process_count_web_isolated: int | None = None
    bfcache_pages: int | None = None
    max_history_entries: int | None = None
    zen_mods: ZenModsSummary | None = None


def _qcolor_from_css(value: str, fallback: str) -> QColor:
    safe = validate_css_color(value, fallback)
    if safe.lower().startswith("rgba(") or safe.lower().startswith("rgb("):
        inner = safe[safe.index("(") + 1 : -1]
        parts = [p.strip() for p in inner.split(",")]
        if len(parts) >= 3:
            try:
                r = max(0, min(255, int(parts[0])))
                g = max(0, min(255, int(parts[1])))
                b = max(0, min(255, int(parts[2])))
                a = 255
                if len(parts) == 4:
                    a = max(0, min(255, int(float(parts[3]) * 255)))
                return QColor(r, g, b, a)
            except ValueError:
                pass
    color = QColor(safe)
    return color if color.isValid() else QColor(fallback)


class _ZenMockupCanvas(QWidget):
    """QPainter schematic preview of Zen chrome responding live to PreviewState."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = PreviewState(css=CssSectionConfig())
        self._simulate_hover = True
        self._cached_icon_path = ""
        self._cached_icon_pixmap: QPixmap | None = None
        self.setMinimumSize(340, 180)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)

    def set_state(self, state: PreviewState) -> None:
        self._state = state
        icon_path = self._effective_menu_icon_path(state)
        self._refresh_icon_cache(icon_path)
        self.update()

    def set_simulate_hover(self, hovering: bool) -> None:
        self._simulate_hover = hovering
        self.update()

    @staticmethod
    def _effective_menu_icon_path(state: PreviewState) -> str:
        if state.css.dropdown_icon_enabled and state.css.dropdown_icon_path.strip():
            return state.css.dropdown_icon_path.strip()
        if state.zen_mods is not None and state.zen_mods.custom_menubutton_path:
            return state.zen_mods.custom_menubutton_path
        return ""

    def _refresh_icon_cache(self, raw_path: str) -> None:
        cleaned = raw_path.strip()
        if cleaned == self._cached_icon_path:
            return
        self._cached_icon_path = cleaned
        self._cached_icon_pixmap = None
        if not cleaned:
            return
        candidate = Path(cleaned).expanduser()
        if candidate.is_file() and not candidate.is_symlink():
            try:
                size_bytes = candidate.stat().st_size
            except OSError:
                return
            if 0 <= size_bytes <= 2 * 1024 * 1024:
                pm = QPixmap(str(candidate))
                if not pm.isNull():
                    self._cached_icon_pixmap = pm

    def paintEvent(self, a0: object) -> None:
        painter = QPainter(self)
        painter.setClipRect(self.rect())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        outer = QRectF(4, 4, w - 8, h - 8)
        painter.setBrush(QColor("#111114"))
        border_pen = QPen(
            QColor("#f76f53") if self._state.compact_enabled else QColor("#3a3a42"),
            1.2,
            Qt.PenStyle.DashLine if self._state.compact_enabled else Qt.PenStyle.SolidLine,
        )
        painter.setPen(border_pen)
        painter.drawRoundedRect(outer, 10, 10)

        css = self._state.css
        tb_color = (
            _qcolor_from_css(css.toolbar_color, "#FFFF00")
            if css.toolbar_color_enabled
            else QColor("#d0cec8")
        )
        gap = float(max(0, min(16, self._state.content_separation_px)))
        toolbar_collapsed = (
            self._state.compact_enabled
            and self._state.compact_hide_toolbar
            and not self._simulate_hover
            and not self._state.use_single_toolbar
        )
        sidebar_collapsed = (
            self._state.compact_enabled
            and self._state.compact_hide_tabbar
            and not self._simulate_hover
        )

        # Compact mode hover-edge margin ticks
        edge_pad = 0.0
        if self._state.compact_enabled and (
            self._state.compact_edge_h_px > 0 or self._state.compact_edge_v_px > 0
        ):
            edge_pad = 3.0
            painter.setPen(QColor("#b88d6a"))
            painter.setFont(QFont("Sans", 6))
            painter.drawText(
                QRectF(outer.left() + 8, outer.bottom() - 12, 140, 10),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"Compact edge H:{self._state.compact_edge_h_px}px V:{self._state.compact_edge_v_px}px",
            )

        inner_top = outer.top() + 2.0 + edge_pad
        inner_bottom = outer.bottom() - (13.0 if edge_pad else 6.0)

        if not self._state.use_single_toolbar:
            bar_h = 14.0 if toolbar_collapsed else 40.0
            bar_rect = QRectF(
                outer.left() + 2.0 + edge_pad,
                inner_top,
                outer.width() - 4.0 - edge_pad * 2,
                bar_h,
            )
            if toolbar_collapsed:
                self._draw_collapsed_strip(painter, bar_rect, "Top toolbar auto-hidden (hover)")
            else:
                self._draw_top_toolbar(painter, bar_rect, tb_color, css)
            body_top = bar_rect.bottom()
        else:
            self._draw_window_controls(
                painter,
                outer.right() - 62.0,
                inner_top + 6.0 + float(css.window_controls_offset_px),
            )
            body_top = inner_top + 4.0

        sidebar_w = 20.0 if sidebar_collapsed else max(136.0, min(182.0, w * 0.35))
        sidebar_rect = QRectF(
            outer.left() + 6.0 + edge_pad,
            body_top + 4.0,
            sidebar_w,
            inner_bottom - body_top - 4.0,
        )
        content_rect = QRectF(
            sidebar_rect.right() + gap + 4.0,
            body_top + gap + 4.0,
            outer.right() - sidebar_rect.right() - gap - 10.0 - edge_pad,
            inner_bottom - body_top - gap - 4.0,
        )

        if sidebar_collapsed:
            self._draw_collapsed_strip(painter, sidebar_rect, "Tabs")
        else:
            self._draw_sidebar(painter, sidebar_rect, tb_color, css)
        self._draw_content_area(painter, content_rect, css, tb_color)
        painter.end()

    def _draw_collapsed_strip(self, painter: QPainter, rect: QRectF, label: str) -> None:
        painter.setBrush(QColor("#1a1a20"))
        painter.setPen(QPen(QColor("#6e5745"), 1, Qt.PenStyle.DashLine))
        painter.drawRoundedRect(rect, 5, 5)
        if rect.width() > 60:
            painter.setPen(QColor("#9a9791"))
            painter.setFont(QFont("Sans", 6))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    def _draw_top_toolbar(
        self, painter: QPainter, rect: QRectF, icon_color: QColor, css: CssSectionConfig
    ) -> None:
        painter.setBrush(QColor("#1c1c21"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 9, 9)
        painter.setPen(QPen(QColor("#2c2c34"), 1))
        painter.drawLine(
            QPointF(rect.left() + 4, rect.bottom()), QPointF(rect.right() - 4, rect.bottom())
        )

        offset_y = float(max(-12, min(16, css.toolbar_offset_px)))
        cy = rect.center().y() + offset_y

        painter.setPen(QPen(icon_color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        bx = rect.left() + 18
        painter.drawLine(QPointF(bx + 6, cy), QPointF(bx - 4, cy))
        painter.drawLine(QPointF(bx - 4, cy), QPointF(bx, cy - 4))
        painter.drawLine(QPointF(bx - 4, cy), QPointF(bx, cy + 4))

        fx = bx + 20
        painter.drawLine(QPointF(fx - 4, cy), QPointF(fx + 6, cy))
        painter.drawLine(QPointF(fx + 6, cy), QPointF(fx + 2, cy - 4))
        painter.drawLine(QPointF(fx + 6, cy), QPointF(fx + 2, cy + 4))

        rx = fx + 22
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(rx - 5, cy - 5, 10, 10), 40 * 16, 290 * 16)

        url_left = rx + 18
        url_right = rect.right() - 112
        if url_right > url_left + 40:
            url_rect = QRectF(url_left, cy - 11, url_right - url_left, 22)
            painter.setBrush(QColor("#111114"))
            painter.setPen(QPen(QColor("#35353e"), 1))
            painter.drawRoundedRect(url_rect, 6, 6)
            painter.setPen(QColor("#8e8c87"))
            painter.setFont(QFont("Sans", 8))
            painter.drawText(
                url_rect.adjusted(8, 0, -8, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                "zen-browser.app",
            )

        menu_x = rect.right() - 96
        if self._cached_icon_pixmap is not None:
            scaled = self._cached_icon_pixmap.scaled(
                16,
                16,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawPixmap(int(menu_x - 8), int(cy - 8), scaled)
        else:
            painter.setPen(QPen(icon_color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for dy in (-4.0, 0.0, 4.0):
                painter.drawLine(QPointF(menu_x - 6, cy + dy), QPointF(menu_x + 6, cy + dy))

        win_y = rect.center().y() + float(max(-12, min(16, css.window_controls_offset_px)))
        self._draw_window_controls(painter, rect.right() - 62.0, win_y - 4.0)

    def _draw_window_controls(self, painter: QPainter, x: float, y: float) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        for idx, color in enumerate(("#d9b95b", "#64b678", "#d96b6b")):
            painter.setBrush(QColor(color))
            painter.drawEllipse(QRectF(x + idx * 17.0, y, 9.0, 9.0))

    def _draw_sidebar(
        self, painter: QPainter, rect: QRectF, icon_color: QColor, css: CssSectionConfig
    ) -> None:
        mods = self._state.zen_mods
        sidebar_bg = (
            QColor("#2b2020")
            if self._state.compact_enabled and self._state.compact_color_sidebar
            else QColor("#18181d")
        )
        painter.setBrush(sidebar_bg)
        painter.setPen(QPen(QColor("#2c2c34"), 1))
        painter.drawRoundedRect(rect, 8, 8)

        y = rect.top() + 8.0
        if self._state.use_single_toolbar:
            url_rect = QRectF(rect.left() + 8, y, rect.width() - 16, 22)
            painter.setBrush(QColor("#111114"))
            painter.setPen(QPen(QColor("#35353e"), 1))
            painter.drawRoundedRect(url_rect, 5, 5)
            painter.setPen(QColor("#8e8c87"))
            painter.setFont(QFont("Sans", 7))
            painter.drawText(
                url_rect.adjusted(6, 0, -4, 0), Qt.AlignmentFlag.AlignVCenter, "URL (single)"
            )
            y = url_rect.bottom() + 8.0

        if css.tabs_top_offset_enabled:
            y += min(rect.height() * 0.30, rect.height() * (css.tabs_top_offset_vh / 100.0))

        ess_base = (
            float(max(12, min(32, css.essentials_icon_size_px)))
            if css.essentials_icon_enabled
            else 16.0
        )
        tile_w = (rect.width() - 24.0) / 3.0
        tile_h = max(24.0, min(36.0, ess_base + 8.0))
        for idx in range(1, 4):
            tile = QRectF(rect.left() + 8.0 + (idx - 1) * (tile_w + 4.0), y, tile_w, tile_h)
            painter.setBrush(QColor("#26262e"))
            painter.setPen(QPen(QColor("#353540"), 1))
            painter.drawRoundedRect(tile, 6, 6)
            is_target = css.essentials_icon_enabled and (
                css.essentials_icon_index is None or css.essentials_icon_index == idx
            )
            sq = ess_base * 0.65 if is_target else 10.0
            sq = max(6.0, min(tile_h - 6.0, sq))
            painter.setBrush(icon_color if is_target else QColor("#6e6c67"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(
                QRectF(tile.center().x() - sq / 2, tile.center().y() - sq / 2, sq, sq), 3, 3
            )
        y += tile_h + 8.0

        if not css.hide_workspace_indicator:
            painter.setPen(QColor("#b8b5ae"))
            painter.setFont(QFont("Sans", 8, QFont.Weight.DemiBold))
            painter.drawText(
                QRectF(rect.left() + 10, y, rect.width() - 20, 16),
                Qt.AlignmentFlag.AlignVCenter,
                "Space: Main",
            )
            y += 18.0

        # Ensure sidebar tabs stay cleanly above the bottom media/library bar on shorter panes.
        fav_px = float(max(12, min(34, css.favicon_size_px))) if css.favicon_size_enabled else 16.0
        fav_draw = max(9.0, min(22.0, fav_px * 0.65))
        row_h = max(18.0, fav_draw + 6.0)
        hide_close_x = mods is not None and mods.remove_tab_x
        bottom_reserve = (
            58.0
            if (self._state.mediacontrols_enabled and not css.hide_sidebar_media_player)
            else 30.0
        )
        for idx, label in enumerate(("Docs", "Inbox (sleep)", "Notes")):
            if y + row_h > rect.bottom() - bottom_reserve:
                break
            tab_rect = QRectF(rect.left() + 8, y, rect.width() - 16, row_h)
            painter.setBrush(QColor("#2c2c36") if idx == 0 else QColor("#202028"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(tab_rect, 6, 6)

            fav_rect = QRectF(
                tab_rect.left() + 6, tab_rect.center().y() - fav_draw / 2, fav_draw, fav_draw
            )
            painter.setBrush(QColor("#f76f53") if idx == 0 else QColor("#5d87d6"))
            painter.drawRoundedRect(fav_rect, 3, 3)

            if idx == 1 and not css.hide_sleeping_tab_icon:
                painter.setBrush(QColor("#9a9791"))
                painter.drawEllipse(QRectF(fav_rect.right() - 5, fav_rect.top() - 2, 7, 7))

            painter.setPen(QColor("#e8e6e1") if idx == 0 else QColor("#a5a39e"))
            painter.setFont(QFont("Sans", 8))
            painter.drawText(
                QRectF(
                    fav_rect.right() + 7,
                    tab_rect.top(),
                    tab_rect.right() - fav_rect.right() - 22,
                    row_h,
                ),
                Qt.AlignmentFlag.AlignVCenter,
                label,
            )
            if idx == 0 and not hide_close_x:
                painter.setPen(QColor("#9a9791"))
                painter.drawText(
                    QRectF(tab_rect.right() - 16, tab_rect.top(), 12, row_h),
                    Qt.AlignmentFlag.AlignCenter,
                    "x",
                )
            y += row_h + 4.0

        if not css.hide_new_tab_button and y + 20 < rect.bottom() - 54.0:
            painter.setPen(QColor("#9a9791"))
            painter.setFont(QFont("Sans", 8))
            painter.drawText(
                QRectF(rect.left() + 14, y, rect.width() - 24, 18),
                Qt.AlignmentFlag.AlignVCenter,
                "+  New Tab",
            )

        bottom_y = rect.bottom() - 26.0
        if self._state.mediacontrols_enabled and not css.hide_sidebar_media_player:
            media_rect = QRectF(rect.left() + 8, bottom_y - 30.0, rect.width() - 16, 24.0)
            painter.setBrush(QColor("#24242d"))
            painter.setPen(QPen(QColor("#383844"), 1))
            painter.drawRoundedRect(media_rect, 6, 6)
            painter.setPen(QColor("#b8b5ae"))
            painter.setFont(QFont("Sans", 7))
            painter.drawText(
                media_rect.adjusted(8, 0, -6, 0),
                Qt.AlignmentFlag.AlignVCenter,
                "Media controls",
            )

        if not css.hide_workspace_switcher:
            dot_count = 1 if (mods is not None and mods.hide_inactive_workspaces) else 3
            painter.setBrush(QColor("#6e6c67"))
            painter.setPen(Qt.PenStyle.NoPen)
            for dot in range(dot_count):
                painter.drawEllipse(QRectF(rect.left() + 12 + dot * 11, bottom_y + 4, 6, 6))

        lib_rect = QRectF(rect.right() - 28, bottom_y, 18, 16)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(icon_color, 1.4))
        painter.drawRoundedRect(lib_rect, 3, 3)
        if not css.hide_library_download_list:
            popup = QRectF(rect.right() - 62, bottom_y - 17, 52, 14)
            painter.setBrush(QColor("#2d2d38"))
            painter.setPen(QPen(QColor("#525263"), 1))
            painter.drawRoundedRect(popup, 4, 4)
            painter.setPen(QColor("#c8c6c1"))
            painter.setFont(QFont("Sans", 6))
            painter.drawText(popup, Qt.AlignmentFlag.AlignCenter, "Downloads")

    def _draw_content_area(
        self, painter: QPainter, rect: QRectF, css: CssSectionConfig, icon_color: QColor
    ) -> None:
        if rect.width() < 20 or rect.height() < 20:
            return
        painter.setBrush(QColor("#1e1e24"))
        painter.setPen(
            QPen(
                QColor("#3c3c48") if self._state.content_separation_px > 0 else QColor("#1e1e24"),
                1,
            )
        )
        painter.drawRoundedRect(rect, 8, 8)

        painter.setPen(QColor("#6e6c67"))
        painter.setFont(QFont("Sans", 8))
        if not css.library_panel_enabled:
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Web Content Area")
        else:
            self._draw_library_overlay(painter, rect, css, icon_color)

        if self._state.zen_mods is not None and not self._state.zen_mods.disable_status_bar:
            sb = QRectF(rect.left() + 8, rect.bottom() - 18, min(110.0, rect.width() - 16), 14)
            painter.setBrush(QColor("#25252f"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(sb, 4, 4)
            painter.setPen(QColor("#8f8d88"))
            painter.setFont(QFont("Sans", 6))
            painter.drawText(sb.adjusted(5, 0, -4, 0), Qt.AlignmentFlag.AlignVCenter, "Status bar")

    def _draw_library_overlay(
        self, painter: QPainter, rect: QRectF, css: CssSectionConfig, icon_color: QColor
    ) -> None:
        panel_w = min(rect.width() - 24, 240.0)
        panel_h = min(rect.height() - 24, 175.0)
        panel = QRectF(rect.left() + 12, rect.top() + 12, panel_w, panel_h)
        painter.setBrush(QColor("#17171c"))
        painter.setPen(QPen(QColor("#434352"), 1))
        painter.drawRoundedRect(panel, 8, 8)

        y = panel.top() + 6.0
        if not css.library_hide_header:
            painter.setPen(QColor("#d0cec8"))
            painter.setFont(QFont("Sans", 8, QFont.Weight.DemiBold))
            painter.drawText(
                QRectF(panel.left() + 10, y, panel.width() - 20, 16),
                Qt.AlignmentFlag.AlignVCenter,
                "Library",
            )
            y += 18.0

        bar = QRectF(panel.left() + 8, y, panel.width() - 16, 30.0)
        painter.setPen(QPen(QColor("#2f2f3b"), 1))
        painter.drawLine(QPointF(bar.left(), bar.bottom()), QPointF(bar.right(), bar.bottom()))

        close_x = bar.left() + 4 if css.library_close_side == "left" else bar.right() - 22
        close_rect = QRectF(close_x, bar.center().y() - 9, 18, 18)
        painter.setBrush(QColor("#2a2a33"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(close_rect, 5, 5)
        painter.setPen(QPen(icon_color, 1.4))
        painter.drawText(close_rect, Qt.AlignmentFlag.AlignCenter, "x")

        if not css.library_hide_donate:
            dx = (
                close_rect.right() + 4
                if css.library_close_side == "left"
                else close_rect.left() - 20
            )
            d_rect = QRectF(dx, bar.center().y() - 8, 16, 16)
            painter.setPen(QColor("#e87b89"))
            painter.setFont(QFont("Sans", 7))
            painter.drawText(d_rect, Qt.AlignmentFlag.AlignCenter, "H")

        tab_names = (
            ("DL", "Hist")
            if css.library_tabs_filter == "downloads_history"
            else ("DL", "Hist", "BM", "Note")
        )
        fill = _qcolor_from_css(css.library_icon_fill, "rgba(255, 255, 255, 0.1)")
        stroke = _qcolor_from_css(css.library_icon_stroke, "rgba(255, 255, 255, 0.6)")
        sprite = max(10.0, min(18.0, float(css.library_sprite_size_px) * 0.72))
        chip_w = 24.0 if css.library_hide_tab_labels else 40.0
        total_w = len(tab_names) * chip_w + max(0, len(tab_names) - 1) * 4.0
        start_x = bar.center().x() - total_w / 2.0
        for idx, tname in enumerate(tab_names):
            tx = start_x + idx * (chip_w + 4.0)
            ix = tx + (chip_w - sprite) / 2.0 if css.library_hide_tab_labels else tx + 2
            icon_rect = QRectF(ix, bar.center().y() - sprite / 2.0, sprite, sprite)
            painter.setBrush(fill)
            painter.setPen(QPen(stroke, 1.2))
            painter.drawRoundedRect(icon_rect, 3, 3)
            if not css.library_hide_tab_labels:
                painter.setPen(QColor("#b8b5ae"))
                painter.setFont(QFont("Sans", 6))
                painter.drawText(
                    QRectF(icon_rect.right() + 2, bar.top(), chip_w - sprite - 2, bar.height()),
                    Qt.AlignmentFlag.AlignVCenter,
                    tname,
                )

        body_rect = QRectF(
            panel.left() + 10,
            bar.bottom() + 8,
            panel.width() - 20,
            panel.bottom() - bar.bottom() - 14,
        )
        painter.setPen(QColor("#807e79"))
        painter.setFont(QFont("Sans", 8))
        painter.drawText(body_rect, Qt.AlignmentFlag.AlignCenter, "Library Content")


class VisualPreviewWidget(QWidget):
    """Reusable preview panel with schematic mockup, hover simulator, and active settings snapshot."""

    def __init__(self, *, show_popout: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = PreviewState(css=CssSectionConfig())
        self.popout_btn: QPushButton | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        scroll_inner = QFrame()
        scroll_inner.setObjectName("Card")
        card_layout = QVBoxLayout(scroll_inner)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(6)

        hdr = QHBoxLayout()
        title = QLabel("Live Visual Preview")
        title.setStyleSheet("font-size: 15px; font-weight: 600;")
        hdr.addWidget(title)
        hdr.addStretch(1)
        self._hover_btn = QPushButton("Simulate Hover")
        self._hover_btn.setCheckable(True)
        self._hover_btn.setChecked(True)
        self._hover_btn.toggled.connect(self._on_hover_toggled)
        hdr.addWidget(self._hover_btn)
        if show_popout:
            self.popout_btn = QPushButton("Pop Out")
            hdr.addWidget(self.popout_btn)
        card_layout.addLayout(hdr)

        note = QLabel(
            "Schematic Qt preview (approximate; arbitrary Zen Mod CSS is not executed by Gecko). Nothing saves until Preview & Apply Changes."
        )
        note.setWordWrap(True)
        note.setObjectName("MutedLabel")
        card_layout.addWidget(note)

        self._canvas = _ZenMockupCanvas()
        card_layout.addWidget(self._canvas, stretch=1)

        snap_box = QFrame()
        snap_box.setStyleSheet(
            f"background-color: {THEME['surface_deep']}; border: 1px solid {THEME['border']}; border-radius: 6px;"
        )
        snap_layout = QVBoxLayout(snap_box)
        snap_layout.setContentsMargins(8, 6, 8, 6)
        snap_layout.setSpacing(3)
        self._layout_snapshot = self._make_snapshot_label()
        self._engine_snapshot = self._make_snapshot_label()
        self._mods_snapshot = self._make_snapshot_label()
        snap_layout.addWidget(self._layout_snapshot)
        snap_layout.addWidget(self._engine_snapshot)
        snap_layout.addWidget(self._mods_snapshot)
        card_layout.addWidget(snap_box, stretch=0)

        layout.addWidget(scroll_inner, stretch=1)
        self._update_summary()

    @staticmethod
    def _make_snapshot_label() -> QLabel:
        lbl = QLabel()
        lbl.setTextFormat(Qt.TextFormat.PlainText)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            f"color: {THEME['text_muted']}; font-family: monospace; font-size: 11px; border: none;"
        )
        return lbl

    def _on_hover_toggled(self, hovering: bool) -> None:
        self._canvas.set_simulate_hover(hovering)

    def set_state(self, state: PreviewState) -> None:
        """Update the preview mockup and active settings snapshot immediately."""
        self._state = state
        self._canvas.set_state(state)
        self._update_summary()

    def _update_summary(self) -> None:
        s = self._state
        css = s.css
        compact = (
            f"on (hideBar={s.compact_hide_toolbar}, hideTabs={s.compact_hide_tabbar}, "
            f"tint={s.compact_color_sidebar}, edge={s.compact_edge_h_px}/{s.compact_edge_v_px}px)"
            if s.compact_enabled
            else "off"
        )
        self._layout_snapshot.setText(
            f"Layout: {'single' if s.use_single_toolbar else 'multi'}-toolbar | "
            f"gap {s.content_separation_px}px | "
            f"favicon {css.favicon_size_px if css.favicon_size_enabled else 'def'}px | "
            f"offset {css.toolbar_offset_px if css.toolbar_offset_enabled else 'def'}px | "
            f"CSS {'on' if s.stylesheets_enabled else 'OFF'} | Compact: {compact}"
        )

        svg_txt = (
            "sharp"
            if s.remote_svg_decoding is False
            else "remote"
            if s.remote_svg_decoding is True
            else "default"
        )
        cache_txt = (
            f"disk={'on' if s.disk_cache_enabled else 'off' if s.disk_cache_enabled is False else 'def'}, "
            f"mem={'on' if s.memory_cache_enabled else 'off' if s.memory_cache_enabled is False else 'def'}"
        )
        self._engine_snapshot.setText(
            f"Engine: scroll min={s.scroll_min_line if s.scroll_min_line is not None else 'def'} "
            f"mult={s.scroll_multiplier_y if s.scroll_multiplier_y is not None else 'def'}% | "
            f"SVG={svg_txt} | {cache_txt} | "
            f"procs={s.process_count_web_isolated if s.process_count_web_isolated is not None else 'def'} | "
            f"bfcache={s.bfcache_pages if s.bfcache_pages is not None else 'def'} | "
            f"hist={s.max_history_entries if s.max_history_entries is not None else 'def'} | "
            f"save={s.sessionstore_interval_ms if s.sessionstore_interval_ms is not None else 'def'}ms"
        )

        if s.zen_mods and s.zen_mods.enabled_mods:
            mods = s.zen_mods
            names = ", ".join(mods.enabled_mods[:8])
            extra = f" (+{len(mods.enabled_mods) - 8} more)" if len(mods.enabled_mods) > 8 else ""
            icon_note = " | custom menu icon loaded" if mods.custom_menubutton_path else ""
            size_kb = mods.css_size_bytes // 1024
            self._mods_snapshot.setText(
                f"Zen Mods ({len(mods.enabled_mods)} enabled, {size_kb} KB zen-themes.css{icon_note}): {names}{extra}"
            )
        else:
            self._mods_snapshot.setText("Zen Mods: none detected")


class VisualPreviewDialog(QDialog):
    """Non-modal pop-out window mirroring the live VisualPreviewWidget."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Visual Preview - Zen Config GUI")
        self.resize(620, 540)
        self.setStyleSheet(f"background-color: {THEME['bg']};")
        layout = QVBoxLayout(self)
        self._preview = VisualPreviewWidget(show_popout=False)
        layout.addWidget(self._preview, stretch=1)

    def set_state(self, state: PreviewState) -> None:
        self._preview.set_state(state)
