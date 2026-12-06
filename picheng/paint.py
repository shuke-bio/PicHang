"""PicHang · 挂图 —— 全部界面元素都是画出来的：绳、木夹、相纸卡、阴影、图标。"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QImage, QLinearGradient,
    QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
)

# ---------- 尺寸 ----------
CARD_W = 118.0          # 基准宽度（实际按图片宽高比伸缩）
CARD_IMG_H = 74.0
CARD_PAD = 7.0
CAPTION_H = 18.0
CARD_H = CARD_PAD * 2 + CARD_IMG_H + CAPTION_H
CARD_GAP = 30.0
PEG_W = 13.0
PEG_H = 27.0
CARD_TOP_OFFSET = 13.0      # 卡片顶相对绳子的偏移
PANEL_H = 208
ROPE_Y = 40.0
IMG_W_MIN, IMG_W_MAX = 56.0, 172.0


def card_width(aspect: float) -> float:
    """按原图比例决定相纸宽度：竖图变窄，宽图变宽，视觉上像真的一排照片。"""
    a = aspect if 0.05 < aspect < 20 else 1.6
    img_w = min(IMG_W_MAX, max(IMG_W_MIN, CARD_IMG_H * a))
    return round(img_w) + CARD_PAD * 2

# ---------- 配色 ----------
_PALETTES = {
    "light": {
        "paper": QColor("#FFFCF7"),
        "paper_edge": QColor("#DBCAB2"),
        "ink": QColor("#2B2520"),
        "sub": QColor("#8C8073"),
        "matte": QColor("#F4EEE4"),
        "rope_core": QColor("#C9A87F"),
        "rope_edge": QColor("#9C7A55"),
        "rope_hi": QColor("#E7CFAC"),
        "wood_hi": QColor("#F0DCC0"),
        "wood": QColor("#DCC0A0"),
        "wood_lo": QColor("#B99672"),
        "spring": QColor("#8C8478"),
        "accent": QColor("#B25E3C"),
        "chip": QColor(255, 253, 250, 242),
        "chip_edge": QColor(0, 0, 0, 26),
        "glyph": QColor("#5B5046"),
        "shadow": QColor(58, 40, 22, 96),
        "dash": QColor(0, 0, 0, 34),
        "toast_bg": QColor(43, 37, 32, 236),
        "toast_fg": QColor("#FFFBF4"),
    },
    "dark": {
        "paper": QColor("#332C27"),
        "paper_edge": QColor("#4A4038"),
        "ink": QColor("#F3EADE"),
        "sub": QColor("#A99C90"),
        "matte": QColor("#241F1B"),
        "rope_core": QColor("#8A6F52"),
        "rope_edge": QColor("#5C4733"),
        "rope_hi": QColor("#B08F68"),
        "wood_hi": QColor("#C2A380"),
        "wood": QColor("#9E7F5F"),
        "wood_lo": QColor("#6E5740"),
        "spring": QColor("#B5ADA0"),
        "accent": QColor("#E08A5F"),
        "chip": QColor(48, 41, 36, 244),
        "chip_edge": QColor(255, 255, 255, 34),
        "glyph": QColor("#D6C8B8"),
        "shadow": QColor(0, 0, 0, 165),
        "dash": QColor(255, 255, 255, 40),
        "toast_bg": QColor(245, 238, 229, 238),
        "toast_fg": QColor("#241F1B"),
    },
}


def palette(theme: str) -> dict:
    return _PALETTES.get(theme, _PALETTES["light"])


# ---------- 阴影 ----------
@functools.lru_cache(maxsize=96)
def shadow_pixmap(w: int, h: int, radius: int, spread: int, alpha: int,
                  r: int, g: int, b: int) -> QPixmap:
    """多层叠加模拟柔光投影：由外向内逐渐变小、变浓，四周对称。"""
    pw, ph = w + spread * 2, h + spread * 2
    pm = QPixmap(pw, ph)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    layers = max(10, spread)
    for step in range(layers, -1, -1):          # 外圈先画，内圈后画
        t = step / layers
        a = int(alpha * (1.0 - t) ** 2.2)
        if a <= 1:
            continue
        grow = spread * t
        p.setBrush(QColor(r, g, b, min(a, 255)))
        p.drawRoundedRect(
            QRectF(spread - grow, spread - grow, w + grow * 2, h + grow * 2),
            radius + grow * 0.8, radius + grow * 0.8,
        )
    p.end()
    return pm


# ---------- 绳子 ----------
def rope_path(x_left: float, x_right: float, y: float, pegs: list[float],
              sag: float = 3.8) -> QPainterPath:
    """一串木夹之间的悬链感：夹子处最高，两夹之间下垂。"""
    path = QPainterPath()
    path.moveTo(x_left, y - 0.7)
    nodes = [x_left] + sorted(pegs) + [x_right]
    for i in range(len(nodes) - 1):
        x0, x1 = nodes[i], nodes[i + 1]
        span = max(1.0, x1 - x0)
        drop = sag * min(1.0, span / 340.0)
        mid = (x0 + x1) / 2
        ctrl_y = y + drop * 1.6
        path.quadTo(mid, ctrl_y, x1, y)
    return path


def draw_rope(p: QPainter, x_left: float, x_right: float, y: float,
              pegs: list[float], pal: dict, fade: float = 1.0) -> None:
    if x_right - x_left < 4:
        return
    path = rope_path(x_left, x_right, y, pegs)
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    # 落地软影，让绳子离桌面有一点距离
    pen = QPen(QColor(0, 0, 0, 26), 4.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawPath(path.translated(0.0, 1.6))
    # 绳芯
    pen = QPen(pal["rope_core"], 3.2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawPath(path)
    # 上缘高光
    hi_color = QColor(pal["rope_hi"])
    hi_color.setAlpha(210)
    pen = QPen(hi_color, 1.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawPath(path.translated(0.0, -0.85))
    # 麻绳捻纹
    tick = QColor(pal["rope_edge"])
    tick.setAlpha(165)
    pen = QPen(tick, 0.9)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    length = path.length()
    step = 6.5
    n = max(1, int(length / step))
    for i in range(n):
        t = (i + 0.5) / n
        pt = path.pointAtPercent(t)
        ang = math.radians(path.angleAtPercent(t)) + math.pi / 2
        k = 1.0 if i % 2 == 0 else 0.72
        dx, dy = math.cos(ang) * 1.85 * k, math.sin(ang) * 1.05
        p.drawLine(QPointF(pt.x() - dx, pt.y() - dy), QPointF(pt.x() + dx, pt.y() + dy))
    p.restore()


# ---------- 木夹 ----------
def draw_peg(p: QPainter, cx: float, top: float, pal: dict, angle: float = 0.0,
             scale: float = 1.0) -> None:
    p.save()
    p.translate(cx, top)
    p.rotate(angle)
    p.scale(scale, scale)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    w, h = PEG_W, PEG_H
    half = w / 2 - 1.05

    def leg(x0: float) -> QPainterPath:
        path = QPainterPath()
        path.addRoundedRect(QRectF(x0, -1.0, half, h), 2.0, 2.0)
        return path

    for side in (-1, 1):
        x0 = 0.6 if side > 0 else -w / 2 + 0.35
        grad = QLinearGradient(x0, 0, x0 + half, 0)
        if side < 0:
            grad.setColorAt(0.0, pal["wood_lo"])
            grad.setColorAt(0.45, pal["wood"])
            grad.setColorAt(1.0, pal["wood_hi"])
        else:
            grad.setColorAt(0.0, pal["wood_hi"])
            grad.setColorAt(0.55, pal["wood"])
            grad.setColorAt(1.0, pal["wood_lo"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        p.drawPath(leg(x0))
        # 木纹
        p.setPen(QPen(QColor(120, 92, 62, 38), 0.7))
        p.drawLine(QPointF(x0 + half * 0.35, 2.5), QPointF(x0 + half * 0.35, h - 4))
        p.drawLine(QPointF(x0 + half * 0.72, 4.0), QPointF(x0 + half * 0.72, h - 2.5))

    # 弹簧
    cy = h * 0.46
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(pal["spring"], 1.35)
    p.setPen(pen)
    p.drawEllipse(QPointF(0, cy), 3.2, 3.2)
    p.setPen(QPen(pal["spring"], 0.9))
    p.drawLine(QPointF(-w / 2 + 0.3, cy), QPointF(w / 2 - 0.3, cy))

    # 顶尖高光
    p.setPen(QPen(QColor(255, 255, 255, 70), 0.9))
    p.drawLine(QPointF(-half + 1.4, 1.6), QPointF(-half + 1.4, 5.0))
    p.restore()


# ---------- 图标 ----------
def draw_glyph(p: QPainter, kind: str, rect: QRectF, color: QColor, width: float = 1.35) -> None:
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    x, y, s = rect.x(), rect.y(), min(rect.width(), rect.height())
    if kind == "copy":
        a = QRectF(x + s * 0.18, y + s * 0.16, s * 0.5, s * 0.5)
        b = QRectF(x + s * 0.34, y + s * 0.34, s * 0.5, s * 0.5)
        p.drawRoundedRect(a, 1.6, 1.6)
        p.drawRoundedRect(b, 1.6, 1.6)
    elif kind == "close":
        p.drawLine(QPointF(x + s * 0.28, y + s * 0.28), QPointF(x + s * 0.72, y + s * 0.72))
        p.drawLine(QPointF(x + s * 0.72, y + s * 0.28), QPointF(x + s * 0.28, y + s * 0.72))
    elif kind == "pin":
        p.drawEllipse(QPointF(x + s * 0.5, y + s * 0.34), s * 0.15, s * 0.15)
        p.drawLine(QPointF(x + s * 0.5, y + s * 0.48), QPointF(x + s * 0.5, y + s * 0.78))
    elif kind == "search":
        p.drawEllipse(QPointF(x + s * 0.45, y + s * 0.45), s * 0.24, s * 0.24)
        p.drawLine(QPointF(x + s * 0.63, y + s * 0.63), QPointF(x + s * 0.8, y + s * 0.8))
    elif kind == "stack":
        p.drawRoundedRect(QRectF(x + s * 0.18, y + s * 0.28, s * 0.44, s * 0.44), 1.5, 1.5)
        p.drawLine(QPointF(x + s * 0.34, y + s * 0.18), QPointF(x + s * 0.82, y + s * 0.18))
    p.restore()


def draw_chip(p: QPainter, center: QPointF, r: float, pal: dict, glyph: str,
              emphasis: bool = False) -> None:
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QPen(pal["chip_edge"], 1))
    p.setBrush(QBrush(pal["accent"] if emphasis else pal["chip"]))
    p.drawEllipse(center, r, r)
    color = QColor("#FFF6EF") if emphasis else pal["glyph"]
    draw_glyph(p, glyph, QRectF(center.x() - r * 0.72, center.y() - r * 0.72, r * 1.44, r * 1.44), color)
    p.restore()


# ---------- 卡片 ----------
def card_rect(x: float, rope_y: float, width: float = CARD_W) -> QRectF:
    return QRectF(x, rope_y + CARD_TOP_OFFSET, width, CARD_H)


def draw_card(p: QPainter, rect: QRectF, image: QImage | None, pal: dict,
              hover: float = 0.0, selected: bool = False, pinned: bool = False,
              caption: str = "", show_caption: bool = True, appear: float = 1.0) -> None:
    p.save()
    p.setOpacity(max(0.0, min(1.0, appear)))
    lift = -3.2 * hover
    body = rect.translated(0, lift)

    # 投影（略微下偏移，才像"投"在桌面上而不是发光）
    spread = 9
    sc = pal["shadow"]
    sh = shadow_pixmap(int(body.width()), int(body.height()), 7, spread,
                       int(sc.alpha() * (0.55 + 0.45 * hover) * appear),
                       sc.red(), sc.green(), sc.blue())
    p.drawPixmap(QPointF(body.x() - spread, body.y() - spread + 3.0), sh)

    # 相纸
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(pal["paper"]))
    p.drawRoundedRect(body, 7, 7)
    # 顶部一道极淡的高光，纸面才不"死"
    if pal["paper"].lightness() < 120:
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.drawLine(QPointF(body.left() + 5, body.top() + 1.1),
                   QPointF(body.right() - 5, body.top() + 1.1))

    # 图片区
    pad = CARD_PAD
    img_box = QRectF(body.x() + pad, body.y() + pad, body.width() - pad * 2, CARD_IMG_H)
    p.setBrush(QBrush(pal["matte"]))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(img_box, 3.2, 3.2)
    if image is not None and not image.isNull():
        target = _contain(image, img_box)
        clip = QPainterPath()
        clip.addRoundedRect(img_box, 3.2, 3.2)
        p.save()
        p.setClipPath(clip)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(target, image)
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 22), 1))
        p.drawRoundedRect(img_box, 3.2, 3.2)

    # 描边
    p.setBrush(Qt.BrushStyle.NoBrush)
    if selected:
        p.setPen(QPen(pal["accent"], 1.6))
    else:
        p.setPen(QPen(QColor(pal["paper_edge"].red(), pal["paper_edge"].green(),
                             pal["paper_edge"].blue(), 225), 1))
    p.drawRoundedRect(body.adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)

    # 卡片下沿：文件名
    if show_caption and caption:
        p.setPen(QPen(pal["sub"]))
        f = QFont("Microsoft YaHei UI", 8)
        f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 99)
        p.setFont(f)
        cap_rect = QRectF(body.x() + pad, img_box.bottom() + 2.0,
                          body.width() - pad * 2, CAPTION_H - 3)
        fm = QFontMetrics(f)
        text = fm.elidedText(caption, Qt.TextElideMode.ElideMiddle, int(cap_rect.width()))
        p.drawText(cap_rect, int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter), text)
        if pinned:
            p.setBrush(QBrush(pal["accent"]))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(body.x() + 5.0, body.y() + 5.0), 2.0, 2.0)

    # 悬停按钮
    if hover > 0.02:
        p.setOpacity(hover * appear * 0.99)
        cy = body.y() + 12.0
        for i, glyph in enumerate(("close", "pin", "copy")):
            cx = body.right() - 13.5 - i * 19.0
            draw_chip(p, QPointF(cx, cy), 8.4, pal, glyph)
    p.restore()


def _contain(image: QImage, box: QRectF) -> QRectF:
    iw, ih = image.width(), image.height()
    if iw <= 0 or ih <= 0:
        return box
    scale = min(box.width() / iw, box.height() / ih)
    w, h = iw * scale, ih * scale
    return QRectF(box.center().x() - w / 2, box.center().y() - h / 2, w, h)


# ---------- 空状态：一张"还没挂图"的纸卡 ----------
def draw_empty(p: QPainter, center_x: float, rope_y: float, pal: dict,
               hotkey: str = "Ctrl+Alt+A") -> None:
    w, h = 374.0, 98.0
    rect = QRectF(center_x - w / 2, rope_y + CARD_TOP_OFFSET + 4, w, h)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    sc = pal["shadow"]
    spread = 12
    sh = shadow_pixmap(int(w), int(h), 10, spread, int(sc.alpha() * 0.8),
                       sc.red(), sc.green(), sc.blue())
    p.drawPixmap(QPointF(rect.x() - spread, rect.y() - spread + 1.0), sh)

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(pal["paper"]))
    p.drawRoundedRect(rect, 10, 10)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(pal["paper_edge"], 1))
    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)

    # 木夹 + 一小段绳头，示意"挂上来"
    draw_peg(p, center_x, rect.top() - 22, pal)

    f = QFont("Microsoft YaHei UI", 10)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QPen(pal["ink"]))
    p.drawText(QRectF(rect.x(), rect.top() + 20, rect.width(), 24),
               int(Qt.AlignmentFlag.AlignCenter), "还没有图挂上来")

    f2 = QFont("Microsoft YaHei UI", 8)
    p.setFont(f2)
    p.setPen(QPen(pal["sub"]))
    p.drawText(QRectF(rect.x(), rect.top() + 47, rect.width(), 20),
               int(Qt.AlignmentFlag.AlignCenter),
               f"{hotkey} 框选截屏，或复制一张图")
    p.drawText(QRectF(rect.x(), rect.top() + 67, rect.width(), 20),
               int(Qt.AlignmentFlag.AlignCenter),
               "也可以把图片文件直接拖到这条线上")
    p.restore()


# ---------- 提示条 ----------
def draw_toast(p: QPainter, center_x: float, y: float, text: str, pal: dict, alpha: float) -> None:
    if alpha <= 0.01:
        return
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    f = QFont("Microsoft YaHei UI", 9)
    p.setFont(f)
    fm = QFontMetrics(f)
    w = min(360.0, fm.horizontalAdvance(text) + 26.0)
    h = 26.0
    rect = QRectF(center_x - w / 2, y, w, h)
    p.setOpacity(alpha)
    p.setPen(Qt.PenStyle.NoPen)
    bg = pal["toast_bg"]
    p.setBrush(QBrush(bg))
    p.drawRoundedRect(rect, h / 2, h / 2)
    p.setPen(QPen(pal["toast_fg"]))
    p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), fm.elidedText(text, Qt.TextElideMode.ElideRight, int(w - 20)))
    p.restore()


# ---------- 应用图标：一枚木夹 ----------
def app_icon_pixmap(size: int = 256) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    pal = _PALETTES["light"]

    p.translate(size / 2, size / 2)
    p.rotate(-7)

    W = size * 0.52          # 整体宽
    H = size * 0.80          # 整体高
    gap = W * 0.115
    leg_w = (W - gap) / 2
    r = leg_w * 0.34

    for side in (-1, 1):
        x = -W / 2 if side < 0 else gap / 2
        grad = QLinearGradient(x, 0, x + leg_w, 0)
        if side < 0:
            grad.setColorAt(0.0, pal["wood_lo"])
            grad.setColorAt(0.42, pal["wood"])
            grad.setColorAt(1.0, pal["wood_hi"])
        else:
            grad.setColorAt(0.0, pal["wood_hi"])
            grad.setColorAt(0.58, pal["wood"])
            grad.setColorAt(1.0, pal["wood_lo"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(QRectF(x, -H / 2, leg_w, H), r, r)
        # 木纹
        p.setPen(QPen(QColor(120, 92, 62, 34), max(1.0, size * 0.006)))
        p.drawLine(QPointF(x + leg_w * 0.36, -H / 2 + H * 0.06),
                   QPointF(x + leg_w * 0.36, H / 2 - H * 0.06))
        p.drawLine(QPointF(x + leg_w * 0.72, -H / 2 + H * 0.12),
                   QPointF(x + leg_w * 0.72, H / 2 - H * 0.08))
        # 内缘暗线，让两半分开
        p.setPen(QPen(QColor(96, 70, 46, 46), max(1.0, size * 0.008)))
        inner = x + leg_w if side < 0 else x
        p.drawLine(QPointF(inner, -H / 2 + r * 0.9), QPointF(inner, H / 2 - r * 0.9))

    # 弹簧
    cy = -H * 0.14
    rad = W * 0.135
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(126, 118, 106, 235), max(2.2, size * 0.016)))
    p.drawEllipse(QPointF(0, cy), rad, rad)
    p.setPen(QPen(QColor(150, 142, 128, 190), max(1.4, size * 0.010)))
    p.drawEllipse(QPointF(0, cy), rad * 0.55, rad * 0.55)
    p.setPen(QPen(QColor(126, 118, 106, 235), max(1.8, size * 0.012)))
    p.drawLine(QPointF(-W * 0.54, cy), QPointF(W * 0.54, cy))

    # 顶尖高光
    p.setPen(QPen(QColor(255, 255, 255, 90), max(1.2, size * 0.012)))
    p.drawLine(QPointF(-W / 2 + leg_w * 0.28, -H / 2 + r),
               QPointF(-W / 2 + leg_w * 0.28, -H / 2 + r * 2.4))
    p.end()
    return pm
