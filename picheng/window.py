"""PicHang · 挂图 —— 屏幕顶部那条绳子。"""
from __future__ import annotations

import math
import os
import re
import time
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve, QEvent, QMimeData, QPoint, QPointF, QRect, QRectF, QSize, Qt,
    QTimer, QUrl, QVariantAnimation, Signal,
)
from PySide6.QtGui import (
    QAction, QCursor, QDrag, QFont, QGuiApplication, QIcon, QImage, QPainter,
    QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon, QWidget,
)

from . import config, ocr, paint, store
from .preview import PreviewWindow


class LineWindow(QWidget):
    request_settings = Signal()

    def __init__(self, lib: store.Library, cfg: dict) -> None:
        super().__init__(None)
        self.lib = lib
        self.cfg = cfg

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setWindowTitle(config.APP_NAME)

        self._p = 0.0                 # 展开进度
        self._expanded = False
        self._sticky = False
        self._anim: QVariantAnimation | None = None
        self._hover_id: str | None = None
        self._hover_p: dict[str, float] = {}
        self._appear: dict[str, float] = {}
        self._selected: set[str] = set()
        self._scroll = 0.0
        self._filter = ""
        self._rects: list[tuple[store.Item, QRectF]] = []
        self._press: dict | None = None
        self._press_pos: QPoint | None = None
        self._drag_ready = False
        self._toast: tuple[str, float] | None = None
        self._self_copy = False
        self._undo: list[store.Item] = []
        self._start_ts = time.time()
        self._screen = QGuiApplication.primaryScreen()
        self._last_frame = time.monotonic()
        self._seen: set[str] = set()
        self._zone_armed = True
        self._zone_ts: float | None = None
        self._zone_pos: QPoint | None = None
        self._leave_ts: float | None = None

        self._preview = PreviewWindow()
        self._hover_since: float | None = None
        self._preview_id: str | None = None

        self.ocr = ocr.OcrService(self)
        self.ocr.finished.connect(self._on_ocr)

        self._apply_metrics()
        self._build_tray()
        self._start_watchers()
        QTimer.singleShot(1500, self._index_pending)

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(28)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start()

        self._hidden = True
        self.hide()

    # ------------------------------------------------------------------ 基础
    def _apply_metrics(self) -> None:
        self.safe_top = max(0, int(self.cfg.get("rope_offset", 40)))
        self.rope_y = float(self.safe_top + 6)
        self.card_top_off = paint.CARD_TOP_OFFSET
        self.panel_h = int(self.rope_y + self.card_top_off + paint.CARD_H + 54)
        self._pal = paint.palette(self._resolve_theme())

    def _resolve_theme(self) -> str:
        mode = self.cfg.get("theme", "auto")
        if mode in ("light", "dark"):
            return mode
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return "light" if val else "dark"
        except OSError:
            return "light"

    # ------------------------------------------------------------------ 托盘
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(QIcon(paint.app_icon_pixmap(64)), self)
        self.tray.setToolTip(f"{config.APP_NAME} · {config.APP_EN}")
        menu = QMenu()
        menu.setStyleSheet(_menu_qss())
        self.act_toggle = QAction("唤出 / 收起绳子", menu)
        self.act_toggle.triggered.connect(lambda: self.toggle())
        menu.addAction(self.act_toggle)
        act_shot = QAction(f"框选截屏    {self.cfg.get('hotkey', '')}", menu)
        act_shot.triggered.connect(lambda: self.capture_region())
        menu.addAction(act_shot)
        menu.addSeparator()
        act_find = QAction("查找…", menu)
        act_find.triggered.connect(lambda: self.request_search())
        menu.addAction(act_find)
        act_export = QAction("全部导出到文件夹…", menu)
        act_export.triggered.connect(lambda: self.export_all())
        menu.addAction(act_export)
        act_clear = QAction("清空未钉住的", menu)
        act_clear.triggered.connect(lambda: self.clear_unpinned())
        menu.addAction(act_clear)
        act_dir = QAction("打开图片库", menu)
        act_dir.triggered.connect(lambda: os.startfile(str(config.SHOT_DIR)))
        menu.addAction(act_dir)
        menu.addSeparator()
        act_set = QAction("设置…", menu)
        act_set.triggered.connect(lambda: self.request_settings.emit())
        menu.addAction(act_set)
        act_quit = QAction("退出", menu)
        act_quit.triggered.connect(lambda: QApplication.quit())
        menu.addAction(act_quit)

        self._tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_click)
        self.tray.show()

    def _on_tray_click(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.toggle()

    # ------------------------------------------------------------- 监听来源
    def _start_watchers(self) -> None:
        self._clip_conn = False
        if self.cfg.get("clipboard_watch", True):
            cb = QApplication.clipboard()
            cb.dataChanged.connect(self._on_clipboard)
            self._clip_conn = True

        from PySide6.QtCore import QFileSystemWatcher
        self._watcher = QFileSystemWatcher(self)
        self._watch_dirs: list[Path] = []
        if self.cfg.get("folder_watch", True):
            for d in config.screenshot_folders(self.cfg):
                if self._watcher.addPath(str(d)):
                    self._watch_dirs.append(d)
                try:
                    for f in d.iterdir():
                        if f.is_file():
                            self._seen.add(str(f))
                except OSError:
                    pass
            if self._watch_dirs:
                self._watcher.directoryChanged.connect(self._on_dir_changed)

    def _on_clipboard(self) -> None:
        if self._self_copy:
            return
        cb = QApplication.clipboard()
        md = cb.mimeData()
        if md is None:
            return
        img = cb.image()
        if not img.isNull() and img.width() > 8 and img.height() > 8:
            item = self.lib.add_image(img, source="clipboard")
            if item:
                self._attach(item)
                self.expand(sticky=False)
                self.toast("已挂上剪贴板里的图")

    def _on_dir_changed(self, path: str) -> None:
        cutoff = max(self._start_ts, time.time() - 4.0)
        for f in Path(path).iterdir() if Path(path).is_dir() else []:
            try:
                if not f.is_file() or f.suffix.lower() not in store.IMG_EXT:
                    continue
                if str(f) in self._seen:
                    continue
                if f.stat().st_mtime < cutoff:
                    self._seen.add(str(f))
                    continue
                self._seen.add(str(f))
                item = self.lib.add_file(f, source="shot")
                if item:
                    self._attach(item)
                    self.expand(sticky=False)
                    self.toast("新截图已挂上")
            except OSError:
                continue

    def _attach(self, item: store.Item) -> store.Item:
        self._appear[item.id] = 0.0
        self.ocr.enqueue(item.id, item.file)
        return item

    def _index_pending(self) -> None:
        pending = [i for i in self.lib.items if not i.ocr][:60]
        for item in pending:
            self.ocr.enqueue(item.id, item.file)

    def _on_ocr(self, item_id: str, text: str) -> None:
        for item in self.lib.items:
            if item.id == item_id:
                if item.ocr != text:
                    item.ocr = text
                    self.lib.save_index()
                break

    # ------------------------------------------------------------------ 展开
    def _target_screen(self):
        scr = QGuiApplication.screenAt(QCursor.pos())
        return scr or QGuiApplication.primaryScreen()

    def expand(self, sticky: bool = False) -> None:
        self._screen = self._target_screen()
        g = self._screen.geometry()
        self.setGeometry(g.x(), g.y(), g.width(), self.panel_h)
        self._update_mask()
        if sticky:
            self._sticky = True
        if self._expanded:
            if not self.isVisible():
                self.show()
            return
        self._expanded = True
        self.show()
        self.raise_()
        self._animate_to(1.0)

    def collapse(self, delay_ms: int = 0) -> None:
        if not self._expanded:
            return
        self._expanded = False
        self._sticky = False
        self._hover_id = None
        self._hover_since = None
        if getattr(self, "_preview_id", None) is not None:
            self._preview_id = None
            self._preview.hide_now()
        self._zone_armed = False
        self._animate_to(0.0, delay_ms, on_done=self.hide)

    def toggle(self) -> None:
        if self._expanded:
            self.collapse()
        else:
            self.expand(sticky=True)

    def _animate_to(self, target: float, delay_ms: int = 0, on_done=None) -> None:
        if self._anim is not None:
            self._anim.stop()
        anim = QVariantAnimation(self)
        anim.setStartValue(float(self._p))
        anim.setEndValue(float(target))
        span = abs(target - self._p)
        anim.setDuration(max(90, int(230 * max(0.35, span))))
        anim.setEasingCurve(QEasingCurve.Type.OutCubic if target > self._p else QEasingCurve.Type.InCubic)
        anim.valueChanged.connect(lambda v: self._set_progress(float(v)))
        if on_done:
            anim.finished.connect(on_done)
        self._anim = anim
        if delay_ms:
            QTimer.singleShot(delay_ms, anim.start)
        else:
            anim.start()

    def _set_progress(self, v: float) -> None:
        self._p = v
        self.update()

    def _update_mask(self) -> None:
        if self.safe_top <= 0:
            self.clearMask()
            return
        from PySide6.QtGui import QRegion
        self.setMask(QRegion(0, self.safe_top, self.width(), self.height() - self.safe_top))

    # ------------------------------------------------------------ 光标轮询
    def _tick(self) -> None:
        self._advance_animations()
        self._update_preview()
        pos = QCursor.pos()
        if not self._expanded:
            self._check_hot_zone(pos)
            return
        g = self._screen.geometry()
        panel = QRect(g.x(), g.y() + self.safe_top, g.width(), self.panel_h - self.safe_top)
        # 右侧整列：无条件让位，保证 ✕ ▢ ─ 永远摸得到
        corner = QRect(g.right() - int(self.cfg.get("safe_right", 260)), g.top(),
                       int(self.cfg.get("safe_right", 260)), self.panel_h)
        if corner.contains(pos):
            self.collapse()
            return
        if panel.adjusted(-4, -6, 4, 12).contains(pos):
            self._leave_ts = None
            return
        now = time.monotonic()
        if getattr(self, "_leave_ts", None) is None:
            self._leave_ts = now
        elif not self._sticky and (now - self._leave_ts) * 1000 >= float(self.cfg.get("auto_hide_ms", 420)):
            self.collapse()

    def _check_hot_zone(self, pos: QPoint) -> None:
        if not self.cfg.get("hotzone_enabled", True):
            return
        scr = QGuiApplication.screenAt(pos)
        if scr is None:
            return
        g = scr.geometry()
        left = g.left() + int(self.cfg.get("safe_left", 110))
        right = g.right() - int(self.cfg.get("safe_right", 260))
        half = (right - left) * float(self.cfg.get("hot_zone_ratio", 0.52)) / 2
        cx = (left + right) / 2
        zone = QRect(int(cx - half), g.top(), int(half * 2), 3)
        if not zone.contains(pos):
            self._zone_ts = None
            self._zone_pos = None
            self._zone_armed = True
            return
        if not getattr(self, "_zone_armed", True):
            return
        now = time.monotonic()
        if self._zone_ts is None:
            self._zone_ts = now
            self._zone_pos = pos
            return
        if self._zone_pos is not None and (pos - self._zone_pos).manhattanLength() > 16:
            self._zone_ts = now
            self._zone_pos = pos
            return
        if (now - self._zone_ts) * 1000 >= float(self.cfg.get("dwell_ms", 150)):
            self._zone_ts = None
            self._screen = scr
            self.expand()

    def _update_preview(self) -> None:
        if not self._expanded or self._hover_id is None:
            self._hover_since = None
            if self._preview_id is not None:
                self._preview_id = None
                self._preview.hide_now()
            return
        now = time.monotonic()
        if self._hover_since is None:
            self._hover_since = now
            return
        if self._preview_id is not None:
            return
        if (now - self._hover_since) * 1000 < 420:
            return
        item = next((i for i in self.lib.items if i.id == self._hover_id), None)
        if item is None:
            return
        img = QImage(str(item.file))
        if img.isNull():
            return
        self._preview.show_image(img, self._screen, self._resolve_theme())
        self._preview_id = item.id

    def _advance_animations(self) -> None:
        now = time.monotonic()
        dt = min(0.05, now - self._last_frame)
        self._last_frame = now
        busy = False
        for item in self.lib.items:
            cur = self._appear.get(item.id)
            if cur is not None:
                cur = min(1.0, cur + dt / 0.32)
                self._appear[item.id] = cur
                busy = busy or cur < 1.0
            target = 1.0 if item.id == self._hover_id else 0.0
            hp = self._hover_p.get(item.id, 0.0)
            if abs(hp - target) > 0.01:
                hp += (target - hp) * min(1.0, dt * 14)
                self._hover_p[item.id] = hp
                busy = True
            elif hp != target:
                self._hover_p[item.id] = target
        if self._toast is not None:
            busy = True
        if busy and self._expanded:
            self.update()

    # ------------------------------------------------------------ 卡片布局
    def _visible_items(self) -> list[store.Item]:
        items = sorted(self.lib.items, key=lambda i: (not i.pinned, i.created))
        if not self._filter:
            return items
        f = ocr.normalize(self._filter)
        out = []
        for i in items:
            hay = ocr.normalize(f"{i.name} {i.ocr} {store.human_time(i.created)}")
            if f in hay:
                out.append(i)
        return out

    def _widths(self, items: list[store.Item]) -> list[float]:
        out = []
        for it in items:
            aspect = (it.width / it.height) if it.height else 1.6
            out.append(paint.card_width(aspect))
        return out

    def _layout(self, items: list[store.Item]) -> tuple[list[float], list[float], float]:
        widths = self._widths(items)
        n = len(items)
        if n == 0:
            return [], [], 0.0
        group = sum(widths) + paint.CARD_GAP * (n - 1)
        left = 26.0
        right = self.width() - float(self.cfg.get("safe_right", 260)) - 18
        avail = max(120.0, right - left)
        if group <= avail:
            start = left + (avail - group) / 2
        else:
            max_scroll = group - avail
            self._scroll = max(0.0, min(self._scroll, max_scroll))
            start = left - self._scroll
        xs = []
        cur = start
        for w in widths:
            xs.append(cur)
            cur += w + paint.CARD_GAP
        return xs, widths, group

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, _e) -> None:
        if self._p <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        dy = -(1.0 - self._p) * (self.panel_h * 0.92)
        p.setOpacity(min(1.0, 0.12 + self._p * 1.05))
        p.translate(0.0, dy)

        items = self._visible_items()
        xs, widths, _group = self._layout(items)
        pal = self._pal

        peg_x = [x + w / 2 for x, w in zip(xs, widths)]

        paint.draw_rope(p, -12.0, self.width() + 12.0, self.rope_y, peg_x, pal)

        self._rects = []
        for item, x, w in zip(items, xs, widths):
            self._rects.append((item, paint.card_rect(x, self.rope_y, w)))

        for item, x, w in zip(items, xs, widths):
            rect = paint.card_rect(x, self.rope_y, w)
            appear = self._appear.get(item.id, 1.0)
            appear_eased = appear * appear * (3 - 2 * appear)
            hover = self._hover_p.get(item.id, 0.0)
            swing = 0.0
            if appear < 1.0:
                swing = 3.2 * (1.0 - appear) * math.sin(appear * 11.0)
            caption = self._caption(item) if self.cfg.get("show_caption", True) else ""
            img = self.lib.thumb(item, int(w - paint.CARD_PAD * 2), int(paint.CARD_IMG_H))
            p.save()
            p.translate(rect.center().x(), self.rope_y)
            p.rotate(swing)
            p.translate(-rect.center().x(), -self.rope_y)
            paint.draw_card(
                p, rect, img, pal,
                hover=hover,
                selected=item.id in self._selected,
                pinned=item.pinned,
                caption=caption,
                show_caption=bool(self.cfg.get("show_caption", True)),
                appear=appear_eased,
            )
            paint.draw_peg(p, rect.center().x(), self.rope_y - 4.0, pal, angle=swing * 0.6)
            p.restore()

        if not items:
            paint.draw_empty(p, self.width() / 2, self.rope_y, pal,
                             self.cfg.get("hotkey", "Ctrl+Alt+A"))

        if self._filter:
            f = QFont("Microsoft YaHei UI", 8)
            p.setFont(f)
            text = f"筛选中：{self._filter}"
            p.setPen(QPen(pal["sub"]))
            p.drawText(QRectF(26, self.panel_h - 44, 320, 16),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)

        if self._toast is not None:
            text, born = self._toast
            age = time.monotonic() - born
            alpha = min(1.0, age / 0.12) * (1.0 if age < 1.25 else max(0.0, 1 - (age - 1.25) / 0.45))
            if alpha <= 0:
                self._toast = None
            else:
                paint.draw_toast(p, self.width() / 2, self.panel_h - 38, text, pal, alpha)
        p.end()

    # ------------------------------------------------------------------ 命中
    def _hit(self, posf: QPointF) -> tuple[store.Item | None, str | None]:
        for item, rect in reversed(self._rects):
            hover = self._hover_p.get(item.id, 0.0)
            body = rect.translated(0, -3.2 * hover)
            if hover > 0.15 and body.adjusted(0, -2, 0, 0).contains(posf):
                for i, glyph in enumerate(("close", "pin", "copy")):
                    cx = body.right() - 13.5 - i * 19.0
                    cy = body.y() + 12.0
                    if (QPointF(cx, cy) - posf).manhattanLength() <= 11:
                        return item, glyph
            if rect.contains(posf):
                return item, "body"
        return None, None

    def mouseMoveEvent(self, e) -> None:
        item, kind = self._hit(e.position())
        new_id = item.id if item else None
        if new_id != self._hover_id:
            self._hover_since = None
            if self._preview_id is not None:
                self._preview_id = None
                self._preview.hide_now()
        self._hover_id = new_id
        self.setCursor(Qt.CursorShape.PointingHandCursor if item else Qt.CursorShape.ArrowCursor)
        if item and kind in ("close", "pin", "copy"):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        if self._press_pos is not None and e.buttons() & Qt.MouseButton.LeftButton:
            if (e.position().toPoint() - self._press_pos).manhattanLength() > 8:
                self._drag_ready = True
        self.update()

    def leaveEvent(self, _e) -> None:
        self._hover_id = None
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        item, kind = self._hit(e.position())
        self._press = {"item": item, "kind": kind}
        self._press_pos = e.position().toPoint()
        self._drag_ready = False
        if item is not None and kind == "body":
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if item.id in self._selected:
                    self._selected.discard(item.id)
                else:
                    self._selected.add(item.id)
                self.update()

    def mouseReleaseEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton or self._press is None:
            return
        item, kind = self._press["item"], self._press["kind"]
        self._press = None
        moved = self._press_pos is not None and \
            (e.position().toPoint() - self._press_pos).manhattanLength() > 8
        self._press_pos = None
        if item is None:
            self._selected.clear()
            self.update()
            return
        if moved and kind == "body":
            self._start_drag(item)
            self._drag_ready = False
            return
        if kind == "close":
            self._remove(item)
        elif kind == "pin":
            self.lib.toggle_pin(item)
            self.toast("已钉住" if item.pinned else "已取消钉住")
        elif kind == "copy":
            self._copy(item)
        elif kind == "body":
            if self._selected and item.id in self._selected:
                self._copy_many([i for i in self.lib.items if i.id in self._selected])
            else:
                self._copy(item)
        self.update()

    def mouseDoubleClickEvent(self, e) -> None:
        item, kind = self._hit(e.position())
        if item is not None and kind == "body":
            self._open(item)

    def wheelEvent(self, e) -> None:
        items = self._visible_items()
        widths = self._widths(items)
        group = sum(widths) + max(0, len(items) - 1) * paint.CARD_GAP
        right = self.width() - float(self.cfg.get("safe_right", 260)) - 18
        if group > right - 26:
            self._scroll -= e.angleDelta().y() * 0.6
            self._scroll -= e.angleDelta().x() * 0.6
            self.update()
            e.accept()
        else:
            e.ignore()

    def _caption(self, item: store.Item) -> str:
        stem = os.path.splitext(item.name)[0]
        if re.match(r"^\d{8}-\d{6}-[0-9a-f]{8}$", stem):
            return time.strftime("%H:%M", time.localtime(item.created))
        return stem

    def contextMenuEvent(self, e) -> None:
        item, _kind = self._hit(QPointF(e.pos()))
        menu = QMenu(self)
        menu.setStyleSheet(_menu_qss())
        if item is None:
            a = menu.addAction("框选截屏")
            a.triggered.connect(self.capture_region)
            b = menu.addAction("查找…")
            b.triggered.connect(self.request_search)
            if self._filter:
                c = menu.addAction("清除筛选")
                c.triggered.connect(self.clear_filter)
            menu.addSeparator()
            d = menu.addAction("设置…")
            d.triggered.connect(lambda: self.request_settings.emit())
            o = menu.addAction("打开图片库")
            o.triggered.connect(lambda: os.startfile(str(config.SHOT_DIR)))
            menu.addSeparator()
            q = menu.addAction("退出挂图")
            q.triggered.connect(lambda: QApplication.quit())
            menu.exec(e.globalPos())
            return
        targets = [i for i in self.lib.items if i.id in self._selected] if item.id in self._selected and self._selected else [item]

        a = menu.addAction("复制图片")
        a.triggered.connect(lambda: self._copy_many(targets))
        if targets[0].ocr:
            t = menu.addAction("复制图里的文字")
            t.triggered.connect(lambda: self._copy_ocr(targets[0]))
        b = menu.addAction("复制文件路径")
        b.triggered.connect(lambda: self._copy_paths(targets))
        c = menu.addAction("用默认程序打开")
        c.triggered.connect(lambda: self._open(targets[0]))
        d = menu.addAction("在文件夹中显示")
        d.triggered.connect(lambda: self._reveal(targets[0]))
        menu.addSeparator()
        e1 = menu.addAction("取消钉住" if targets[0].pinned else "钉住（不被顶掉）")
        e1.triggered.connect(lambda: self.lib.toggle_pin(targets[0]))
        f = menu.addAction("另存为…")
        f.triggered.connect(lambda: self._save_as(targets[0]))
        menu.addSeparator()
        g = menu.addAction(f"从绳上取下（{len(targets)}）")
        g.triggered.connect(lambda: [self.lib.remove(t) or self._undo.append(t) for t in targets])
        menu.exec(e.globalPos())

    # ------------------------------------------------------------------ 动作
    def _copy(self, item: store.Item) -> None:
        img = QImage(str(item.file))
        if img.isNull():
            return
        self._self_copy = True
        QApplication.clipboard().setImage(img)
        QTimer.singleShot(600, lambda: setattr(self, "_self_copy", False))
        self.toast("已复制到剪贴板")

    def _copy_many(self, items: list[store.Item]) -> None:
        if len(items) == 1:
            self._copy(items[0])
            return
        md = QMimeData()
        from PySide6.QtCore import QUrl
        md.setUrls([QUrl.fromLocalFile(str(i.file)) for i in items])
        QApplication.clipboard().setMimeData(md)
        self.toast(f"已复制 {len(items)} 个文件")

    def _copy_ocr(self, item: store.Item) -> None:
        QApplication.clipboard().setText(item.ocr)
        self.toast("已复制图中文字")

    def _copy_paths(self, items: list[store.Item]) -> None:
        QApplication.clipboard().setText("\n".join(str(i.file) for i in items))
        self.toast("路径已复制")

    def _open(self, item: store.Item) -> None:
        try:
            os.startfile(str(item.file))
        except OSError:
            pass

    def _reveal(self, item: store.Item) -> None:
        try:
            os.system(f'explorer /select,"{item.file}"')
        except OSError:
            pass

    def _save_as(self, item: store.Item) -> None:
        target, _ = QFileDialog.getSaveFileName(
            self, "另存为", str(Path.home() / "Desktop" / item.file.name),
            "图片 (*.png *.jpg *.jpeg *.webp)",
        )
        if target:
            try:
                QImage(str(item.file)).save(target)
                self.toast("已另存")
            except (OSError, ValueError):
                pass

    def _remove(self, item: store.Item) -> None:
        self.lib.remove(item)
        self._undo.append(item)
        self._undo = self._undo[-20:]
        self._selected.discard(item.id)
        self.toast("已取下 · Ctrl+Z 可撤回")
        self.update()

    def undo(self) -> None:
        if not self._undo:
            return
        item = self._undo.pop()
        self.lib.restore(item)
        self._appear[item.id] = 0.0
        self.toast("已放回绳上")
        self.update()

    def _start_drag(self, item: store.Item) -> None:
        targets = [i for i in self.lib.items if i.id in self._selected] if item.id in self._selected and self._selected else [item]
        md = QMimeData()
        from PySide6.QtCore import QUrl
        md.setUrls([QUrl.fromLocalFile(str(i.file)) for i in targets])
        img = QImage(str(item.file))
        if not img.isNull():
            md.setImageData(img)
        drag = QDrag(self)
        drag.setMimeData(md)
        pm = QPixmap(str(item.file))
        if not pm.isNull():
            drag.setPixmap(pm.scaled(120, 120, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        drag.exec(Qt.DropAction.CopyAction)

    def clear_unpinned(self) -> None:
        victims = [i for i in self.lib.items if not i.pinned]
        for i in victims:
            self.lib.remove(i)
            self._undo.append(i)
        self.toast(f"取下 {len(victims)} 张")
        self.update()

    def export_all(self) -> None:
        if not self.lib.items:
            self.toast("绳子上还没有图")
            return
        folder = QFileDialog.getExistingDirectory(self, "选择导出文件夹", str(Path.home() / "Desktop"))
        if not folder:
            return
        count = 0
        for item in self.lib.items:
            try:
                dst = Path(folder) / item.file.name
                if not dst.exists():
                    dst.write_bytes(item.file.read_bytes())
                    count += 1
            except OSError:
                continue
        self.toast(f"已导出 {count} 张")

    def toast(self, text: str) -> None:
        self._toast = (text, time.monotonic())
        self.update()

    def clear_filter(self) -> None:
        self._filter = ""
        self.update()

    # ------------------------------------------------------------------ 截屏
    def capture_region(self) -> None:
        from .capture import RegionCapture
        self.collapse()
        self._cap = RegionCapture()
        self._cap.captured.connect(self._on_captured)
        self._cap.cancelled.connect(lambda: None)
        QTimer.singleShot(120, self._cap.start)

    def _on_captured(self, img: QImage) -> None:
        item = self.lib.add_image(img, source="shot")
        if item:
            self._attach(item)
            self.expand(sticky=False)
            self.toast("截好了 · 已识别图中文字")

    def capture_fullscreen(self) -> None:
        scr = self._target_screen()
        pm = scr.grabWindow(0)
        item = self.lib.add_image(pm.toImage(), source="shot")
        if item:
            self._attach(item)
            self.expand(sticky=False)

    # ------------------------------------------------------------------ 拖入
    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        added = 0
        if e.mimeData().hasUrls():
            for url in e.mimeData().urls():
                p = Path(url.toLocalFile())
                if p.is_file():
                    if self.lib.add_file(p, source="drop"):
                        added += 1
                elif p.is_dir():
                    for f in sorted(p.iterdir())[:30]:
                        if f.is_file() and f.suffix.lower() in store.IMG_EXT and self.lib.add_file(f, "drop"):
                            added += 1
        elif e.mimeData().hasImage():
            img = QImage(e.mimeData().imageData())
            if not img.isNull() and self.lib.add_image(img, "drop"):
                added += 1
        if added:
            for item in self.lib.items[-added:]:
                self._attach(item)
            self.expand(sticky=True)
            self.toast(f"拖进来 {added} 张")
        e.acceptProposedAction()

    # ------------------------------------------------------------------ 其它
    def request_search(self) -> None:
        from .dialogs import SearchDialog
        dlg = SearchDialog(self.lib, None)
        if dlg.exec():
            self._filter = dlg.query
            self.expand(sticky=True)
            self.update()

    def request_settings_emit(self) -> None:
        self.request_settings.emit()

    def reload_config(self, cfg: dict) -> None:
        self.cfg = cfg
        self._apply_metrics()
        self._update_mask()
        self._restart_watchers()
        self.update()

    def _restart_watchers(self) -> None:
        try:
            QApplication.clipboard().dataChanged.disconnect(self._on_clipboard)
        except (RuntimeError, TypeError):
            pass
        if self.cfg.get("clipboard_watch", True):
            QApplication.clipboard().dataChanged.connect(self._on_clipboard)
        try:
            self._watcher.directoryChanged.disconnect(self._on_dir_changed)
        except (RuntimeError, TypeError):
            pass
        for d in list(self._watcher.directories()):
            self._watcher.removePath(d)
        self._watch_dirs.clear()
        if self.cfg.get("folder_watch", True):
            for d in config.screenshot_folders(self.cfg):
                if self._watcher.addPath(str(d)):
                    self._watch_dirs.append(d)
            if self._watch_dirs:
                self._watcher.directoryChanged.connect(self._on_dir_changed)


def _menu_qss() -> str:
    return """
    QMenu { background: #FFFDFA; border: 1px solid #E6DDD0; border-radius: 8px; padding: 6px; }
    QMenu::item { padding: 6px 22px 6px 16px; border-radius: 5px; color: #2B2520; font-size: 12px; }
    QMenu::item:selected { background: #F2E8DA; }
    QMenu::separator { height: 1px; background: #EFE6D8; margin: 5px 8px; }
    """
