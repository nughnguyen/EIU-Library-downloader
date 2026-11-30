@echo off
chcp 65001 >nul
title EIU Library PDF Downloader - CLI
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [LOI] Khong tim thay Python. Cai Python 3.10 tro len tai https://www.python.org
    echo Nho tick "Add Python to PATH" khi cai, roi chay lai file nay.
    pause
    exit /b 1
)

echo Dang kiem tra thu vien...
python -c "import requests, bs4, PIL" 2>nul
if errorlevel 1 (
    echo Thieu thu vien, dang tai va cai dat (can mang, cho mot chut)...
    python -m pip install requests beautifulsoup4 pillow
    if errorlevel 1 (
        echo.
        echo [LOI] Cai thu vien that bai. Kiem tra mang roi chay lai file nay.
        pause
        exit /b 1
    )
    echo Cai dat thu vien xong.
)
python eiu_downloader.py
if %errorlevel% neq 0 (
    echo.
    echo ======================================================
    echo Co loi xay ra khi chay chuong trinh!
    echo ======================================================
    pause
)
