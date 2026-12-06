"""PicHang · 挂图 —— 挂在绳上的东西：入绳、缩略图缓存、钉住、清理。"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QImageReader

from . import config

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


@dataclass
class Item:
    id: str
    file: Path
    created: float
    source: str = "file"          # shot | clipboard | file | drop
    pinned: bool = False
    width: int = 0
    height: int = 0
    ocr: str = ""
    _thumb: QImage | None = None
    _thumb_key: tuple = field(default=(-1, -1))

    @property
    def name(self) -> str:
        return self.file.name


class Library:
    """本地库：文件本体 + index.json，程序退出后仍在。"""

    def __init__(self) -> None:
        self.index_path = config.LIB_DIR / "index.json"
        self.items: list[Item] = []          # 从左到右排列，新的在右侧
        self._load_index()
        self._prune_missing()

    # ---------- 持久化 ----------
    def _load_index(self) -> None:
        try:
            raw = json.loads(self.index_path.read_text("utf-8"))
        except (OSError, ValueError):
            return
        for rec in raw.get("items", []):
            try:
                p = Path(rec["file"])
                self.items.append(Item(
                    id=rec.get("id") or uuid.uuid4().hex[:12],
                    file=p,
                    created=float(rec.get("created", time.time())),
                    source=rec.get("source", "file"),
                    pinned=bool(rec.get("pinned")),
                    width=int(rec.get("w", 0)),
                    height=int(rec.get("h", 0)),
                    ocr=rec.get("ocr", ""),
                ))
            except (KeyError, ValueError, TypeError):
                continue
        self.items.sort(key=lambda i: i.created)

    def _prune_missing(self) -> None:
        self.items = [i for i in self.items if i.file.exists()]

    def save_index(self) -> None:
        data = {"version": 1, "items": [
            {
                "id": i.id, "file": str(i.file), "created": i.created,
                "source": i.source, "pinned": i.pinned,
                "w": i.width, "h": i.height, "ocr": i.ocr,
            } for i in self.items
        ]}
        try:
            self.index_path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        except OSError:
            pass

    # ---------- 入绳 ----------
    def add_file(self, src: Path, source: str = "file", copy: bool = True) -> Item | None:
        try:
            src = Path(src)
            if not src.is_file() or src.suffix.lower() not in IMG_EXT:
                return None
            stamp = time.strftime("%Y%m%d-%H%M%S")
            ident = uuid.uuid4().hex[:8]
            dest = config.SHOT_DIR / f"{stamp}-{ident}{src.suffix.lower()}"
            if copy:
                shutil.copy2(src, dest)
            else:
                dest = src
            item = Item(id=ident, file=dest, created=time.time(), source=source)
            item.width, item.height = self._size(dest)
            self.items.append(item)
            self.enforce_limit()
            self.save_index()
            return item
        except (OSError, shutil.Error):
            return None

    def add_image(self, img: QImage, source: str = "shot") -> Item | None:
        if img.isNull():
            return None
        stamp = time.strftime("%Y%m%d-%H%M%S")
        ident = uuid.uuid4().hex[:8]
        dest = config.SHOT_DIR / f"{stamp}-{ident}.png"
        try:
            if not img.save(str(dest), "PNG"):
                return None
        except (OSError, ValueError):
            return None
        item = Item(id=ident, file=dest, created=time.time(), source=source,
                    width=img.width(), height=img.height())
        self.items.append(item)
        self.enforce_limit()
        self.save_index()
        return item

    # ---------- 移除 / 撤销 ----------
    def remove(self, item: Item) -> None:
        self.items = [i for i in self.items if i.id != item.id]
        try:
            if item.file.exists():
                target = config.TRASH_DIR / item.file.name
                shutil.move(str(item.file), str(target))
                item.file = target
        except OSError:
            pass
        self.save_index()

    def restore(self, item: Item) -> None:
        try:
            if item.file.exists() and item.file.parent == config.TRASH_DIR:
                target = config.SHOT_DIR / item.file.name
                shutil.move(str(item.file), str(target))
                item.file = target
        except OSError:
            pass
        if all(i.id != item.id for i in self.items):
            self.items.append(item)
            self.items.sort(key=lambda i: i.created)
        self.save_index()

    def toggle_pin(self, item: Item) -> None:
        item.pinned = not item.pinned
        self.save_index()

    # ---------- 容量 ----------
    def enforce_limit(self) -> list[Item]:
        cfg = config.load()
        limit = int(cfg.get("max_items", 14))
        dropped: list[Item] = []
        while len(self.items) > limit:
            victim = next((i for i in self.items if not i.pinned), None)
            if victim is None:
                break
            self.items.remove(victim)
            try:
                if victim.file.exists():
                    shutil.move(str(victim.file), str(config.TRASH_DIR / victim.file.name))
                    victim.file = config.TRASH_DIR / victim.file.name
            except OSError:
                pass
            dropped.append(victim)
        if dropped:
            self.save_index()
        return dropped

    def purge_old(self) -> int:
        cfg = config.load()
        days = int(cfg.get("keep_days", 0) or 0)
        if days <= 0:
            return 0
        cutoff = time.time() - days * 86400
        old = [i for i in self.items if not i.pinned and i.created < cutoff]
        for i in old:
            self.remove(i)
        return len(old)

    # ---------- 缩略图 ----------
    @staticmethod
    def _size(path: Path) -> tuple[int, int]:
        reader = QImageReader(str(path))
        s = reader.size()
        return (s.width(), s.height()) if s.isValid() else (0, 0)

    def thumb(self, item: Item, box_w: int, box_h: int) -> QImage | None:
        try:
            mtime = item.file.stat().st_mtime
        except OSError:
            return None
        key = (box_w, box_h, mtime)
        if item._thumb is not None and item._thumb_key == key:
            return item._thumb
        reader = QImageReader(str(item.file))
        reader.setAutoTransform(True)
        dpr = 2  # 按 2 倍取图，高 DPI 下不发虚
        reader.setScaledSize(_fit(reader.size(), box_w * dpr, box_h * dpr))
        img = reader.read()
        if img.isNull():
            return None
        item._thumb = img
        item._thumb_key = key
        return img


def _fit(size, box_w: int, box_h: int) -> "object":
    from PySide6.QtCore import QSize
    w, h = size.width(), size.height()
    if w <= 0 or h <= 0:
        return QSize(box_w, box_h)
    scale = min(box_w / w, box_h / h)
    return QSize(max(1, int(w * scale)), max(1, int(h * scale)))


def human_time(ts: float) -> str:
    now = time.time()
    d = max(0, now - ts)
    if d < 60:
        return "刚刚"
    if d < 3600:
        return f"{int(d // 60)} 分钟前"
    if d < 86400:
        return f"{int(d // 3600)} 小时前"
    if d < 86400 * 7:
        return f"{int(d // 86400)} 天前"
    return time.strftime("%m-%d %H:%M", time.localtime(ts))
