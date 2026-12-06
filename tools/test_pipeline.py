"""验证入绳 → OCR → 搜索 的完整链路（不弹窗）。"""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
tmp = Path(tempfile.mkdtemp(prefix="pichang-pipe-"))
os.environ["APPDATA"] = str(tmp / "Roaming"); os.environ["LOCALAPPDATA"] = str(tmp / "Local")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from picheng import config, store
from picheng.demo import demo_images
from picheng.window import LineWindow

app = QApplication(sys.argv)
cfg = config.load()
lib = store.Library()
win = LineWindow(lib, cfg)
for img in demo_images():
    it = lib.add_image(img, source="shot")
    if it:
        win._attach(it)
print("ocr available:", win.ocr.available, flush=True)

def check():
    hits = [i for i in lib.items if i.ocr]
    print("items:", len(lib.items), "with ocr:", len(hits), flush=True)
    for i in lib.items:
        print("  -", i.file.name, "|", (i.ocr or "")[:60], flush=True)
    win._filter = "yield"
    vis = win._visible_items()
    print("filter 'yield' ->", len(vis), flush=True)
    win._filter = "产量"
    print("filter '产量' ->", len(win._visible_items()), flush=True)
    win._filter = ""
    ok = len(hits) >= 3 and len(win._visible_items()) == len(lib.items)
    print("RESULT", "OK" if ok else "CHECK", flush=True)
    app.quit()

QTimer.singleShot(3500, check)
sys.exit(app.exec())
