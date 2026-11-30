@echo off
chcp 65001 >nul
title EIU Library Downloader - Giao dien moi
cd /d "%~dp0"
echo Dang kiem tra thu vien...
python -c "import customtkinter" 2>nul
if errorlevel 1 (
    echo Chua co customtkinter, dang cai...
    pip install -r requirements.txt
)
echo Mo giao dien moi...
python gui_modern.py
if errorlevel 1 (
    echo.
    echo Co loi khi chay. Xem gui_error.log neu co.
    pause
)
