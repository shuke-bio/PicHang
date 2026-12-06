import sys
from PySide6.QtGui import QGuiApplication, QImage
app = QGuiApplication(sys.argv)
src, dst, x, y, w, h = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:7])
img = QImage(src)
print("crop", img.width(), img.height())
img.copy(x, y, w, h).save(dst, "PNG")
