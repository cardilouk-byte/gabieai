@echo off
setlocal
cd /d "%~dp0"
if not exist .venv-desktop (
    py -m venv .venv-desktop
    if errorlevel 1 exit /b 1
)
call .venv-desktop\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements-desktop.txt
if errorlevel 1 exit /b 1
echo Installation de Chromium pour le navigateur...
python -m playwright install chromium
if errorlevel 1 (
    echo Avertissement : Chromium n'a pas pu être installé. Le navigateur sera indisponible.
)
if not exist config\gayb_desktop.json (
    copy config\gayb_desktop.example.json config\gayb_desktop.json >nul
)
echo.
echo Pour préparer les modèles vocaux locaux, exécute ensuite :
echo   python setup_models.py
echo.
echo Lancement de GAYB AI...
python main.py --config config\gayb_desktop.json
