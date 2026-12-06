"""抓一张当前主屏截图，用于验证真实桌面上的渲染。"""
import sys

from PySide6.QtGui import QGuiApplication

app = QGuiApplication(sys.argv)
screen = QGuiApplication.primaryScreen()
pm = screen.grabWindow(0)
out = sys.argv[1] if len(sys.argv) > 1 else "screen.png"
pm.save(out, "PNG")
print("saved", out, pm.width(), pm.height(), "dpr", pm.devicePixelRatio())
