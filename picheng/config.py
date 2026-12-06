"""PicHang · 挂图 —— 配置与路径。"""
from __future__ import annotations

import json
import os
from pathlib import Path

APP_ID = "PicHang"
APP_NAME = "挂图"
APP_EN = "PicHang"
VERSION = "1.0.0"


def _dir(env: str, fallback: str) -> Path:
    root = os.environ.get(env) or str(Path.home() / fallback)
    p = Path(root) / APP_ID
    p.mkdir(parents=True, exist_ok=True)
    return p


CONFIG_DIR = _dir("APPDATA", "AppData/Roaming")
DATA_DIR = _dir("LOCALAPPDATA", "AppData/Local")
LIB_DIR = DATA_DIR / "library"
SHOT_DIR = LIB_DIR / "shots"
TRASH_DIR = LIB_DIR / ".trash"
CONFIG_PATH = CONFIG_DIR / "config.json"

for _d in (LIB_DIR, SHOT_DIR, TRASH_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DEFAULTS: dict = {
    # 外观
    "theme": "auto",              # auto | light | dark
    "rope_offset": 40,            # 绳面下移量：上方留白，永远不压窗口按钮
    "show_caption": True,         # 卡片下沿显示文件名
    # 触发
    "hot_zone_ratio": 0.52,       # 顶部热区宽度（占屏宽）
    "safe_left": 110,             # 左侧安全区
    "safe_right": 260,            # 右侧安全区（窗口 ✕ ▢ ─ 所在）
    "dwell_ms": 150,              # 停留多久才下降
    "auto_hide_ms": 420,          # 离开多久收起
    "hotkey": "Ctrl+Alt+A",       # 框选截屏
    "toggle_hotkey": "Ctrl+Alt+H",  # 唤出/收起绳子
    "hotzone_enabled": True,      # 关掉后只能靠快捷键唤出（彻底不误触）
    # 来源
    "clipboard_watch": True,
    "folder_watch": True,
    "extra_folders": [],          # 额外监听的截图文件夹
    # 容量
    "max_items": 14,
    "keep_days": 0,               # 0 = 不按时间清理
    "auto_start": False,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        raw = json.loads(CONFIG_PATH.read_text("utf-8"))
        if isinstance(raw, dict):
            for k, v in raw.items():
                if k in DEFAULTS:
                    cfg[k] = v
    except (OSError, ValueError):
        pass
    return cfg


def save(cfg: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf-8")
    except OSError:
        pass


def screenshot_folders(cfg: dict) -> list[Path]:
    """系统截图默认落点 + 用户自定义。"""
    home = Path.home()
    candidates = [
        home / "Pictures" / "Screenshots",
        home / "Pictures" / "屏幕截图",
        home / "Pictures",
        home / "Desktop",
    ]
    candidates += [Path(p) for p in cfg.get("extra_folders", [])]
    out: list[Path] = []
    for p in candidates:
        try:
            if p.is_dir() and p not in out:
                out.append(p)
        except OSError:
            continue
    return out
