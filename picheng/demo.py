"""合成演示图（全部为程序绘制的假数据，不含任何真实截图）。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPen


def demo_images() -> list[QImage]:
    out: list[QImage] = []

    img = QImage(900, 520, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FFFFFF"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QPen(QColor("#E8E4DE"), 1))
    for i in range(6):
        p.drawLine(40, 80 + i * 70, 860, 80 + i * 70)
    p.setPen(QPen(QColor("#B25E3C"), 3))
    pts = [QPointF(60 + i * 88, 380 - (i * 37 % 210) - (i % 3) * 24) for i in range(10)]
    for a, b in zip(pts, pts[1:]):
        p.drawLine(a, b)
    p.setPen(QPen(QColor("#2B2520"), 2))
    p.setFont(QFont("Microsoft YaHei UI", 12))
    p.drawText(40, 40, "Yield across environments")
    p.end()
    out.append(img)

    img = QImage(760, 480, QImage.Format.Format_ARGB32)
    img.fill(QColor("#1E2228"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setFont(QFont("Consolas", 11))
    for i, (text, color) in enumerate([
        ("def blowup(series):", "#C792EA"),
        ("    total = 0.0", "#E6E6E6"),
        ("    for s in series:", "#E6E6E6"),
        ("        total += s.weight", "#82AAFF"),
        ("    return total / len(series)", "#C3E88D"),
    ]):
        p.setPen(QColor(color))
        p.drawText(28, 56 + i * 30, text)
    p.end()
    out.append(img)

    img = QImage(1000, 420, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FCFBF8"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setFont(QFont("Microsoft YaHei UI", 10))
    for r in range(7):
        y = 40 + r * 50
        p.setPen(QPen(QColor("#E9E3D9"), 1))
        p.drawLine(20, y + 26, 980, y + 26)
        for c in range(4):
            p.setPen(QColor("#3B342C" if r else "#8C8073"))
            p.drawText(30 + c * 240, y, f"{'Line' if r == 0 else 'R'}{r}-{c}")
    p.end()
    out.append(img)

    img = QImage(600, 900, QImage.Format.Format_ARGB32)
    grad = QLinearGradient(0, 0, 600, 900)
    grad.setColorAt(0.0, QColor("#F3E7D8"))
    grad.setColorAt(1.0, QColor("#D8B79A"))
    p = QPainter(img)
    p.fillRect(img.rect(), grad)
    p.setBrush(QColor(255, 255, 255, 90))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(300, 380), 190, 190)
    p.setPen(QColor("#5C4634"))
    p.setFont(QFont("Microsoft YaHei UI", 20))
    p.drawText(img.rect(), int(Qt.AlignmentFlag.AlignCenter), "portrait")
    p.end()
    out.append(img)

    img = QImage(1280, 520, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FFFFFF"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.fillRect(QRectF(0, 0, 1280, 64), QColor("#F6F2EB"))
    p.setBrush(QColor("#E3D6C4"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(24, 18, 220, 28), 14, 14)
    p.setFont(QFont("Microsoft YaHei UI", 26))
    p.setPen(QColor("#2B2520"))
    p.drawText(24, 180, "Everything you copy, within reach")
    p.setFont(QFont("Microsoft YaHei UI", 12))
    p.setPen(QColor("#8C8073"))
    p.drawText(24, 220, "hang it on the line, drag it out when you need it")
    p.setBrush(QColor("#B25E3C"))
    p.drawRoundedRect(QRectF(24, 260, 168, 44), 22, 22)
    p.end()
    out.append(img)
    return out
