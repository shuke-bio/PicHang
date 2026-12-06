"""PicHang · 挂图 —— 本地 OCR（Windows.Media.Ocr，全程离线）。"""
from __future__ import annotations

import asyncio
import queue
import re
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

_AVAILABLE = True
try:  # PyInstaller 需要静态可见的导入
    from winrt.windows.graphics.imaging import BitmapDecoder  # noqa: F401
    from winrt.windows.media.ocr import OcrEngine  # noqa: F401
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream  # noqa: F401
    from winrt.windows.globalization import Language  # noqa: F401
except Exception:  # noqa: BLE001
    _AVAILABLE = False


def normalize(text: str) -> str:
    """中文 OCR 会在字间插空格，统一去掉空白再比对。"""
    return re.sub(r"\s+", "", text or "").lower()


def _engine():
    from winrt.windows.media.ocr import OcrEngine
    return OcrEngine.try_create_from_user_profile_languages()


async def _ocr_bytes(data: bytes) -> str:
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    engine = _engine()
    if engine is None:
        return ""
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(data)
    await writer.store_async()
    await writer.flush_async()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    result = await engine.recognize_async(bitmap)
    return (result.text or "").strip()


class OcrService(QObject):
    finished = Signal(str, str)   # item_id, text

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.available = _AVAILABLE
        self._queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self._closed = False
        if self.available:
            threading.Thread(target=self._run, name="pichang-ocr", daemon=True).start()

    def enqueue(self, item_id: str, path: Path) -> None:
        if self.available and not self._closed:
            self._queue.put((item_id, str(path)))

    def close(self) -> None:
        self._closed = True

    def _run(self) -> None:
        while not self._closed:
            try:
                item_id, path = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                data = Path(path).read_bytes()
                if len(data) > 12_000_000:
                    continue
                text = asyncio.run(_ocr_bytes(data))
            except Exception:  # noqa: BLE001
                text = ""
            if text:
                self.finished.emit(item_id, text[:6000])
