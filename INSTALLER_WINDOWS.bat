@echo off
REM ============================================================
REM  GAYB AI V8 PROFESSIONAL - Enstalasyon Windows (Windows 10/11)
REM  Egzijans: Python 3.11+ enstale epi nan PATH
REM ============================================================
chcp 65001 >nul
title GAYB AI V8 - Enstalasyon

echo [1/6] Verifye Python...
python --version
if errorlevel 1 (
    echo   ERÈ: Python pa jwenn. Enstale l sou https://www.python.org/downloads/
    echo   Epi aktive "Add Python to PATH" pandan enstalasyon an.
    pause
    exit /b 1
)

echo [2/6] Kreye anviwònman vityèl (venv)...
if not exist venv python -m venv venv
call venv\Scripts\activate.bat

echo [3/6] Enstale dependans yo...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo   ERÈ: enstalasyon pip echwe. Verifye koneksyon entènèt ou.
    pause
    exit /b 1
)

echo [4/6] Prepare fichye .env...
if not exist .env (
    copy .env.example .env
    echo   Fichye .env kreye. OUVRI L KOUNYE A epi mete:
    echo     - SECRET_KEY ^(python -c "import secrets; print(secrets.token_urlsafe(50))"^)
    echo     - MISTRAL_API_KEY ^(opsyonèl pou vwa ak konvèsasyon avanse^)
    echo     - ELEVENLABS_API_KEY / ELEVENLABS_VOICE_ID ^(opsyonèl pou vwa^)
    notepad .env
)

echo [5/6] Kreye tab bazdone yo (SQLite)...
python manage.py migrate
if errorlevel 1 (
    echo   ERÈ: migrasyon echwe.
    pause
    exit /b 1
)

echo [6/6] Kreye kont admin (si premye fwa)...
python manage.py createsuperuser

echo.
echo ============================================================
echo  Tout bagay pre. Serve a ap demare sou:
echo  http://127.0.0.1:8000/kont/konekte/
echo  (Ctrl+C pou sispann serve a)
echo ============================================================
python manage.py runserver
pause
