"""PicHang · 挂图 —— 框选截屏。"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QGuiApplication, QImage, QKeyEvent, QPainter,
    QPen, QPixmap, QRegion,
)
from PySide6.QtWidgets import QWidget


class RegionCapture(QWidget):
    """冻结屏幕 → 拉框 → 回车/松手确认。完全自绘，不进任务栏。"""

    captured = Signal(QImage)
    cancelled = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.BypassWindowManagerHint
        )
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)

        self._screen = QGuiApplication.screenAt(self.cursor().pos()) or QGuiApplication.primaryScreen()
        geo = self._screen.geometry()
        self.setGeometry(geo)
        self._origin = geo.topLeft()
        self._pixmap: QPixmap = self._screen.grabWindow(0)
        self._dpr = self._pixmap.devicePixelRatio() or 1.0

        self._start: QPoint | None = None
        self._cur: QPoint | None = None
        self._dragging = False

    # ---------- 交互 ----------
    def start(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def _sel_rect(self) -> QRect:
        if self._start is None or self._cur is None:
            return QRect()
        return QRect(self._start, self._cur).normalized()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.RightButton:
            self._cancel()
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self._start = e.position().toPoint()
            self._cur = self._start
            self._dragging = True
            self.update()

    def mouseMoveEvent(self, e) -> None:
        self._cur = e.position().toPoint()
        self.update()

    def mouseReleaseEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton or not self._dragging:
            return
        self._dragging = False
        r = self._sel_rect()
        if r.width() < 6 or r.height() < 6:
            self._start = None
            self._cur = None
            self.update()
            return
        self._emit(r)

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self._cancel()
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            r = self._sel_rect()
            if r.width() >= 6 and r.height() >= 6:
                self._emit(r)

    # ---------- 输出 ----------
    def _emit(self, rect: QRect) -> None:
        dpr = self._dpr
        src = QRect(
            int(rect.x() * dpr), int(rect.y() * dpr),
            max(1, int(rect.width() * dpr)), max(1, int(rect.height() * dpr)),
        )
        img = self._pixmap.copy(src).toImage()
        img.setDevicePixelRatio(1.0)
        self.hide()
        self.captured.emit(img)
        self.deleteLater()

    def _cancel(self) -> None:
        self.hide()
        self.cancelled.emit()
        self.deleteLater()

    # ---------- 绘制 ----------
    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawPixmap(self.rect(), self._pixmap)

        sel = self._sel_rect()
        has_sel = sel.width() > 0 and sel.height() > 0

        veil = QColor(14, 12, 10, 116)
        if has_sel:
            p.save()
            p.setClipRegion(QRegion(self.rect()).subtracted(QRegion(sel)))
            p.fillRect(self.rect(), veil)
            p.restore()
        else:
            p.fillRect(self.rect(), veil)

        if has_sel:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(0, 0, 0, 90), 3.2))
            p.drawRect(sel)
            p.setPen(QPen(QColor(255, 255, 255, 240), 1.6))
            p.drawRect(sel)
            p.setPen(QPen(QColor(178, 94, 60, 190), 1.0))
            p.drawRect(sel.adjusted(0.6, 0.6, -0.6, -0.6))

            # 四角标记（先深后白，白底上也看得见）
            L = 13
            for color, width in ((QColor(0, 0, 0, 80), 4.0), (QColor(255, 255, 255, 248), 2.4)):
                p.setPen(QPen(color, width))
                for cx, cy, dx, dy in (
                    (sel.left(), sel.top(), 1, 1),
                    (sel.right(), sel.top(), -1, 1),
                    (sel.left(), sel.bottom(), 1, -1),
                    (sel.right(), sel.bottom(), -1, -1),
                ):
                    p.drawLine(cx, cy, cx + dx * L, cy)
                    p.drawLine(cx, cy, cx, cy + dy * L)

            # 尺寸徽标
            text = f"{int(sel.width() * self._dpr)} × {int(sel.height() * self._dpr)}"
            f = QFont("Microsoft YaHei UI", 8)
            f.setBold(True)
            p.setFont(f)
            fm = QFontMetrics(f)
            tw = fm.horizontalAdvance(text) + 18
            badge = QRectF(sel.left(), max(4, sel.top() - 26), tw, 21)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(24, 20, 17, 224))
            p.drawRoundedRect(badge, 10.5, 10.5)
            p.setPen(QColor("#FFF8F1"))
            p.drawText(badge, int(Qt.AlignmentFlag.AlignCenter), text)

        # 底部提示
        hint = "拖动框选 · 松手即入绳 · Esc 取消"
        f = QFont("Microsoft YaHei UI", 9)
        p.setFont(f)
        fm = QFontMetrics(f)
        w = fm.horizontalAdvance(hint) + 30
        box = QRectF((self.width() - w) / 2, self.height() - 96, w, 28)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(24, 20, 17, 205))
        p.drawRoundedRect(box, 14, 14)
        p.setPen(QColor("#FFF8F1"))
        p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), hint)
        p.end()
