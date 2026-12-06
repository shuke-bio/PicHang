@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/2] 生成图标
python tools\make_icon.py || goto :err

echo [2/2] 打包单文件 exe
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name PicHang ^
  --icon assets\icon.ico ^
  --hidden-import winrt.windows.media.ocr ^
  --hidden-import winrt.windows.graphics.imaging ^
  --hidden-import winrt.windows.storage.streams ^
  --hidden-import winrt.windows.storage ^
  --hidden-import winrt.windows.globalization ^
  --hidden-import winrt.windows.foundation ^
  --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick ^
  --exclude-module PySide6.QtNetwork ^
  --exclude-module PySide6.QtSql ^
  --exclude-module PySide6.QtTest ^
  --exclude-module PySide6.Qt3DCore ^
  --exclude-module tkinter ^
  --exclude-module matplotlib ^
  --exclude-module numpy ^
  --exclude-module pytest ^
  main.py || goto :err

echo.
echo 完成：dist\PicHang.exe
exit /b 0

:err
echo 打包失败。
exit /b 1
