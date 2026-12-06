"""渲染设置与查找对话框，检查排版。"""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
tmp = Path(tempfile.mkdtemp(prefix="pichang-dlg-"))
os.environ["APPDATA"] = str(tmp / "Roaming"); os.environ["LOCALAPPDATA"] = str(tmp / "Local")
from PySide6.QtWidgets import QApplication
from picheng import config, store
from picheng.demo import demo_images
from picheng.dialogs import SearchDialog, SettingsDialog

app = QApplication(sys.argv)
lib = store.Library()
for img in demo_images():
    lib.add_image(img, "shot")

s = SettingsDialog(config.load())
s.show(); app.processEvents()
s.grab().save(str(ROOT / "build" / "dlg_settings.png"), "PNG")
s.close()

d = SearchDialog(lib)
d.show(); app.processEvents()
d.grab().save(str(ROOT / "build" / "dlg_search.png"), "PNG")
d.close()
print("dialogs rendered")
