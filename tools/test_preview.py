import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
tmp = Path(tempfile.mkdtemp(prefix="pichang-pv-"))
os.environ["APPDATA"] = str(tmp / "Roaming"); os.environ["LOCALAPPDATA"] = str(tmp / "Local")
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QApplication
from picheng.demo import demo_images
from picheng.preview import PreviewWindow

app = QApplication(sys.argv)
scr = QGuiApplication.primaryScreen()
img = demo_images()[0]
w = PreviewWindow()
w.show_image(img, scr.geometry(), "light")
app.processEvents()
pix = w.grab()
out = ROOT / "build" / "hover_preview.png"
pix.save(str(out), "PNG")
print("saved", out, pix.width(), pix.height(), "geo", w.geometry().getRect())
