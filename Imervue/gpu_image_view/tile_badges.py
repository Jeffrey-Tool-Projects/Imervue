"""Per-tile badges painted over the thumbnail wall.

Colour-label strip, favourite heart, bookmark star, star rating, RAW+JPEG
stack count, modified-date chip, and the video play disc (also used on the
single-image view). Each function paints with the given ``QPainter`` in widget
coordinates and draws nothing when its condition does not hold.
"""
from __future__ import annotations

import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPolygonF

from Imervue.image.file_times import local_date
from Imervue.system.ui_scale import scaled_px

_VIDEO_BADGE_DISC_RGBA = (0, 0, 0, 150)
_VIDEO_BADGE_TRI_RGBA = (255, 255, 255, 235)


def paint_play_badge(painter, badge) -> None:
    """Draw a translucent disc + white play triangle for a video badge."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(*_VIDEO_BADGE_DISC_RGBA))
    painter.drawEllipse(QPointF(badge.cx, badge.cy), badge.radius, badge.radius)
    painter.setBrush(QColor(*_VIDEO_BADGE_TRI_RGBA))
    painter.drawPolygon(QPolygonF([QPointF(vx, vy) for vx, vy in badge.triangle]))


def paint_color_strip(painter, x0, y0, y1, color_name) -> None:
    """Left-edge colour-label strip with the label's initial, so it reads without colour.

    Red and green looked alike to colour-blind users with the strip alone.
    Skipped when no label is set.
    """
    from Imervue.user_settings.color_labels import COLOR_RGB
    if not color_name or color_name not in COLOR_RGB:
        return
    r, g, b = COLOR_RGB[color_name]
    width = scaled_px(6)
    painter.fillRect(int(x0), int(y0), width, int(y1 - y0), QColor(r, g, b, 230))
    size = scaled_px(16)
    cy = int((y0 + y1) / 2)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(r, g, b, 240))
    painter.drawEllipse(int(x0), cy - size // 2, size, size)
    painter.setPen(QColor(0, 0, 0) if sum((r, g, b)) > 450 else QColor(255, 255, 255))
    painter.drawText(int(x0), cy - size // 2, size, size, Qt.AlignmentFlag.AlignCenter,
                     color_label_initial(color_name))


def color_label_initial(color_name: str) -> str:
    """The one-letter mark drawn on a colour label (R, Y, G, B, P)."""
    return color_name[:1].upper()


def paint_cull_badge(painter, x0, y0, x1, y1, state: str | None) -> None:
    """Pick ✓ / reject ✕ badge at the top centre; a rejected tile is also dimmed.

    Pressing P or Shift+X used to change nothing on the wall, so the user had
    to filter to see which photos were picked or rejected.
    """
    if state not in ("pick", "reject"):
        return
    if state == "reject":
        painter.fillRect(int(x0), int(y0), int(x1 - x0), int(y1 - y0), QColor(0, 0, 0, 120))
    size = scaled_px(18)
    x = int((x0 + x1) / 2 - size / 2)
    y = int(y0 + scaled_px(4))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(40, 150, 70, 225) if state == "pick" else QColor(190, 40, 40, 225))
    painter.drawRoundedRect(x, y, size, size, 4, 4)
    painter.setPen(QColor(255, 255, 255))
    painter.drawText(x, y, size, size, Qt.AlignmentFlag.AlignCenter,
                     "✓" if state == "pick" else "✕")


def paint_favorite_badge(painter, x0, y0, is_fav: bool,
                          color_name) -> None:
    if not is_fav:
        return
    offset = 10 if color_name else 4
    painter.fillRect(int(x0 + offset), int(y0 + 4), 18, 18, QColor(0, 0, 0, 140))
    painter.setPen(QColor(255, 90, 120))
    painter.drawText(int(x0 + offset + 2), int(y0 + 18), "♥")


def paint_bookmark_badge(painter, y0, x1, path: str) -> None:
    from Imervue.user_settings.bookmark import is_bookmarked
    if not is_bookmarked(path):
        return
    painter.fillRect(int(x1 - 22), int(y0 + 4), 18, 18, QColor(0, 0, 0, 140))
    painter.setPen(QColor(255, 210, 80))
    painter.drawText(int(x1 - 20), int(y0 + 18), "★")


def paint_rating_badge(painter, x0, y1, rating: int) -> None:
    if not rating or rating <= 0:
        return
    badge_text = "★" * int(rating)
    fm = painter.fontMetrics()
    tw = fm.horizontalAdvance(badge_text)
    painter.fillRect(int(x0 + 4), int(y1 - 20), tw + 8, 18, QColor(0, 0, 0, 140))
    painter.setPen(QColor(255, 210, 80))
    painter.drawText(int(x0 + 8), int(y1 - 6), badge_text)


def paint_stack_badge(painter, x1, y1, count: int) -> None:
    if count <= 1:
        return
    text = f"x{count}"
    fm = painter.fontMetrics()
    tw = fm.horizontalAdvance(text)
    painter.fillRect(int(x1 - tw - 14), int(y1 - 20), tw + 10, 18, QColor(20, 80, 110, 190))
    painter.setPen(QColor(230, 250, 255))
    painter.drawText(int(x1 - tw - 9), int(y1 - 6), text)


def mtime_date_label(path: str) -> str:
    try:
        modified = local_date(os.path.getmtime(path))
    except OSError:
        return ""
    return modified.strftime("%Y-%m-%d") if modified else ""


def paint_date_chip(painter, x0, y0, text: str) -> None:
    fm = painter.fontMetrics()
    tw = fm.horizontalAdvance(text)
    x = int(x0 + 4)
    y = int(y0 + 4)
    painter.fillRect(x, y, tw + 12, 18, QColor(0, 0, 0, 165))
    painter.setPen(QColor(210, 230, 255))
    painter.drawText(x + 6, y + 13, text)
