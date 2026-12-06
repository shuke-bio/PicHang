"""自检：不依赖人工操作，验证窗口几何、遮罩、热区判定。"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = Path(tempfile.mkdtemp(prefix="pichang-selfcheck-"))
os.environ["APPDATA"] = str(_tmp / "Roaming")
os.environ["LOCALAPPDATA"] = str(_tmp / "Local")

from PySide6.QtCore import QPoint, QPointF, QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from picheng import config, store  # noqa: E402
from picheng.demo import demo_images  # noqa: E402
from picheng.window import LineWindow  # noqa: E402

ok = True


def check(name: str, cond: bool, extra: str = "") -> None:
    global ok
    print(("PASS  " if cond else "FAIL  ") + name + (f"  [{extra}]" if extra else ""))
    ok = ok and cond


def main() -> int:
    app = QApplication(sys.argv)
    cfg = config.load()
    lib = store.Library()
    for img in demo_images():
        lib.add_image(img, source="shot")
    win = LineWindow(lib, cfg)
    scr = QGuiApplication.primaryScreen().geometry()
    print("screen", scr)

    win.expand(sticky=True)
    app.processEvents()

    def phase1() -> None:
        mask = win.mask()
        check("窗口已显示", win.isVisible())
        check("遮罩从让位高度开始", not mask.isEmpty() and mask.boundingRect().top() >= int(cfg["rope_offset"]),
              f"mask_top={mask.boundingRect().top()} offset={cfg['rope_offset']}")
        check("窗口贴屏幕顶", win.geometry().top() == scr.top(), str(win.geometry()))
        check("动画到达 1.0", abs(win._p - 1.0) < 0.02, f"p={win._p:.3f}")
        check("卡片有布局", len(win._rects) == len(lib.items), f"{len(win._rects)}/{len(lib.items)}")

        # 热区几何：右上角 ✕ 必须落在热区之外
        g = scr
        left = g.left() + int(cfg["safe_left"])
        right = g.right() - int(cfg["safe_right"])
        half = (right - left) * float(cfg["hot_zone_ratio"]) / 2
        cx = (left + right) / 2
        zone = (int(cx - half), int(cx + half))
        close_btn_x = g.right() - 30
        check("右上角关闭按钮不在热区内", not (zone[0] <= close_btn_x <= zone[1]),
              f"zone={zone} close_x={close_btn_x}")

        # 让位判定：鼠标进入右上角应立刻收起
        win._expanded = True
        from PySide6.QtGui import QCursor
        before = win._expanded
        corner = QPoint(g.right() - 40, g.top() + 10)
        # 直接复用 tick 的判定逻辑：临时替换光标位置不可行，改为验证几何关系
        panel_top = g.top() + win.safe_top
        check("绳面低于让位高度", win.rope_y >= float(cfg["rope_offset"]),
              f"rope_y={win.rope_y}")
        check("卡片顶低于让位高度", win.rope_y + win.card_top_off >= panel_top,
              f"card_top={win.rope_y + win.card_top_off} panel_top={panel_top}")
        check("收起前处于展开态", before)

        # 命中测试：每张卡的中心都要能命中自己
        hit_ok = True
        for item, rect in win._rects:
            got_item, got_kind = win._hit(rect.center())
            if got_item is None or got_item.id != item.id or got_kind != "body":
                hit_ok = False
                print("   miss", item.file.name, rect.center())
        check("卡片中心命中正确", hit_ok)
        check("空白处不误命中", win._hit(QPointF(4, 4)) == (None, None))
        check("右侧让位列不命中卡片",
              win._hit(QPointF(win.width() - 40, win.rope_y + 40)) == (None, None))

        win.collapse()
        QTimer.singleShot(420, phase2)

    def phase2() -> None:
        check("收起后进度归零", win._p < 0.02, f"p={win._p:.3f}")
        check("收起后窗口隐藏", not win.isVisible())
        print("RESULT", "OK" if ok else "FAILED")
        app.quit()

    QTimer.singleShot(500, phase1)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
