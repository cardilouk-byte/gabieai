@echo off
setlocal
powershell -NoProfile -Command "Remove-Item -Path '%USERPROFILE%\Desktop\GAYB AI.lnk' -Force -ErrorAction SilentlyContinue"
powershell -NoProfile -Command "Remove-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'GAYB AI' -ErrorAction SilentlyContinue"
echo Raccourci et autostart GAYB AI supprimes.
echo Les fichiers du projet et les donnees sont conserves.
pause
