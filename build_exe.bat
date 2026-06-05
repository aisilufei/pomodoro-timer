@echo off
chcp 65001 >nul
echo ========================================
echo   🍅 番茄钟 - 打包为独立 EXE
echo ========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.8+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

:: Check / install PyInstaller
echo [1/3] 检查 PyInstaller...
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo 正在安装 PyInstaller...
    pip install pyinstaller
    if errorlevel 1 (
        echo [错误] PyInstaller 安装失败
        pause
        exit /b 1
    )
)
echo       PyInstaller ✓

:: Clean old build
echo [2/3] 清理旧构建...
if exist "build" rmdir /s /q "build"
if exist "dist\pomodoro" rmdir /s /q "dist\pomodoro"

:: Build
echo [3/3] 打包中...
pyinstaller --onefile --windowed --name "番茄钟" ^
    --add-data "pomodoro.py;." ^
    --hidden-import tkinter ^
    --hidden-import json ^
    --hidden-import winsound ^
    --clean ^
    pomodoro.py

if errorlevel 1 (
    echo.
    echo [错误] 打包失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo   ✅ 打包完成！
echo   程序位置: dist\番茄钟.exe
echo ========================================
echo.
pause
