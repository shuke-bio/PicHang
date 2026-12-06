"""PicHang · 挂图 —— 查找与设置对话框。"""
from __future__ import annotations

import os
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QImage, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout, QWidget,
)

from . import config, ocr, paint, store


def _thumb_icon(item: store.Item, size: int = 44) -> QIcon:
    img = QImage(str(item.file))
    if img.isNull():
        return QIcon()
    pm = QPixmap.fromImage(img.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
    return QIcon(pm)


def _preset_combo(values: list[int], current: int, suffix: str) -> QComboBox:
    box = QComboBox()
    vals = list(values)
    if current not in vals:
        vals.append(current)
        vals.sort()
    for v in vals:
        box.addItem(f"{v}{suffix}", v)
    idx = box.findData(current)
    if idx >= 0:
        box.setCurrentIndex(idx)
    return box


class SearchDialog(QDialog):
    def __init__(self, lib: store.Library, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("查找绳子上的图")
        self.setModal(True)
        self.resize(430, 460)
        self.setStyleSheet(_qss())
        self.lib = lib
        self.query = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 12)
        lay.setSpacing(10)

        self.edit = QLineEdit()
        self.edit.setPlaceholderText("搜文件名，或图里出现过的字…")
        self.edit.setClearButtonEnabled(True)
        lay.addWidget(self.edit)

        self.list = QListWidget()
        self.list.setIconSize(QSize(44, 44))
        self.list.setSpacing(2)
        lay.addWidget(self.list, 1)

        row = QHBoxLayout()
        self.info = QLabel("")
        self.info.setStyleSheet("color:#978C80;font-size:11px;")
        row.addWidget(self.info, 1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        lay.addLayout(row)

        self.edit.textChanged.connect(self._refresh)
        self.edit.returnPressed.connect(self._accept)
        self.list.itemDoubleClicked.connect(lambda _i: self._accept())
        QTimer.singleShot(30, self.edit.setFocus)
        self._refresh("")

    def _refresh(self, text: str) -> None:
        self.list.clear()
        q = ocr.normalize(text)
        hits = []
        for item in sorted(self.lib.items, key=lambda i: -i.created):
            hay = ocr.normalize(
                f"{item.name} {item.ocr} {store.human_time(item.created)} "
                f"{time.strftime('%Y-%m-%d', time.localtime(item.created))}"
            )
            if not q or q in hay:
                hits.append(item)
        for item in hits:
            stem = os.path.splitext(item.name)[0]
            import re as _re
            title = ("截图 " + time.strftime("%m-%d %H:%M", time.localtime(item.created))) \
                if _re.match(r"^\d{8}-\d{6}-[0-9a-f]{8}$", stem) else stem
            sub = item.ocr[:40] if item.ocr else store.human_time(item.created)
            li = QListWidgetItem(_thumb_icon(item), f"{title}\n{sub}")
            li.setData(Qt.ItemDataRole.UserRole, item.id)
            self.list.addItem(li)
        self.info.setText(f"{len(hits)} 张")

    def _accept(self) -> None:
        self.query = self.edit.text().strip()
        self.accept()


class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("挂图 · 设置")
        self.setModal(True)
        self.resize(430, 520)
        self.setStyleSheet(_qss())
        self.cfg = dict(cfg)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(12)

        head = QLabel("屏幕顶部那条绳子")
        head.setStyleSheet("font-size:15px;font-weight:600;color:#2B2520;")
        lay.addWidget(head)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(9)

        self.theme = QComboBox()
        self.theme.addItems(["跟随系统", "浅色", "深色"])
        self.theme.setCurrentIndex({"auto": 0, "light": 1, "dark": 2}.get(cfg.get("theme", "auto"), 0))
        form.addRow("外观", self.theme)

        self.hotzone = QCheckBox("鼠标移到屏幕顶部中间时自动降下")
        self.hotzone.setChecked(bool(cfg.get("hotzone_enabled", True)))
        form.addRow("触发", self.hotzone)

        self.dwell = _preset_combo([0, 100, 150, 200, 300, 500], int(cfg.get("dwell_ms", 150)), " ms")
        form.addRow("停留多久才下降", self.dwell)

        self.hide = _preset_combo([250, 350, 420, 600, 800, 1200], int(cfg.get("auto_hide_ms", 420)), " ms")
        form.addRow("离开多久收起", self.hide)

        self.offset = _preset_combo([0, 24, 32, 40, 48, 56, 64], int(cfg.get("rope_offset", 40)), " px")
        self.offset.setToolTip("绳子整体下移，让出窗口右上角的 ✕ ▢ ─")
        form.addRow("顶部让位", self.offset)

        self.ratio = _preset_combo([30, 40, 52, 65, 80, 100],
                                   int(round(float(cfg.get("hot_zone_ratio", 0.52)) * 100)), " %")
        form.addRow("热区宽度", self.ratio)

        self.maxn = _preset_combo([6, 8, 10, 12, 14, 20, 30], int(cfg.get("max_items", 14)), " 张")
        form.addRow("最多挂几张", self.maxn)

        self.clip = QCheckBox("复制图片时自动挂上")
        self.clip.setChecked(bool(cfg.get("clipboard_watch", True)))
        form.addRow("剪贴板", self.clip)

        self.folder = QCheckBox("监听截图文件夹")
        self.folder.setChecked(bool(cfg.get("folder_watch", True)))
        form.addRow("截图目录", self.folder)

        self.caption = QCheckBox("卡片下沿显示文件名")
        self.caption.setChecked(bool(cfg.get("show_caption", True)))
        form.addRow("标签", self.caption)

        self.hotkey = QKeySequenceEdit(QKeySequence(cfg.get("hotkey", "Ctrl+Alt+A")))
        form.addRow("框选截屏", self.hotkey)
        self.togglekey = QKeySequenceEdit(QKeySequence(cfg.get("toggle_hotkey", "Ctrl+Alt+H")))
        form.addRow("唤出绳子", self.togglekey)

        self.autostart = QCheckBox("开机自动启动")
        self.autostart.setChecked(bool(cfg.get("auto_start", False)))
        form.addRow("启动项", self.autostart)

        lay.addLayout(form)
        tip = QLabel("提示：热区两侧永远避开窗口按钮；绳子降下时鼠标进入右上角，它会立刻让位。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#978C80;font-size:11px;")
        lay.addWidget(tip)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("保存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _save(self) -> None:
        self.cfg["theme"] = ["auto", "light", "dark"][self.theme.currentIndex()]
        self.cfg["hotzone_enabled"] = self.hotzone.isChecked()
        self.cfg["dwell_ms"] = int(self.dwell.currentData())
        self.cfg["auto_hide_ms"] = int(self.hide.currentData())
        self.cfg["rope_offset"] = int(self.offset.currentData())
        self.cfg["hot_zone_ratio"] = int(self.ratio.currentData()) / 100.0
        self.cfg["max_items"] = int(self.maxn.currentData())
        self.cfg["clipboard_watch"] = self.clip.isChecked()
        self.cfg["folder_watch"] = self.folder.isChecked()
        self.cfg["show_caption"] = self.caption.isChecked()
        self.cfg["hotkey"] = self.hotkey.keySequence().toString() or "Ctrl+Alt+A"
        self.cfg["toggle_hotkey"] = self.togglekey.keySequence().toString() or "Ctrl+Alt+H"
        self.cfg["auto_start"] = self.autostart.isChecked()
        config.save(self.cfg)
        _set_autostart(self.cfg["auto_start"])
        self.accept()


def _set_autostart(enabled: bool) -> None:
    try:
        import sys
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                             winreg.KEY_SET_VALUE)
        name = config.APP_EN
        if enabled:
            cmd = f'"{sys.executable}"' if not getattr(sys, "frozen", False) else f'"{sys.executable}"'
            if not getattr(sys, "frozen", False):
                cmd += f' "{config.RUN_SCRIPT}"'
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, name)
            except OSError:
                pass
        winreg.CloseKey(key)
    except OSError:
        pass


def _qss() -> str:
    return """
    QDialog { background: #FFFDFA; }
    QLabel { color: #2B2520; font-size: 12px; }
    QLineEdit, QComboBox, QKeySequenceEdit {
        background: #FFFFFF; border: 1px solid #E6DDD0; border-radius: 6px;
        padding: 4px 8px; color: #2B2520; font-size: 12px; min-height: 20px;
    }
    QLineEdit:focus, QComboBox:focus, QKeySequenceEdit:focus { border-color: #C08A63; }
    /* QSpinBox 内部的编辑框不能继承上面的 padding，否则数字会被压成一条缝 */
    QSpinBox QLineEdit { padding: 0 2px; min-height: 0; border: none; background: transparent; }
    QSpinBox { padding-left: 8px; padding-right: 18px; min-height: 24px; border: 1px solid #E6DDD0;
               border-radius: 6px; background: #FFFFFF; color: #2B2520; font-size: 12px; }
    QListWidget { background: #FFFFFF; border: 1px solid #EDE4D7; border-radius: 8px; padding: 4px; }
    QListWidget::item { padding: 6px; border-radius: 6px; color: #2B2520; }
    QListWidget::item:selected { background: #F4E9DB; color: #2B2520; }
    QCheckBox { color: #2B2520; font-size: 12px; spacing: 6px; }
    QPushButton { background: #F5EEE3; border: 1px solid #E4D8C8; border-radius: 6px;
                  padding: 6px 14px; color: #3A322A; font-size: 12px; }
    QPushButton:hover { background: #EFE4D5; }
    QPushButton:default { background: #B25E3C; border-color: #A9553A; color: #FFF9F3; }
    """
