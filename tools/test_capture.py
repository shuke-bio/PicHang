"""渲染框选截屏层，检查遮罩/角标/提示条的版式。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import QApplication
from picheng.capture import RegionCapture

app = QApplication(sys.argv)
cap = RegionCapture()
cap.show()
app.processEvents()
cap._start = QPoint(320, 240)
cap._cur = QPoint(1180, 760)
cap.update()
app.processEvents()
pix = cap.grab()
out = Path(__file__).resolve().parent.parent / "build" / "capture_overlay.png"
pix.save(str(out), "PNG")
print("saved", out, pix.width(), pix.height(), "dpr", pix.devicePixelRatio())
QTimer.singleShot(100, app.quit)
sys.exit(app.exec())
