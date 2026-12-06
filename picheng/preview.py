"""PicHang · 挂图 —— 鼠标悬停看大图（屏幕中央浮一层，不抢焦点、不吃鼠标）。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from . import paint


class PreviewWindow(QWidget):
    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._img: QPixmap | None = None
        self._pal = paint.palette("light")
        self._radius = 12
        self.hide()

    def show_image(self, image: QImage, screen, theme: str) -> None:
        if image.isNull():
            return
        self._pal = paint.palette(theme)
        geo = screen.geometry() if hasattr(screen, "geometry") else screen
        dpr0 = screen.devicePixelRatio() if hasattr(screen, "devicePixelRatio") else 1.0
        avail_w = int(geo.width() * 0.62)
        avail_h = int(geo.height() * 0.62)
        scaled = image.scaled(avail_w, avail_h, Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        dpr = dpr0 or 1.0
        if dpr > 1.0:
            scaled = image.scaled(int(avail_w * dpr), int(avail_h * dpr),
                                  Qt.AspectRatioMode.KeepAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation)
            scaled.setDevicePixelRatio(dpr)
        self._img = QPixmap.fromImage(scaled)
        self._img.setDevicePixelRatio(dpr)
        w = scaled.width() / dpr
        h = scaled.height() / dpr
        pad = 26
        x = int(geo.x() + (geo.width() - w) / 2 - pad)
        y = int(geo.y() + (geo.height() - h) / 2 - pad)
        self.setGeometry(x, y, int(w) + pad * 2, int(h) + pad * 2)
        self.show()
        self.raise_()
        self.update()

    def hide_now(self) -> None:
        self._img = None
        self.hide()

    def paintEvent(self, _e) -> None:
        if self._img is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        pad = 26.0
        body = QRectF(pad, pad, self.width() - pad * 2, self.height() - pad * 2)

        sc = self._pal["shadow"]
        spread = 16
        sh = paint.shadow_pixmap(int(body.width()), int(body.height()), self._radius, spread,
                                 min(255, sc.alpha() + 40), sc.red(), sc.green(), sc.blue())
        p.drawPixmap(QPointF(body.x() - spread, body.y() - spread), sh)

        clip = QPainterPath()
        clip.addRoundedRect(body, self._radius, self._radius)
        p.save()
        p.setClipPath(clip)
        p.drawPixmap(body.topLeft(), self._img)
        p.restore()

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 46), 1))
        p.drawRoundedRect(body.adjusted(0.5, 0.5, -0.5, -0.5), self._radius, self._radius)
        p.end()
