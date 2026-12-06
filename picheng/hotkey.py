"""PicHang · 挂图 —— 全局热键（RegisterHotKey + 原生消息过滤）。"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import time
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
WM_HOTKEY = 0x0312

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.RegisterHotKey.restype = wt.BOOL
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wt.BOOL

_MODS = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "alt": MOD_ALT,
         "shift": MOD_SHIFT, "win": MOD_WIN, "meta": MOD_WIN}


def parse(seq: str) -> tuple[int, int] | None:
    parts = [p.strip().lower() for p in seq.replace("＋", "+").split("+") if p.strip()]
    if not parts:
        return None
    mods = 0
    for part in parts[:-1]:
        if part not in _MODS:
            return None
        mods |= _MODS[part]
    key = parts[-1]
    if len(key) == 1:
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit():
        vk = 0x70 + int(key[1:]) - 1
    else:
        return None
    return mods, vk


class HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self) -> None:
        super().__init__()
        self._map: dict[int, str] = {}
        self._last: dict[int, float] = {}
        self.callback = None  # callable(name)

    def register(self, hwnd: int, ident: int, name: str, seq: str) -> bool:
        parsed = parse(seq)
        if not parsed:
            return False
        mods, vk = parsed
        ok = bool(user32.RegisterHotKey(wintypes.HWND(hwnd), ident, mods, vk))
        if ok:
            self._map[ident] = name
        return ok

    def unregister_all(self, hwnd: int) -> None:
        for ident in list(self._map):
            user32.UnregisterHotKey(wintypes.HWND(hwnd), ident)
        self._map.clear()

    def nativeEventFilter(self, event_type, message):  # noqa: N802
        try:
            if event_type == b"windows_generic_MSG" or event_type == b"windows_dispatcher_MSG":
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam in self._map and self.callback:
                    # Qt 会把同一条 WM_HOTKEY 派发两次，这里去重，避免"收起又立刻展开"
                    ident = int(msg.wParam)
                    now = time.monotonic()
                    if now - self._last.get(ident, 0.0) < 0.08:
                        return False, 0
                    self._last[ident] = now
                    self.callback(self._map[ident])
        except (ValueError, TypeError, OSError):
            pass
        return False, 0
