@echo off
py "%~dp0installer_gui.py"
if errorlevel 1 (
    echo L installateur graphique a echoue. Essai de l installateur batch...
    call "%~dp0INSTALLER_GAYB_DESKTOP_WINDOWS.bat"
)
