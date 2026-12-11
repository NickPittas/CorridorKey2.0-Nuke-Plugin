"""
Interactive Wipe Viewer widget with split-screen comparison, pan/zoom, and checkerboard.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets


class WipeViewer(QtWidgets.QWidget):
    """
    High-performance 2D image comparison viewer with interactive Wipe slider,
    Side-by-Side mode, and smooth Pan/Zoom.
    """

    wipe_changed = QtCore.Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)

        self.pixmap_a: Optional[QtGui.QPixmap] = None  # Source (Before)
        self.pixmap_b: Optional[QtGui.QPixmap] = None  # Result (After)

        # Viewer transform state
        self.scale = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.last_mouse_pos = QtCore.QPoint()
        self.is_panning = False

        # Wipe state
        self.wipe_pos = 0.5  # 0.0 (all B) to 1.0 (all A)
        self.is_dragging_wipe = False
        self.wipe_mode = "Wipe"  # "Wipe", "Side-by-Side", "A Only", "B Only"
        self.layer_b_name = "RESULT (B)"

        # Checkerboard background pattern
        self.checker_brush = self._create_checker_brush()

        self.setMinimumSize(480, 320)

    def _create_checker_brush(self) -> QtGui.QBrush:
        """Create standard VFX dark transparency checkerboard pattern."""
        tile_size = 16
        img = QtGui.QImage(tile_size * 2, tile_size * 2, QtGui.QImage.Format_RGB32)
        c1 = QtGui.QColor(32, 32, 32)
        c2 = QtGui.QColor(48, 48, 48)

        painter = QtGui.QPainter(img)
        painter.fillRect(0, 0, tile_size, tile_size, c1)
        painter.fillRect(tile_size, 0, tile_size, tile_size, c2)
        painter.fillRect(0, tile_size, tile_size, tile_size, c2)
        painter.fillRect(tile_size, tile_size, tile_size, tile_size, c1)
        painter.end()
        return QtGui.QBrush(img)

    def set_images(self, path_a: Optional[str | Path], path_b: Optional[str | Path]):
        """Load and set display pixmaps for A (Source) and B (Result)."""
        if path_a and Path(path_a).exists():
            self.pixmap_a = QtGui.QPixmap(str(path_a))
        else:
            self.pixmap_a = None

        if path_b and Path(path_b).exists():
            self.pixmap_b = QtGui.QPixmap(str(path_b))
        else:
            self.pixmap_b = None

        self.update()

    def set_layer_b_name(self, name: str):
        self.layer_b_name = name
        self.update()

    def set_wipe_mode(self, mode: str):
        self.wipe_mode = mode
        self.update()

    def set_wipe_pos(self, pos: float):
        self.wipe_pos = max(0.0, min(1.0, float(pos)))
        self.wipe_changed.emit(self.wipe_pos)
        self.update()

    def fit_to_view(self):
        """Reset pan and zoom to fit image within the widget viewport."""
        ref_pix = self.pixmap_a or self.pixmap_b
        if not ref_pix or ref_pix.isNull():
            self.scale = 1.0
            self.pan_x = 0.0
            self.pan_y = 0.0
            self.update()
            return

        w_ratio = (self.width() - 40) / max(1, ref_pix.width())
        h_ratio = (self.height() - 40) / max(1, ref_pix.height())
        self.scale = max(0.05, min(w_ratio, h_ratio, 1.0))

        img_w = ref_pix.width() * self.scale
        img_h = ref_pix.height() * self.scale
        self.pan_x = (self.width() - img_w) / 2.0
        self.pan_y = (self.height() - img_h) / 2.0
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # If freshly loaded or first paint, fit
        if self.scale == 1.0 and (self.pixmap_a or self.pixmap_b):
            self.fit_to_view()

    def mousePressEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.MiddleButton or (
            event.button() == QtCore.Qt.LeftButton and (event.modifiers() & QtCore.Qt.AltModifier)
        ):
            self.is_panning = True
            self.last_mouse_pos = event.pos()
            self.setCursor(QtCore.Qt.ClosedHandCursor)
            event.accept()
            return

        if event.button() == QtCore.Qt.LeftButton and self.wipe_mode == "Wipe":
            ref_pix = self.pixmap_a or self.pixmap_b
            if ref_pix and not ref_pix.isNull():
                img_w = ref_pix.width() * self.scale
                split_x = self.pan_x + (img_w * self.wipe_pos)
                if abs(event.pos().x() - split_x) <= 24:
                    self.is_dragging_wipe = True
                    self.setCursor(QtCore.Qt.SplitHCursor)
                    event.accept()
                    return
                # Clicking anywhere in image changes wipe position
                if self.pan_x <= event.pos().x() <= self.pan_x + img_w:
                    new_pos = (event.pos().x() - self.pan_x) / img_w
                    self.set_wipe_pos(new_pos)
                    self.is_dragging_wipe = True
                    self.setCursor(QtCore.Qt.SplitHCursor)
                    event.accept()
                    return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent):
        if self.is_panning:
            delta = event.pos() - self.last_mouse_pos
            self.pan_x += delta.x()
            self.pan_y += delta.y()
            self.last_mouse_pos = event.pos()
            self.update()
            event.accept()
            return

        if self.is_dragging_wipe and self.wipe_mode == "Wipe":
            ref_pix = self.pixmap_a or self.pixmap_b
            if ref_pix and not ref_pix.isNull():
                img_w = ref_pix.width() * self.scale
                new_pos = (event.pos().x() - self.pan_x) / max(1.0, img_w)
                self.set_wipe_pos(new_pos)
                event.accept()
                return

        # Cursor styling near wipe line
        if self.wipe_mode == "Wipe":
            ref_pix = self.pixmap_a or self.pixmap_b
            if ref_pix and not ref_pix.isNull():
                img_w = ref_pix.width() * self.scale
                split_x = self.pan_x + (img_w * self.wipe_pos)
                if abs(event.pos().x() - split_x) <= 8:
                    self.setCursor(QtCore.Qt.SplitHCursor)
                else:
                    self.setCursor(QtCore.Qt.ArrowCursor)

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent):
        if event.button() in (QtCore.Qt.MiddleButton, QtCore.Qt.LeftButton):
            self.is_panning = False
            self.is_dragging_wipe = False
            self.setCursor(QtCore.Qt.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event: QtGui.QWheelEvent):
        # Zoom centered at cursor
        delta = event.angleDelta().y()
        factor = 1.15 if delta > 0 else 1.0 / 1.15

        old_scale = self.scale
        new_scale = max(0.05, min(10.0, self.scale * factor))

        # Adjust pan so point under cursor remains invariant
        mouse_x = event.position().x()
        mouse_y = event.position().y()
        self.pan_x = mouse_x - (mouse_x - self.pan_x) * (new_scale / old_scale)
        self.pan_y = mouse_y - (mouse_y - self.pan_y) * (new_scale / old_scale)
        self.scale = new_scale

        self.update()
        event.accept()

    def paintEvent(self, event: QtGui.QPaintEvent):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, False)
        painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)

        # Fill background
        painter.fillRect(self.rect(), QtGui.QColor(22, 22, 22))

        ref_pix = self.pixmap_a or self.pixmap_b
        if not ref_pix or ref_pix.isNull():
            painter.setPen(QtGui.QColor(100, 100, 100))
            painter.drawText(
                self.rect(),
                QtCore.Qt.AlignCenter,
                "No frames loaded\nPress 'Test Current Frame' or 'Render Full Sequence' to preview result.",
            )
            return

        img_w = ref_pix.width() * self.scale
        img_h = ref_pix.height() * self.scale
        img_rect = QtCore.QRectF(self.pan_x, self.pan_y, img_w, img_h)

        # Draw checkerboard under image
        painter.fillRect(img_rect, self.checker_brush)

        if self.wipe_mode == "A Only" or (self.pixmap_a and not self.pixmap_b):
            if self.pixmap_a:
                painter.drawPixmap(img_rect.toRect(), self.pixmap_a)

        elif self.wipe_mode == "B Only" or (self.pixmap_b and not self.pixmap_a):
            if self.pixmap_b:
                painter.drawPixmap(img_rect.toRect(), self.pixmap_b)

        elif self.wipe_mode == "Side-by-Side" and self.pixmap_a and self.pixmap_b:
            # Half-width for A and B side-by-side
            half_w = img_w / 2.0
            rect_a = QtCore.QRectF(self.pan_x, self.pan_y, half_w, img_h)
            rect_b = QtCore.QRectF(self.pan_x + half_w, self.pan_y, half_w, img_h)
            painter.drawPixmap(rect_a.toRect(), self.pixmap_a)
            painter.drawPixmap(rect_b.toRect(), self.pixmap_b)

            painter.setPen(QtGui.QPen(QtGui.QColor(0, 120, 215), 2))
            painter.drawLine(QtCore.QPointF(self.pan_x + half_w, self.pan_y),
                             QtCore.QPointF(self.pan_x + half_w, self.pan_y + img_h))

        elif self.wipe_mode == "Wipe" and self.pixmap_a and self.pixmap_b:
            # 1. Draw B (Result) on the entire rect
            painter.drawPixmap(img_rect.toRect(), self.pixmap_b)

            # 2. Draw A (Source) clipped to the left of the split line
            split_x = self.pan_x + (img_w * self.wipe_pos)
            clip_w = max(0.0, split_x - self.pan_x)
            clip_rect = QtCore.QRectF(self.pan_x, self.pan_y, clip_w, img_h)

            painter.save()
            painter.setClipRect(clip_rect)
            painter.drawPixmap(img_rect.toRect(), self.pixmap_a)
            painter.restore()

            # 3. Draw vertical Wipe line and handle
            painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 220), 2))
            painter.drawLine(QtCore.QPointF(split_x, self.pan_y),
                             QtCore.QPointF(split_x, self.pan_y + img_h))

            # Handle at center of wipe line
            cy = self.pan_y + img_h / 2.0
            handle_rect = QtCore.QRectF(split_x - 12, cy - 20, 24, 40)
            painter.setBrush(QtGui.QColor(0, 120, 215, 230))
            painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255), 1.5))
            painter.drawRoundedRect(handle_rect, 6, 6)

            # Arrows on handle
            painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255), 2))
            painter.drawLine(QtCore.QPointF(split_x - 5, cy), QtCore.QPointF(split_x - 2, cy - 5))
            painter.drawLine(QtCore.QPointF(split_x - 5, cy), QtCore.QPointF(split_x - 2, cy + 5))
            painter.drawLine(QtCore.QPointF(split_x + 5, cy), QtCore.QPointF(split_x + 2, cy - 5))
            painter.drawLine(QtCore.QPointF(split_x + 5, cy), QtCore.QPointF(split_x + 2, cy + 5))

        # HUD Overlay (Resolution, Zoom, Labels)
        self._draw_hud(painter, ref_pix)

    def _draw_hud(self, painter: QtGui.QPainter, ref_pix: QtGui.QPixmap):
        """Draw HUD info banner."""
        painter.setFont(QtGui.QFont("Segoe UI", 10))
        zoom_pct = int(self.scale * 100)
        hud_text = f"{ref_pix.width()}x{ref_pix.height()}  |  Zoom: {zoom_pct}%"

        # Background badge top-left
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QColor(0, 0, 0, 160))
        badge_rect = QtCore.QRectF(10, 10, 170, 24)
        painter.drawRoundedRect(badge_rect, 4, 4)

        painter.setPen(QtGui.QColor(220, 220, 220))
        painter.drawText(badge_rect, QtCore.Qt.AlignCenter, hud_text)

        # Labels "SOURCE (A)" and "RESULT (B)"
        if self.pixmap_a and self.pixmap_b:
            lbl_a_rect = QtCore.QRectF(20, self.height() - 35, 110, 22)
            lbl_b_rect = QtCore.QRectF(self.width() - 170, self.height() - 35, 150, 22)

            painter.setBrush(QtGui.QColor(0, 0, 0, 170))
            painter.drawRoundedRect(lbl_a_rect, 4, 4)
            painter.drawRoundedRect(lbl_b_rect, 4, 4)

            painter.setPen(QtGui.QColor(77, 166, 255))
            painter.drawText(lbl_a_rect, QtCore.Qt.AlignCenter, "◄ SOURCE (A)")
            painter.setPen(QtGui.QColor(52, 199, 89))
            painter.drawText(lbl_b_rect, QtCore.Qt.AlignCenter, f"{self.layer_b_name} ►")
        elif self.pixmap_a and not self.pixmap_b:
            lbl_a_rect = QtCore.QRectF(20, self.height() - 35, 180, 22)
            painter.setBrush(QtGui.QColor(0, 0, 0, 170))
            painter.drawRoundedRect(lbl_a_rect, 4, 4)
            painter.setPen(QtGui.QColor(77, 166, 255))
            painter.drawText(lbl_a_rect, QtCore.Qt.AlignCenter, "● SOURCE LOADED (READY)")
