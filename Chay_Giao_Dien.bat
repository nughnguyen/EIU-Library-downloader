@echo off
cd /d "%~dp0"
title EIU Library PDF Downloader
python gui_downloader.py
if %errorlevel% neq 0 (
    echo.
    echo ======================================================
    echo Co loi xay ra khi chay chuong trinh!
    echo Kiem tra file gui_error.log de biet chi tiet.
    echo ======================================================
    pause
)
