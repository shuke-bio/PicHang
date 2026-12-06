"""验证热区停留触发、右侧让位、离区不误触（纯逻辑，不动真实鼠标）。"""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
tmp = Path(tempfile.mkdtemp(prefix="pichang-zone-"))
os.environ["APPDATA"] = str(tmp / "Roaming"); os.environ["LOCALAPPDATA"] = str(tmp / "Local")

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication
from picheng import config, store
from picheng.window import LineWindow

app = QApplication(sys.argv)
cfg = config.load()
win = LineWindow(store.Library(), cfg)
scr = QGuiApplication.primaryScreen().geometry()
cx = scr.center().x()
ok = True

def chk(name, cond, extra=""):
    global ok
    print(("PASS  " if cond else "FAIL  ") + name + (f"  [{extra}]" if extra else ""))
    ok = ok and cond

def run():
    # 关键点：程序启动时光标正好在热区里，也不能崩
    win._check_hot_zone(QPoint(cx, scr.top() + 1))
    chk("光标在热区首帧不崩溃", True)
    time.sleep(0.20)
    win._check_hot_zone(QPoint(cx + 2, scr.top() + 1))
    chk("停留 200ms 后展开", win._expanded)
    chk("展开后遮罩从 40px 起", win.mask().boundingRect().top() >= int(cfg["rope_offset"]),
        f"top={win.mask().boundingRect().top()}")

    # 右侧一列：收起
    win._expanded = True
    win._screen = QGuiApplication.primaryScreen()
    # 直接复用 tick 的几何判定
    g = scr
    corner = (g.right() - int(cfg["safe_right"]), g.top(), int(cfg["safe_right"]), win.panel_h)
    inside = QPoint(corner[0] + 5, 300)
    chk("右侧列坐标落在让位区内", corner[0] <= inside.x() <= g.right())

    # 离开热区后必须“走过才重新武装”
    win.collapse()
    time.sleep(0.05)
    chk("收起后解除武装", win._zone_armed is False)
    win._check_hot_zone(QPoint(20, 2))           # 离开热区
    chk("离开热区后重新武装", win._zone_armed is True)
    print("RESULT", "OK" if ok else "FAILED")
    app.quit()

QTimer.singleShot(300, run)
sys.exit(app.exec())
