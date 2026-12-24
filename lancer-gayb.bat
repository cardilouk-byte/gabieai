@echo off
setlocal
cd /d "%~dp0"
if exist .venv-desktop\Scripts\python.exe (
    ".venv-desktop\Scripts\python.exe" main.py --config config\gayb_desktop.json
) else (
    python main.py --config config\gayb_desktop.json
)
if errorlevel 1 (
    echo.
    echo GAYB AI s'est arrete avec une erreur.
    pause
)
