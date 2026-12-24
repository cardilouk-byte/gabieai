@echo off
setlocal
cd /d "%~dp0"
if not exist .venv-desktop (
    py -m venv .venv-desktop
    if errorlevel 1 exit /b 1
)
call .venv-desktop\Scripts\activate.bat
python -m pip install -r requirements-desktop.txt
if errorlevel 1 exit /b 1
if not exist config\gayb_desktop.json (
    copy config\gayb_desktop.example.json config\gayb_desktop.json >nul
)
python -m gayb --config config\gayb_desktop.json
