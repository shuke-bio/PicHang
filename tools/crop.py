import sys
from PySide6.QtGui import QGuiApplication, QImage
app = QGuiApplication(sys.argv)
src, dst, w, h = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
img = QImage(src)
print("loaded", img.width(), img.height())
img.copy(0, 0, w, h).save(dst, "PNG")
