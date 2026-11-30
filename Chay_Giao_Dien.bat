@echo off
chcp 65001 >nul
title EIU Library Downloader - Giao dien moi
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [LOI] Khong tim thay Python. Cai Python 3.10 tro len tai https://www.python.org
    echo Nho tick "Add Python to PATH" khi cai, roi chay lai file nay.
    pause
    exit /b 1
)

echo Dang kiem tra thu vien...
python -c "import requests, bs4, PIL, customtkinter, pypdf, webview" 2>nul
if errorlevel 1 (
    echo Thieu thu vien, dang tai va cai dat (can mang, cho mot chut)...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [LOI] Cai thu vien that bai. Kiem tra mang roi chay lai file nay.
        echo Neu van loi, chay tay: python -m pip install -r requirements.txt
        pause
        exit /b 1
    )
    echo Cai dat thu vien xong.
)
echo Mo giao dien moi...
python gui_modern.py
if errorlevel 1 (
    echo.
    echo Co loi khi chay. Xem gui_error.log neu co.
    pause
)
