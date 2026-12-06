"""离屏预览：不弹窗，直接把绳子渲染成 PNG，用于核验视觉。"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_tmp = Path(tempfile.mkdtemp(prefix="pichang-preview-"))
os.environ["APPDATA"] = str(_tmp / "Roaming")
os.environ["LOCALAPPDATA"] = str(_tmp / "Local")

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from picheng import config, store  # noqa: E402
from picheng.demo import demo_images  # noqa: E402
from picheng.window import LineWindow  # noqa: E402

W, H = 1536, 300


def make_mock_desktop(rope_png: str) -> QPixmap:
    """造一张“Windows 窗口 + 顶部绳子”的合成图，检查是否挡住 ✕ ▢ ─。"""
    rope = QPixmap(rope_png)
    dpr = rope.devicePixelRatio() or 1.0
    bg = QPixmap(int(W * dpr), int(H * dpr))
    bg.setDevicePixelRatio(dpr)
    p = QPainter(bg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    grad = QLinearGradient(0, 0, 0, H)
    grad.setColorAt(0.0, QColor("#3F4A57"))
    grad.setColorAt(1.0, QColor("#242B33"))
    p.fillRect(QRectF(0, 0, W, H), grad)

    p.setBrush(QColor("#FFFFFF"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRect(QRectF(0, 0, W, H))
    p.setBrush(QColor("#F3F1EC"))
    p.drawRect(QRectF(0, 0, W, 40))
    p.setPen(QPen(QColor("#E2DED6"), 1))
    p.drawLine(0, 40, W, 40)

    p.setPen(QPen(QColor("#4A4A4A"), 1.4))
    cx0 = W - 138
    p.drawLine(cx0 + 14, 20, cx0 + 26, 20)
    p.drawRect(QRectF(cx0 + 54, 14, 12, 12))
    p.drawLine(cx0 + 96, 14, cx0 + 108, 26)
    p.drawLine(cx0 + 108, 14, cx0 + 96, 26)

    p.setFont(QFont("Microsoft YaHei UI", 15))
    p.setPen(QColor("#2B2B2B"))
    p.drawText(44, 96, "浏览器标签页内容 —— 右上角的 ✕ 必须始终可点")
    p.setPen(QPen(QColor("#E8E4DC"), 1))
    for i in range(4):
        p.drawLine(44, 130 + i * 30, 620, 130 + i * 30)

    p.drawPixmap(0, 0, rope)
    p.end()
    return bg


def render(theme: str, lib: store.Library, out_path: Path) -> None:
    cfg = config.load()
    cfg["theme"] = theme

    win = LineWindow(lib, cfg)
    win.setGeometry(0, 0, W, win.panel_h)
    win._p = 1.0
    last = lib.items[-1]
    win._hover_p[last.id] = 1.0
    win._hover_id = last.id
    import time as _t
    win._toast = ("已复制到剪贴板", _t.monotonic() - 0.2)
    pix = win.grab()
    tmp_png = out_path.with_suffix(".rope.png")
    pix.save(str(tmp_png), "PNG")

    make_mock_desktop(str(tmp_png)).save(str(out_path), "PNG")
    print("saved", out_path, "panel_h", win.panel_h, "mask", win.mask().boundingRect())


def main() -> None:
    app = QApplication(sys.argv)
    out_dir = ROOT / "build"
    out_dir.mkdir(exist_ok=True)

    lib = store.Library()
    for img in demo_images():
        lib.add_image(img, source="shot")

    render("light", lib, out_dir / "preview_light.png")
    render("dark", lib, out_dir / "preview_dark.png")
    print("tmp", _tmp)


if __name__ == "__main__":
    main()
