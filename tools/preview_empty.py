import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
tmp = Path(tempfile.mkdtemp(prefix="pichang-empty-"))
os.environ["APPDATA"] = str(tmp / "Roaming"); os.environ["LOCALAPPDATA"] = str(tmp / "Local")
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtCore import QRectF, Qt
from PySide6.QtWidgets import QApplication
from picheng import config, store
from picheng.window import LineWindow

app = QApplication(sys.argv)
win = LineWindow(store.Library(), config.load())
win.setGeometry(0, 0, 1536, win.panel_h)
win._p = 1.0
rope = win.grab()
out = ROOT / "build" / "empty_state.png"
DPR = rope.devicePixelRatio() or 1.0
bg = QPixmap(int(1536 * DPR), int(260 * DPR))
bg.setDevicePixelRatio(DPR)
p = QPainter(bg); p.fillRect(QRectF(0, 0, 1536, 260), QColor("#FFFFFF"))
p.setPen(QPen(QColor("#E2DED6"), 1)); p.drawLine(0, 40, 1536, 40)
p.setFont(QFont("Microsoft YaHei UI", 13)); p.setPen(QColor("#2B2B2B"))
p.drawText(44, 96, "这是一个白色窗口的正文区域")
for i in range(3):
    p.setPen(QPen(QColor("#ECE8E0"), 1)); p.drawLine(44, 130 + i * 26, 700, 130 + i * 26)
p.drawPixmap(0, 0, rope)
p.end()
bg.save(str(out), "PNG")
print("saved", out)
