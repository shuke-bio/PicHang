"""生成应用图标 assets/icon.ico。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QGuiApplication
from picheng.paint import app_icon_pixmap

app = QGuiApplication(sys.argv)
out = ROOT / "assets"
out.mkdir(exist_ok=True)
pix = app_icon_pixmap(256)
for size in (256, 128, 64, 48, 32, 16):
    pix.scaled(size, size).save(str(out / f"icon-{size}.png"), "PNG")
ok = pix.save(str(out / "icon.ico"), "ICO")
print("ico saved:", ok, (out / "icon.ico").stat().st_size if (out / "icon.ico").exists() else 0)
