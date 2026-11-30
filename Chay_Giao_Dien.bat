@echo off
chcp 65001 >nul
title EIU Library Downloader - Giao dien moi
cd /d "%~dp0"

:: Ban chan doan loi: ghi lai toan bo qua trinh vao chay_gui.log,
:: cua so den se KHONG tu tat nua de doc duoc loi cu the.
echo ===== %date% %time% ===== > chay_gui.log
python --version >> chay_gui.log 2>&1

where python >nul 2>nul
if errorlevel 1 goto nopython

echo Dang kiem tra thu vien bat buoc (requests, bs4, pillow, customtkinter)...
python -c "import requests, bs4, PIL, customtkinter" 2>>chay_gui.log
if not errorlevel 1 goto coredone
echo Thieu thu vien bat buoc, dang tai va cai dat (can mang, cho mot chut)...
python -m pip install requests beautifulsoup4 pillow customtkinter >> chay_gui.log 2>&1
if errorlevel 1 goto piperr
echo Cai dat thu vien xong.
:coredone

:: Thu vien PHU (gop PDF, mo trinh duyet trong app): cai duoc thi tot,
:: khong cai duoc van mo giao dien binh thuong.
python -c "import pypdf, webview" 2>>chay_gui.log
if not errorlevel 1 goto optdone
echo Dang cai them thu vien phu (pypdf, pywebview)...
python -m pip install pypdf pywebview >> chay_gui.log 2>&1
if errorlevel 1 echo [CANH BAO] Khong cai duoc pypdf/pywebview - van mo giao dien, chi thieu tinh nang gop PDF / mo trinh duyet trong app.
:optdone

echo Mo giao dien moi...
python gui_modern.py >> chay_gui.log 2>&1
if errorlevel 1 goto guierr
echo Giao dien da dong.
goto end

:nopython
echo [LOI] Khong tim thay Python. Cai Python 3.10 tro len tai https://www.python.org
echo Nho tick "Add Python to PATH" khi cai, roi chay lai file nay.
goto end

:piperr
echo.
echo [LOI] Cai thu vien that bai. Mo file chay_gui.log xem loi cu the.
echo Thu chay tay: python -m pip install -r requirements.txt
goto end

:guierr
echo.
echo [LOI] Giao dien bi loi khi chay. Mo file gui_error.log (va chay_gui.log) xem loi cu the.
echo Gui 2 file nay cho minh de minh sua.

:end
echo.
echo Nhan phim bat ky de dong cua so nay.
pause >nul
