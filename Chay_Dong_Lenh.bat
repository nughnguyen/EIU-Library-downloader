@echo off
cd /d "%~dp0"
title EIU Library PDF Downloader - CLI
python eiu_downloader.py
if %errorlevel% neq 0 (
    echo.
    echo ======================================================
    echo Co loi xay ra khi chay chuong trinh!
    echo ======================================================
    pause
)
