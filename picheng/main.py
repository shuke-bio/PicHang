"""PicHang · 挂图 —— 入口。"""
from __future__ import annotations

import os
import sys
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import config, paint, store
from .hotkey import HotkeyFilter
from .window import LineWindow


def _dbg(msg: str) -> None:
    if not os.environ.get("PICHANG_DEBUG"):
        return
    try:
        with open(Path(os.environ.get("TEMP", ".")) / "pichang-debug.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except OSError:
        pass


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_EN)
    app.setApplicationDisplayName(config.APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(paint.app_icon_pixmap(128)))

    lock = QLockFile(str(config.CONFIG_DIR / "run.lock"))
    lock.setStaleLockTime(20000)   # 上次异常退出后 20 秒自动失效，避免永久卡死
    if not lock.tryLock(120):
        QMessageBox.information(None, config.APP_NAME, "挂图已经在运行了。")
        return 0

    first_run = not config.CONFIG_PATH.exists()
    _dbg(f"start frozen={getattr(sys, 'frozen', False)} first_run={first_run}")
    sys.excepthook = lambda t, v, tb: _dbg("EXC " + "".join(traceback.format_exception(t, v, tb)))
    cfg = config.load()
    config.RUN_SCRIPT = str(Path(__file__).resolve().parent.parent / "main.py")

    lib = store.Library()
    lib.purge_old()

    win = LineWindow(lib, cfg)
    _dbg(f"window built screen={win.screen().geometry()} panel_h={win.panel_h}")

    hk = HotkeyFilter()
    app.installNativeEventFilter(hk)
    hwnd = int(win.winId())

    def on_hotkey(name: str) -> None:
        if name == "capture":
            win.capture_region()
        elif name == "toggle":
            win.toggle()
        elif name == "undo":
            win.undo()

    hk.callback = on_hotkey
    hk.register(hwnd, 1, "capture", cfg.get("hotkey", "Ctrl+Alt+A"))
    hk.register(hwnd, 2, "toggle", cfg.get("toggle_hotkey", "Ctrl+Alt+H"))
    hk.register(hwnd, 3, "undo", "Ctrl+Alt+Z")

    def open_settings() -> None:
        from .dialogs import SettingsDialog
        dlg = SettingsDialog(win.cfg, None)
        if dlg.exec():
            win.reload_config(dlg.cfg)
            hk.unregister_all(hwnd)
            hk.register(hwnd, 1, "capture", dlg.cfg.get("hotkey", "Ctrl+Alt+A"))
            hk.register(hwnd, 2, "toggle", dlg.cfg.get("toggle_hotkey", "Ctrl+Alt+H"))
            hk.register(hwnd, 3, "undo", "Ctrl+Alt+Z")
            win.toast("设置已保存")

    win.request_settings.connect(open_settings)

    if first_run:
        # 第一次运行：把绳子展开一次，让人知道它长在哪、怎么用
        def _first() -> None:
            _dbg("expand(first run)")
            win.expand(sticky=True)
            _dbg(f"visible={win.isVisible()} geo={win.geometry()} mask={win.mask().boundingRect()}")
        QTimer.singleShot(700, _first)
        QTimer.singleShot(9000, lambda: win.collapse())
    else:
        def hint() -> None:
            win.expand(sticky=False)
            win.toast(f"按 {cfg.get('hotkey')} 截屏")
        QTimer.singleShot(1200, hint)
    if "--demo" in sys.argv:
        from .demo import demo_images
        if not lib.items:
            for img in demo_images():
                lib.add_image(img, source="shot")
        win.expand(sticky=True)
        win.toast("演示模式：绳子已固定展开")

    return app.exec()
