"""验证全局热键注册与消息分发。"""
import ctypes, sys
from ctypes import wintypes
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from picheng.hotkey import HotkeyFilter
from picheng import store, config
from picheng.window import LineWindow

app = QApplication(sys.argv)
win = LineWindow(store.Library(), config.load())
hk = HotkeyFilter()
app.installNativeEventFilter(hk)
fired = []
hk.callback = lambda name: fired.append(name)
hwnd = int(win.winId())
print("hwnd", hwnd)
for ident, (name, seq) in enumerate([("capture", "Ctrl+Alt+A"), ("toggle", "Ctrl+Alt+H")], start=1):
    ok = hk.register(hwnd, ident, name, seq)
    print("register", name, seq, "->", ok)

user32 = ctypes.WinDLL("user32", use_last_error=True)
WM_HOTKEY = 0x0312
for ident in (1, 2):
    user32.PostMessageW(wintypes.HWND(hwnd), WM_HOTKEY, ident, 0)

def done():
    print("fired:", fired)
    print("RESULT", "OK" if fired == ["capture", "toggle"] else "FAIL")
    app.quit()

QTimer.singleShot(700, done)
sys.exit(app.exec())
